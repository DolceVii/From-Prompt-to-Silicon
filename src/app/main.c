/* Ελάχιστη εφαρμογή/USB gateway πρώτης έκδοσης. Μόνο μεταφορά και UID discovery. */
#include <avr/io.h>
#include <avr/pgmspace.h>
#include <avr/boot.h>
#include <avr/eeprom.h>
#include <avr/wdt.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include <string.h>
#include "../phy.h"
#include "lcd.h"
#include "link_ml.h"
#include "../boot/update.h"
#ifndef NLP_UART_BAUD
#define NLP_UART_BAUD 250000UL
#endif
#define SYNC 0xd5
#define MAX_BODY 158
enum {INFO=1,BEGIN=2,PAGE=3,FINISH=4,RUN=5,PROBE=0x20,BUS_RATE=0x21,USB_RATE=0x22,LEASE_RENEW=0x23,LEASE_RELEASE=0x24,GPIO=0x30,LCD=0x31,ML=0x40,PEER_JOB=0x41,PEER_RESULT=0x42,PEER_CTL=0x43,CAPS=0x50,RESOURCE=0x51,TRACE_CTL=0x60};
typedef struct {uint8_t bytes[PHY_MAX_FRAME],used,need;uint16_t last;} decoder;
static decoder usb,bus;
/* UART ring decouples incoming USB bytes from peer/LCD work in main. */
static volatile uint8_t uart_ring[256],uart_head,uart_tail,uart_fault;
#ifdef __AVR_ATmega328PB__
ISR(USART0_RX_vect)
#else
ISR(USART_RX_vect)
#endif
{
 uint8_t flags=UCSR0A,b=UDR0,n=uart_head+1;
 if((flags&(_BV(FE0)|_BV(DOR0)))||n==uart_tail){uart_fault=1;return;}
 uart_ring[uart_head]=b;uart_head=n;
}

static uint8_t uid[NLP_UID_LEN],q[PHY_MAX_FRAME],queued,sending,attempts;
#ifdef NLP_TRACE
static uint8_t trace_armed;
static uint16_t trace_at,trace_arm_deadline;
#endif
static uint16_t last_hello,last_ota,next_delay;
static uint16_t rng=0x9e37;
extern uint8_t __bss_end;
static const char name_gpio[] PROGMEM="gpio.d4";
static const char name_lcd[] PROGMEM="lcd.16x2";
static const char name_ml[] PROGMEM="ml.link";
static const char name_peer[] PROGMEM="peer.task";

/* One autonomous peer job per node, with ticket matching and bounded timeout. */
static uint8_t peer_worker[NLP_UID_LEN],peer_active,peer_waiting,peer_rate,peer_attempt;
static uint8_t peer_cache_uid[NLP_UID_LEN],peer_cache_rate,peer_cache_valid;
static uint16_t peer_cache_ticket,peer_cache_prob,peer_cache_cycles,peer_retries,peer_worker_exec;
static uint16_t peer_period,peer_next,peer_deadline,peer_started,peer_ticket;
static uint16_t peer_sent,peer_completed,peer_failed,peer_last_prob,peer_last_cycles,peer_last_rtt,peer_served;
static uint16_t read16(const uint8_t*p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
static void write16(uint8_t*p,uint16_t x){p[0]=(uint8_t)x;p[1]=x>>8;}

/* D4 / PD4: first explicitly supported output, independent timer task. */
static uint8_t led_mode,led_value;
static uint16_t led_interval,led_next,led_edges;
static void led_write(uint8_t v){
 v=!!v;if(v!=led_value)led_edges++;led_value=v;
 if(v)PORTD|=_BV(PD4);else PORTD&=~_BV(PD4);DDRD|=_BV(DDD4);
}
static void led_tick(uint16_t now){
 if(led_mode==2&&(int16_t)(now-led_next)>=0){led_write(!led_value);led_next=now+led_interval;}
}

/* Temporary rates only. Physical reset restores the recovery defaults. */
static uint16_t bus_ticks_pending,bus_switch,bus_expire,usb_switch,usb_expire;
static uint8_t bus_active,usb_active,usb_pending,usb_div_pending,bus_pending;
static uint8_t due(uint16_t now,uint16_t target){return (int16_t)(now-target)>=0;}
static uint16_t crc(uint16_t c,uint8_t b){c^=(uint16_t)b<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(c<<1)^0x1021:c<<1;return c;}
static uint8_t feed(decoder*d,uint8_t b){
 uint16_t now=phy_ms();if((uint16_t)(now-d->last)>10)d->used=0;d->last=now;
 if(!d->used){if(b==SYNC){d->bytes[d->used++]=b;}return 0;}
 if(d->used==1){if(b<12||b>MAX_BODY){d->used=0;return 0;}d->need=b+4;}
 d->bytes[d->used++]=b;if(d->used!=d->need)return 0;
 uint16_t c=0xffff;for(uint8_t i=1;i<d->need-2;i++)c=crc(c,d->bytes[i]);
 uint8_t valid=(d->bytes[d->need-2]==(uint8_t)c&&d->bytes[d->need-1]==(uint8_t)(c>>8));
 d->used=0;return valid;
}
static void uart_init(void){UCSR0A=_BV(U2X0);UBRR0=(F_CPU+4UL*NLP_UART_BAUD)/(8UL*NLP_UART_BAUD)-1;UCSR0B=_BV(RXEN0)|_BV(TXEN0)|_BV(RXCIE0);UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);}
static void uart_send(const uint8_t*b,uint8_t n){while(n--){while(!(UCSR0A&_BV(UDRE0))){}UDR0=*b++;}}
static void uart_div(uint8_t div){
 UCSR0B=0;uart_head=uart_tail=uart_fault=0;UBRR0=div;UCSR0A=_BV(U2X0);UCSR0B=_BV(RXEN0)|_BV(TXEN0)|_BV(RXCIE0);usb.used=0;
}
static uint8_t enqueue(const uint8_t*b,uint8_t n){
 if(queued){return 0;}
 memcpy(q,b,n);queued=n;attempts=0;return 1;
}
static uint8_t app_frame(uint8_t*out,uint8_t op,const uint8_t*dest,const uint8_t*payload,uint8_t len){
 out[0]=SYNC;out[1]=12+len;out[2]=op;memcpy(out+3,dest,NLP_UID_LEN);memcpy(out+14,payload,len);
 uint16_t c=0xffff;for(uint8_t i=1;i<14+len;i++)c=crc(c,out[i]);out[14+len]=(uint8_t)c;out[15+len]=c>>8;return 16+len;
}
static void peer_tick(uint16_t now){
 if(!peer_active)return;
 if(peer_waiting&&due(now,peer_deadline)){
  peer_waiting=0;if(peer_attempt<3){peer_next=now+30+((uint8_t)(peer_ticket^uid[10]^now)%100);}
  else{peer_failed++;peer_attempt=0;peer_next=now+peer_period;}
 }
 if(peer_waiting||!due(now,peer_next)||queued)return;
 uint8_t payload[14],b[30];memcpy(payload,uid,NLP_UID_LEN);write16(payload+11,peer_attempt?peer_ticket:peer_ticket+1);payload[13]=peer_rate;
 if(enqueue(b,app_frame(b,PEER_JOB,peer_worker,payload,sizeof(payload)))){
  if(!peer_attempt){peer_ticket++;peer_sent++;peer_started=now;}else peer_retries++;peer_attempt++;peer_waiting=1;peer_deadline=now+500;
 }
}
static void make_info(uint8_t*out){
 out[0]=SYNC;out[1]=15;out[2]=INFO|0x80;memcpy(out+3,uid,NLP_UID_LEN);out[14]=0x10;out[15]=out[16]=0xff;
 uint16_t c=0xffff;for(uint8_t i=1;i<17;i++)c=crc(c,out[i]);out[17]=(uint8_t)c;out[18]=c>>8;
}
static uint8_t zero_uid(const uint8_t*a){uint8_t z=0;for(uint8_t i=0;i<NLP_UID_LEN;i++)z|=a[i];return !z;}
static uint8_t jitter(void){rng^=rng<<7;rng^=rng>>9;rng^=rng<<8;return (uint8_t)rng;}
static void handle(decoder*d,uint8_t from_usb){
 uint8_t op=d->bytes[2];uint8_t *dst=d->bytes+3;
 if(op&0x80){if(!from_usb)uart_send(d->bytes,d->need);return;}
 uint8_t local=!memcmp(dst,uid,NLP_UID_LEN);
 if(op==INFO&&d->bytes[1]==12&&(local||(from_usb&&zero_uid(dst)))){
  uint8_t b[19];make_info(b);if(from_usb){uart_send(b,sizeof(b));if(zero_uid(dst))enqueue(d->bytes,d->need);}else enqueue(b,sizeof(b));return;
 }
#ifdef NLP_TRACE
 if(op==TRACE_CTL&&local&&d->bytes[1]>=13){
  uint8_t action=d->bytes[14],p[38],b[54],n=6;
  p[0]=0;p[1]=phy_trace_state();p[2]=phy_trace_count();p[3]=0;write16(p+4,phy_get_ticks());
  /* ARM replies before capture; READ pages only after capture ended. */
  if(action==1&&d->bytes[1]==13&&!trace_armed&&phy_trace_state()!=1&&!queued&&!sending){
    trace_armed=1;trace_at=phy_ms()+10;trace_arm_deadline=phy_ms()+150;p[1]=5;p[2]=0;
  }else if(action==0&&d->bytes[1]==13){if(trace_armed)p[1]=5;}
  else if(action==2&&d->bytes[1]==14&&!trace_armed&&p[1]>=2){
    uint8_t start=d->bytes[15],count=p[2];
    p[3]=start;if(start>=count)p[0]=1;
    else{uint8_t end=count-start;if(end>16)end=16;for(uint8_t i=0;i<end;i++)write16(p+6+2*i,phy_trace_delta(start+i));n+=2*end;}
  }else p[0]=1;
  uint8_t len=app_frame(b,TRACE_CTL|0x80,uid,p,n);
  if(from_usb)uart_send(b,len);else enqueue(b,len);
  return;
 }
#endif
 if(op==CAPS&&local&&d->bytes[1]==12){
  uint8_t p[18],b[34];p[0]=0;p[1]=1;
#ifdef __AVR_ATmega328PB__
  p[2]=2;
#else
  p[2]=1;
#endif
  p[3]=4;p[4]=2;p[5]=5;p[6]=(bus_active?1:0)|(usb_active?2:0);p[7]=0;
  write16(p+8,26496);write16(p+10,RAMEND-RAMSTART+1);write16(p+12,(uint16_t)(uintptr_t)&__bss_end-RAMSTART);
  write16(p+14,SP-(uint16_t)(uintptr_t)&__bss_end);write16(p+16,phy_get_ticks());
  uint8_t len=app_frame(b,CAPS|0x80,uid,p,sizeof(p));if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==RESOURCE&&local&&d->bytes[1]==13){
  uint8_t index=d->bytes[14],p[24],b[40],n=0;uint16_t a=0,c=0;const char*name=0;
  p[0]=0;p[1]=index;p[2]=index+1;p[3]=index+1;p[4]=1;
  if(index==0){p[4]|=2|(led_mode?4:0);p[5]=GPIO;p[6]=0x0f;a=4;c=led_interval;name=name_gpio;n=7;}
  else if(index==1){uint8_t ls[15];lcd_status(ls);p[4]|=(ls[1]?2:0)|(ls[4]?4:0);p[5]=LCD;p[6]=0x0f;a=ls[0];c=ls[2];name=name_lcd;n=8;}
  else if(index==2){p[4]|=2;p[5]=ML;p[6]=1;a=1;c=link_ml_recommend();name=name_ml;n=7;}
  else if(index==3){p[4]|=2|(peer_active?4:0);p[5]=PEER_CTL;p[6]=7;a=peer_period;c=peer_rate;name=name_peer;n=9;}
  else{p[0]=1;p[2]=p[3]=p[4]=p[5]=p[6]=0;}
  write16(p+7,a);write16(p+9,c);p[11]=n;if(n)memcpy_P(p+12,name,n);
  uint8_t len=app_frame(b,RESOURCE|0x80,uid,p,12+n);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==PEER_JOB&&local&&!from_usb&&d->bytes[1]==26){
  const uint8_t*p=d->bytes+14;uint8_t rate=p[13];if(rate<12||rate>100)return;
  uint16_t ticket=read16(p+11);
  if(!peer_cache_valid||peer_cache_ticket!=ticket||peer_cache_rate!=rate||memcmp(peer_cache_uid,p,NLP_UID_LEN)){
   uint16_t start=TCNT1;peer_cache_prob=link_ml_predict(rate);peer_cache_cycles=TCNT1-start;peer_cache_ticket=ticket;peer_cache_rate=rate;memcpy(peer_cache_uid,p,NLP_UID_LEN);peer_cache_valid=1;peer_worker_exec++;
  }
  uint8_t payload[19],b[35];memcpy(payload,uid,NLP_UID_LEN);write16(payload+11,ticket);payload[13]=0;payload[14]=rate;write16(payload+15,peer_cache_prob);write16(payload+17,peer_cache_cycles);
  if(enqueue(b,app_frame(b,PEER_RESULT,p,payload,sizeof(payload)))){peer_served++;} return;
 }
 if(op==PEER_RESULT&&local&&!from_usb&&d->bytes[1]==31){
  const uint8_t*p=d->bytes+14;
  if(peer_active&&peer_attempt&&!memcmp(p,peer_worker,NLP_UID_LEN)&&read16(p+11)==peer_ticket&&p[13]==0&&p[14]==peer_rate){
   uint16_t now=phy_ms();peer_last_prob=read16(p+15);peer_last_cycles=read16(p+17);peer_last_rtt=now-peer_started;peer_completed++;peer_waiting=0;peer_attempt=0;peer_next=now+peer_period;
  }return;
 }
 if(op==PEER_CTL&&local&&d->bytes[1]>=13){
  uint8_t action=d->bytes[14],status=1,n=d->bytes[1];
  if(action==0&&n==13)status=0;
  else if(action==2&&n==13){peer_active=0;peer_waiting=0;peer_attempt=0;status=0;}
  else if(action==1&&n==27){const uint8_t*p=d->bytes+15;uint16_t period=read16(p+12);uint8_t rate=p[11];
   if(!zero_uid(p)&&memcmp(p,uid,NLP_UID_LEN)&&period>=500&&period<=10000&&rate>=12&&rate<=100){
    memcpy(peer_worker,p,NLP_UID_LEN);peer_rate=rate;peer_period=period;peer_active=1;peer_waiting=0;peer_attempt=0;peer_retries=0;peer_sent=peer_completed=peer_failed=peer_last_prob=peer_last_cycles=peer_last_rtt=0;peer_next=phy_ms()+period;status=0;
   }
  }
  uint8_t payload[35],b[51];payload[0]=status;payload[1]=peer_active;payload[2]=peer_waiting;payload[3]=peer_rate;write16(payload+4,peer_period);write16(payload+6,peer_sent);write16(payload+8,peer_completed);write16(payload+10,peer_failed);write16(payload+12,peer_last_prob);write16(payload+14,peer_last_cycles);write16(payload+16,peer_last_rtt);write16(payload+18,peer_served);memcpy(payload+20,peer_worker,NLP_UID_LEN);write16(payload+31,peer_retries);write16(payload+33,peer_worker_exec);
  uint8_t len=app_frame(b,PEER_CTL|0x80,uid,payload,sizeof(payload));if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==ML&&local&&d->bytes[1]==13){
  uint8_t rate=d->bytes[14],status=(rate<12||rate>100)?1:0;
  uint16_t start=TCNT1,prob=status?0:link_ml_predict(rate),elapsed=TCNT1-start;
  uint8_t b[24];b[0]=SYNC;b[1]=20;b[2]=ML|0x80;memcpy(b+3,uid,NLP_UID_LEN);
  b[14]=status;b[15]=rate;b[16]=(uint8_t)prob;b[17]=prob>>8;b[18]=link_ml_recommend();b[19]=1;b[20]=(uint8_t)elapsed;b[21]=elapsed>>8;
  uint16_t c=0xffff;for(uint8_t i=1;i<22;i++)c=crc(c,b[i]);b[22]=(uint8_t)c;b[23]=c>>8;
  if(from_usb)uart_send(b,sizeof(b));else enqueue(b,sizeof(b));return;
 }
 if(op==LCD&&local&&d->bytes[1]>=13){
  uint8_t action=d->bytes[14],status=2,n=d->bytes[1];
  if(action==0&&n==13)status=0;
  else if(action==1&&n==15)status=lcd_configure(d->bytes[15],d->bytes[16],phy_ms());
  else if(action==2&&n==45)status=lcd_set_text(d->bytes+15);
  else if(action==3&&n==19)status=lcd_set_clock(d->bytes+15,phy_ms());
  uint8_t b[32];b[0]=SYNC;b[1]=28;b[2]=LCD|0x80;memcpy(b+3,uid,NLP_UID_LEN);b[14]=status;lcd_status(b+15);
  uint16_t c=0xffff;for(uint8_t i=1;i<30;i++)c=crc(c,b[i]);b[30]=(uint8_t)c;b[31]=c>>8;
  if(from_usb)uart_send(b,sizeof(b));else enqueue(b,sizeof(b));return;
 }
 if(op==GPIO&&local&&d->bytes[1]==16){
  uint8_t action=d->bytes[14],pin=d->bytes[15],status=0;
  uint16_t arg=(uint16_t)d->bytes[16]|((uint16_t)d->bytes[17]<<8);
  if(pin!=4)status=1;
  else if(action==0){}
  else if(action==1&&arg<=1){led_mode=1;led_interval=0;led_write((uint8_t)arg);}
  else if(action==2&&arg>=20&&arg<=10000){led_mode=2;led_interval=arg;led_write(1);led_next=phy_ms()+arg;}
  else if(action==3){led_mode=0;led_interval=0;led_write(0);}
  else status=2;
  uint8_t b[24];b[0]=SYNC;b[1]=20;b[2]=GPIO|0x80;memcpy(b+3,uid,NLP_UID_LEN);
  b[14]=status;b[15]=pin;b[16]=led_mode;b[17]=!!(PIND&_BV(PD4));
  b[18]=(uint8_t)led_interval;b[19]=led_interval>>8;b[20]=(uint8_t)led_edges;b[21]=led_edges>>8;
  uint16_t c=0xffff;for(uint8_t i=1;i<22;i++)c=crc(c,b[i]);b[22]=(uint8_t)c;b[23]=c>>8;
  if(from_usb)uart_send(b,sizeof(b));else enqueue(b,sizeof(b));return;
 }
 if(op==PROBE&&local){
  d->bytes[2]|=0x80;uint16_t c=0xffff;
  for(uint8_t i=1;i<d->need-2;i++)c=crc(c,d->bytes[i]);
  d->bytes[d->need-2]=(uint8_t)c;d->bytes[d->need-1]=c>>8;
  if(from_usb)uart_send(d->bytes,d->need);else enqueue(d->bytes,d->need);return;
 }
 if((op==LEASE_RENEW||op==LEASE_RELEASE)&&zero_uid(dst)&&d->bytes[1]==12){
  uint16_t now=phy_ms();
  if(from_usb&&bus_active&&!enqueue(d->bytes,d->need))return;
  if(bus_active)bus_expire=now+(op==LEASE_RENEW?12000:300);
  if(from_usb&&usb_active)usb_expire=now+(op==LEASE_RENEW?12000:350);
  last_ota=now;return;
 }
 if(op==BUS_RATE&&zero_uid(dst)&&d->bytes[1]==14){
  uint16_t ticks=(uint16_t)d->bytes[14]|((uint16_t)d->bytes[15]<<8);
  if(ticks<160||ticks>2000||bus_active||bus_pending)return;
  if(from_usb&&!enqueue(d->bytes,d->need))return;
  bus_ticks_pending=ticks;bus_pending=1;bus_switch=phy_ms()+(from_usb?120:60);
  last_ota=phy_ms();return;
 }
 if(op==USB_RATE&&local&&from_usb&&d->bytes[1]==13&&!usb_active&&!usb_pending){
  uint8_t div=d->bytes[14];if(div!=7&&div!=3&&div!=1&&div!=0)return;
  d->bytes[2]|=0x80;uint16_t c=0xffff;for(uint8_t i=1;i<d->need-2;i++)c=crc(c,d->bytes[i]);
  d->bytes[d->need-2]=(uint8_t)c;d->bytes[d->need-1]=c>>8;uart_send(d->bytes,d->need);
  usb_div_pending=div;usb_pending=1;usb_switch=phy_ms()+70;last_ota=phy_ms();return;
 }
 if(op>=BEGIN&&op<=RUN)last_ota=phy_ms();
 if(local&&op==BEGIN&&d->bytes[1]==12+sizeof(nlp_manifest)){
  /* Boot-only entry request. Η αυθεντικοποίηση και η εγγραφή γίνονται στον immutable root.
     Δεν επιβεβαιώνεται η λήψη πριν απαντήσει ο Stage 0. */
  cli();wdt_enable(WDTO_15MS);for(;;){}
 }
 if(from_usb&&!local)enqueue(d->bytes,d->need);
}
int main(void){
 cli();MCUSR=0;wdt_disable();uart_init();phy_init();led_write(0);
#ifdef __AVR_ATmega328PB__
 uid[0]=1;for(uint8_t i=0;i<10;i++)uid[i+1]=boot_signature_byte_get(0x0e + i);
#else
 uid[0]=2;eeprom_read_block(uid+1,(void*)0,10);
#endif
 for(uint8_t i=1;i<NLP_UID_LEN;i++){rng=(rng*33)^uid[i];}
 if(!rng)rng=1;
 sei();last_hello=phy_ms();last_ota=phy_ms()-5000;
 for(;;){
  if(uart_fault){ATOMIC_BLOCK(ATOMIC_RESTORESTATE){uart_tail=uart_head;uart_fault=0;}usb.used=0;}
  for(uint8_t i=0;i<24&&uart_tail!=uart_head;i++){uint8_t b=uart_ring[uart_tail++];if(feed(&usb,b))handle(&usb,1);}
  uint8_t b;while(phy_receive(&b)){if(feed(&bus,b))handle(&bus,0);}
  uint8_t r=phy_result();if(sending&&r){sending=0;if(r==1||++attempts>=5)queued=0;else next_delay=2+(jitter()%12);}
  uint16_t now=phy_ms();led_tick(now);lcd_tick(now);
#ifdef NLP_TRACE
  phy_trace_tick();
  if(trace_armed&&!queued&&!sending&&due(now,trace_at)){
    if(phy_trace_start()){trace_armed=0;bus.used=0;}
    else if(due(now,trace_arm_deadline))trace_armed=0;
  }
  if(!trace_armed&&phy_trace_state()!=1)peer_tick(now);
#else
  peer_tick(now);
#endif
  if(bus_pending&&due(now,bus_switch)&&!queued&&!sending&&phy_set_ticks(bus_ticks_pending)){bus_pending=0;bus_active=1;bus_expire=now+12000;bus.used=0;}
  if(bus_active&&due(now,bus_expire)&&!queued&&!sending&&phy_set_ticks(1333)){bus_active=0;bus.used=0;last_hello=now;}
  if(usb_pending&&due(now,usb_switch)){uart_div(usb_div_pending);usb_pending=0;usb_active=1;usb_expire=now+12000;}
  if(usb_active&&due(now,usb_expire)){uart_div(7);usb_active=0;last_hello=now;}
  if(!bus_pending&&!bus_active&&!usb_pending&&!usb_active&&!queued&&(uint16_t)(now-last_ota)>4000&&(uint16_t)(now-last_hello)>1200+(rng%400)){
   uint8_t x[19];make_info(x);enqueue(x,sizeof(x));uart_send(x,sizeof(x));last_hello=now;next_delay=3+(jitter()%9);
  }
  if(queued&&!sending)sending=phy_send_bytes(q,queued,next_delay?next_delay:3);
 }
}
