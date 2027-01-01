/* Node application: USB gateway, discovery, peer jobs, services and bus routing. */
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
#include "lcd_rtc.h"
#include "link_ml.h"
#include "rtc_sync.h"
#ifdef NLP_TRACE
#include "packet_trace.h"
#endif
#if !defined(NLP_TRACE) || defined(NLP_COMBINED)
#include "shared_mem.h"
#endif
#include "maintenance_lease.h"
#include "tx_queue_deadline.h"
#ifdef NLP_COMBINED
#ifndef NLP_TRACE
#error NLP_COMBINED requires NLP_TRACE
#endif
#define NLP_COMBINED_NOINLINE __attribute__((noinline))
#else
#define NLP_COMBINED_NOINLINE
#endif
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
static nlp_packet_trace packet_trace;
_Static_assert(PHY_TRACE_MAX*2>=PKT_TRACE_CAPACITY,"packet trace buffer");
#endif
static uint16_t last_hello,last_ota,lcd_rtc_due;
static uint8_t next_delay;
static uint16_t rng=0x9e37;
static nlp_maintenance quiet;
static uint8_t quiet_restore_bcast;
extern uint8_t rtc_bcast_enabled(void);
/* Diagnostic-only counters; modular uint16_t, reset at MCU reset. */
static uint16_t diag_q_forward,diag_q_reply,diag_q_peer,diag_q_other,diag_tx_drop,diag_bus_crc,diag_deferred;
static uint8_t pending_q[PHY_MAX_FRAME],pending_len,pending_len2;
static uint16_t diag_third_deferred;
static uint16_t diag_queue_expired,diag_blocked_start,diag_rate_drop;
static uint8_t diag_lease_revert; /* rare event, saturates at 255 */
static nlp_tx_age tx_age;

extern void phy_diag_read(uint16_t *stop_errors,uint16_t *overflows);
extern uint16_t phy_tx_late(void);
extern uint8_t phy_recover_ticks(uint16_t ticks);

extern uint8_t __bss_end;
/* Approximate stack watermark: fill unused RAM below active main frame,
 * keep 32-byte guard; count contiguous unchanged pattern. */
static uint8_t stack_pattern(uint16_t a){return (uint8_t)(0xa5^(uint8_t)a);}
static void stack_mark(void){uint16_t end=SP;for(uint16_t i=(uint16_t)(uintptr_t)&__bss_end;i+32<end;i++)*(volatile uint8_t*)(uintptr_t)i=stack_pattern(i);}
static uint16_t stack_free_marked(void){uint16_t i=(uint16_t)(uintptr_t)&__bss_end;uint16_t end;ATOMIC_BLOCK(ATOMIC_RESTORESTATE){end=SP;}while(i<end&&*(volatile uint8_t*)(uintptr_t)i==stack_pattern(i))i++;return i-(uint16_t)(uintptr_t)&__bss_end;}

static const char name_gpio[] PROGMEM="gpio.d4";
static const char name_lcd[] PROGMEM="lcd.16x2";
static const char name_ml[] PROGMEM="ml.link";
static const char name_peer[] PROGMEM="peer.task";
static const char name_rtc[] PROGMEM="rtc.time";
#if !defined(NLP_TRACE) || defined(NLP_COMBINED)
static const char name_mem[] PROGMEM="mem.shared";
#endif

/* One autonomous peer job per node, with ticket matching and bounded timeout. */
static uint8_t peer_worker[NLP_UID_LEN],peer_active,peer_waiting,peer_rate,peer_attempt;
static uint8_t peer_cache_uid[NLP_UID_LEN],peer_cache_rate,peer_cache_valid;
static uint16_t peer_cache_ticket,peer_cache_prob,peer_cache_cycles,peer_retries,peer_worker_exec;
static uint8_t peer_reply_pending;
static uint16_t diag_peer_cached;

static uint16_t peer_period,peer_next,peer_deadline,peer_started,peer_ticket;
static uint16_t peer_sent,peer_completed,peer_failed,peer_last_prob,peer_last_cycles,peer_last_rtt,peer_served;
static uint16_t timer1_read_atomic(void){uint16_t t;ATOMIC_BLOCK(ATOMIC_RESTORESTATE){t=TCNT1;}return t;}
static uint16_t read16(const uint8_t*p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
static void write16(uint8_t*p,uint16_t x){p[0]=(uint8_t)x;p[1]=x>>8;}

/* D4/PD4 output uses the monotonic timer tick. */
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
/* bus_pending: 1=awaiting transmitted broadcast, 2=scheduled switch. */
static uint8_t bus_active,usb_active,usb_pending,usb_div_pending,bus_pending;
static uint8_t due(uint16_t now,uint16_t target){return (int16_t)(now-target)>=0;}
static uint16_t crc(uint16_t c,uint8_t b){c^=(uint16_t)b<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(c<<1)^0x1021:c<<1;return c;}
static uint8_t feed(decoder*d,uint8_t b){
 uint16_t now=phy_ms();
 if((uint16_t)(now-d->last)>10){
#ifdef NLP_TRACE
  if(d==&bus&&d->used)pkt_finish(&packet_trace,phy_trace_packet_buffer(),d->bytes,d->used,0,PKT_BYTE_GAP,now);
#endif
  d->used=0;
 }
 d->last=now;
 if(!d->used){if(b==SYNC){d->bytes[d->used++]=b;
#ifdef NLP_TRACE
  if(d==&bus&&packet_trace.state==PKT_ARMED)packet_trace.start=now;
#endif
 }return 0;}
 if(d->used==1){if(b<12||b>MAX_BODY){
#ifdef NLP_TRACE
  if(d==&bus){d->bytes[1]=b;pkt_finish(&packet_trace,phy_trace_packet_buffer(),d->bytes,2,0,PKT_BAD_LENGTH,now);}
#endif
  d->used=0;return 0;}d->need=b+4;}
 d->bytes[d->used++]=b;if(d->used!=d->need)return 0;
 uint16_t c=0xffff;for(uint8_t i=1;i<d->need-2;i++)c=crc(c,d->bytes[i]);
 uint8_t valid=(d->bytes[d->need-2]==(uint8_t)c&&d->bytes[d->need-1]==(uint8_t)(c>>8));
#ifdef NLP_TRACE
 if(d==&bus)pkt_finish(&packet_trace,phy_trace_packet_buffer(),d->bytes,d->need,valid,PKT_END_FRAME,now);
#endif
 if(!valid&&d==&bus){diag_bus_crc++;}d->used=0;return valid;
}
static void uart_init(void){UCSR0A=_BV(U2X0);UBRR0=(F_CPU+4UL*NLP_UART_BAUD)/(8UL*NLP_UART_BAUD)-1;UCSR0B=_BV(RXEN0)|_BV(TXEN0)|_BV(RXCIE0);UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);}
static void uart_send(const uint8_t*b,uint8_t n){while(n--){while(!(UCSR0A&_BV(UDRE0))){}UDR0=*b++;}}
static void uart_div(uint8_t div){
 UCSR0B=0;uart_head=uart_tail=uart_fault=0;UBRR0=div;UCSR0A=_BV(U2X0);UCSR0B=_BV(RXEN0)|_BV(TXEN0)|_BV(RXCIE0);usb.used=0;
}
static uint8_t enqueue(const uint8_t*b,uint8_t n){
 if(queued){
  /* Two compact pending frames may share the existing 162-byte storage.
   * A long frame still has the full buffer when no second frame is present. */
  if(!pending_len2&&(uint16_t)pending_len+n<=PHY_MAX_FRAME){
   memcpy(pending_q+pending_len,b,n);
   if(pending_len){pending_len2=n;tx_age.pending2=phy_ms();diag_third_deferred++;}else{pending_len=n;tx_age.pending=phy_ms();}
   diag_deferred++;return 1;
  }
  uint8_t op=b[2];
  if(op==PEER_JOB||op==PEER_RESULT)diag_q_peer++;
  else if(op&0x80)diag_q_reply++;
  else if(op==PROBE||op==CAPS||op==RESOURCE)diag_q_forward++;
  else diag_q_other++;
  return 0;
 }
 memcpy(q,b,n);queued=n;tx_age.active=phy_ms();attempts=0;return 1;
}
static uint8_t app_frame(uint8_t*out,uint8_t op,const uint8_t*dest,const uint8_t*payload,uint8_t len){
 out[0]=SYNC;out[1]=12+len;out[2]=op;memcpy(out+3,dest,NLP_UID_LEN);if(payload!=out+14)memcpy(out+14,payload,len);
 uint16_t c=0xffff;for(uint8_t i=1;i<14+len;i++)c=crc(c,out[i]);out[14+len]=(uint8_t)c;out[15+len]=c>>8;return 16+len;
}
/* Retain a computed response in the existing worker cache when both TX
 * slots are occupied. Build directly into a free slot, no extra frame RAM. */
static uint8_t peer_reply_flush(void){
 if(!peer_reply_pending)return 1;
 if(queued&&(pending_len2||(uint16_t)pending_len+35>PHY_MAX_FRAME))return 0;
 uint8_t *b=queued?pending_q+pending_len:q;
 b[0]=SYNC;b[1]=31;b[2]=PEER_RESULT;memcpy(b+3,peer_cache_uid,NLP_UID_LEN);
 memcpy(b+14,uid,NLP_UID_LEN);write16(b+25,peer_cache_ticket);
 b[27]=0;b[28]=peer_cache_rate;write16(b+29,peer_cache_prob);write16(b+31,peer_cache_cycles);
 uint16_t c=0xffff;for(uint8_t i=1;i<33;i++)c=crc(c,b[i]);write16(b+33,c);
 if(queued){if(pending_len){pending_len2=35;tx_age.pending2=phy_ms();diag_third_deferred++;}else{pending_len=35;tx_age.pending=phy_ms();}diag_deferred++;}else{queued=35;tx_age.active=phy_ms();attempts=0;}
 peer_reply_pending=0;peer_served++;return 1;
}
static void promote_pending(void){
 if(!pending_len)return;
 memcpy(q,pending_q,pending_len);queued=pending_len;
 if(pending_len2)memmove(pending_q,pending_q+pending_len,pending_len2);
 pending_len=pending_len2;pending_len2=0;nlp_tx_promote_age(&tx_age);attempts=0;
}
/* A queued frame cannot live indefinitely while D8 remains occupied. A
 * completed/in-flight frame is never overwritten by the main loop. */
static uint8_t zero_uid(const uint8_t *u);
static void queue_expire(uint16_t now){
 while(queued&&!sending&&nlp_tx_expired(now,tx_age.active)){
  diag_queue_expired++;if(!attempts)diag_blocked_start++;
  if(bus_pending==1&&q[2]==BUS_RATE&&q[1]==14&&zero_uid(q+3))bus_pending=0;
  rtc_tx_done(q[2],0,now,q+14);queued=0;promote_pending();
 }
}
static void queue_rate_discard(uint16_t now){
 while(queued&&!sending){diag_rate_drop++;rtc_tx_done(q[2],0,now,q+14);queued=0;promote_pending();}
}
/* Complete a scheduled switch even when D8 is low; the PHY releases its
 * open-drain pin, aborts only receive/trace, and never drives HIGH. */
static uint8_t rate_transition(uint16_t now,uint16_t ticks){
 if(sending)return 0;
 queue_rate_discard(now);
 if(peer_reply_pending){peer_reply_pending=0;diag_rate_drop++;}
 if(!phy_recover_ticks(ticks))return 0;
 bus.used=0;
#ifdef NLP_TRACE
 trace_armed=0;
 if(packet_trace.state==PKT_ARMED){packet_trace.state=PKT_TIMEOUT;packet_trace.count=0;packet_trace.crc_ok=0;packet_trace.reason=3;packet_trace.end=now;}
#endif
 return 1;
}
static void quiet_resume(uint16_t now){
 if(quiet_restore_bcast)rtc_source(3);
 quiet_restore_bcast=0;
 if(peer_active){if(peer_waiting)peer_deadline=now+500;else peer_next=now+peer_period;}
}
static void quiet_poll(uint16_t now){if(maintenance_expire(&quiet,now))quiet_resume(now);}
static void peer_tick(uint16_t now){
 if(quiet.active||!peer_active)return;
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
#if !defined(NLP_TRACE) || defined(NLP_COMBINED)
#define SM_REQ 0x70
#define SM_RESULT 0x71
#define SM_JOB_CTL 0x72
#define SM_JOB_TIMEOUT 6
#define SM_JOB_BUSY 7
static nlp_shared_mem shared_mem;
typedef struct {uint8_t owner[NLP_UID_LEN],state,error,local_block,remote_block,attempts,waiting;uint16_t ticket,deadline,overall;uint32_t local_epoch,local_version,remote_epoch,remote_version,operation_id,original_local_version;} sm_copy_job;
static sm_copy_job memjob;
static uint32_t sm_get32(const uint8_t*p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static void sm_put32(uint8_t*p,uint32_t v){p[0]=(uint8_t)v;p[1]=(uint8_t)(v>>8);p[2]=(uint8_t)(v>>16);p[3]=(uint8_t)(v>>24);}
/* One authority per block. All memory access is to the bounded virtual pool,
 * never to arbitrary addresses. Host responses and on-bus peer responses differ. */
static void NLP_COMBINED_NOINLINE sm_serve(decoder*d,uint8_t from_usb){
 const uint8_t*in=d->bytes+14;uint8_t n=d->bytes[1]-12;
 if(n<14)return;
 uint8_t code=in[0],extended=code&0x80,action=code&0x7f,status=SM_BAD_OPCODE,count=0,b[77],*p=b+14,replayed=0;
 uint32_t epoch=shared_mem.epoch,version=0,operation=0;
 if(from_usb&&!zero_uid(in+1))return;
 if(extended){if(n<18)return;n-=4;operation=sm_get32(in+n);if(!operation)return;}
 if(action==0&&n==14){status=SM_OK;count=2;p[24]=SM_BLOCKS;p[25]=SM_BYTES;}
 else if(action==1&&n==18)status=sm_open(&shared_mem,sm_get32(in+14),&epoch);
 else if(action==2&&n==21){status=sm_read(&shared_mem,sm_get32(in+14),in[18],in[19],in[20],p+24,&version);if(!status)count=in[20];}
 else if(action==3&&n>=25&&in[20]<=SM_BYTES&&n==25+in[20]){
  if(extended)status=sm_cas_tx(&shared_mem,sm_get32(in+14),in[18],in[19],in[20],sm_get32(in+21),in+25,in+1,operation,&version,&replayed);
  else status=sm_cas(&shared_mem,sm_get32(in+14),in[18],in[19],in[20],sm_get32(in+21),in+25,&version);
 }
 p[0]=code;p[1]=status;write16(p+2,read16(in+12));memcpy(p+4,uid,NLP_UID_LEN);sm_put32(p+15,epoch);sm_put32(p+19,version);p[23]=count;
 uint8_t len=24+count;if(extended){sm_put32(p+len,operation);p[len+4]=replayed;len+=5;}
 uint8_t host=zero_uid(in+1);len=app_frame(b,host?0xf0:SM_RESULT,host?uid:in+1,p,len);
 if(from_usb&&host)uart_send(b,len);else enqueue(b,len);
}
static void NLP_COMBINED_NOINLINE sm_receive(decoder*d){
 const uint8_t*p=d->bytes+14;uint8_t n=d->bytes[1]-12;
 uint8_t ext=memjob.operation_id!=0;
 if(memjob.state!=1||!memjob.waiting||n<24||p[0]!=(ext?0x82:2)||read16(p+2)!=memjob.ticket||memcmp(p+4,memjob.owner,NLP_UID_LEN))return;
 if(p[23]>SM_BYTES||n!=24+p[23]+(ext?5:0))return;
 if(ext&&(sm_get32(p+24+p[23])!=memjob.operation_id||p[28+p[23]]))return;
 memjob.waiting=0;memjob.remote_version=sm_get32(p+19);
 if(p[1]||sm_get32(p+15)!=memjob.remote_epoch||p[23]!=SM_BYTES){memjob.state=3;memjob.error=p[1]?p[1]:SM_BAD_EPOCH;return;}
 memjob.error=sm_cas(&shared_mem,memjob.local_epoch,memjob.local_block,0,SM_BYTES,memjob.local_version,p+24,&memjob.local_version);
 memjob.state=memjob.error?3:2;
}
/* Nonblocking peer read and local CAS. A retry rereads the owner; a stale local
 * version is rejected (no overwrite), even if the request took several retries. */
static void sm_job_tick(uint16_t now){
 if(memjob.state!=1||quiet.active)return;
 if(due(now,memjob.overall)){memjob.state=3;memjob.error=SM_JOB_TIMEOUT;return;}
 if(memjob.waiting&&!due(now,memjob.deadline))return;
 if(memjob.waiting)memjob.waiting=0;
 if(memjob.attempts>=3){memjob.state=3;memjob.error=SM_JOB_TIMEOUT;return;}
 if(queued)return;
 uint8_t b[41],*p=b+14,n=21;p[0]=memjob.operation_id?0x82:2;memcpy(p+1,uid,NLP_UID_LEN);write16(p+12,memjob.ticket);sm_put32(p+14,memjob.remote_epoch);p[18]=memjob.remote_block;p[19]=0;p[20]=SM_BYTES;
 if(memjob.operation_id){sm_put32(p+21,memjob.operation_id);n+=4;}
 if(enqueue(b,app_frame(b,SM_REQ,memjob.owner,p,n))){memjob.attempts++;memjob.waiting=1;memjob.deadline=now+500;}
}
static void NLP_COMBINED_NOINLINE sm_job_ctl(decoder*d,uint8_t from_usb){
 const uint8_t*in=d->bytes+14;uint8_t n=d->bytes[1]-12,rc=SM_BAD_OPCODE;
 uint32_t query=0;
 if((n==6&&in[0]==0&&in[1]==1)||(n==34&&in[0]==1)){n-=4;query=sm_get32(in+n);if(!query)return;}
 uint8_t extended=(n==2&&in[0]==0&&in[1]==1)||(n==30&&in[0]==1);
 if((n==1&&in[0]==0)||(n==2&&extended))rc=SM_OK;
 else if((n==26||n==30)&&in[0]==1){
  uint32_t remote=sm_get32(in+12),local_epoch=sm_get32(in+18),expected=sm_get32(in+22);
  uint32_t operation=extended?sm_get32(in+26):0;
  if(extended&&!operation)rc=SM_BAD_RANGE;
  else if(extended&&operation==memjob.operation_id&&memjob.state){
   rc=(!memcmp(memjob.owner,in+1,NLP_UID_LEN)&&remote==memjob.remote_epoch&&local_epoch==memjob.local_epoch&&expected==memjob.original_local_version&&in[16]==memjob.remote_block&&in[17]==memjob.local_block)?SM_OK:SM_TX_MISMATCH;
  } /* same ID requires exactly the same request; never execute twice */
  else if(memjob.state==1)rc=SM_JOB_BUSY;
#ifdef NLP_COMBINED
  else if(trace_armed||phy_trace_busy())rc=SM_JOB_BUSY;
#endif
  else if(zero_uid(in+1)||!memcmp(in+1,uid,NLP_UID_LEN)||!remote||in[16]>=SM_BLOCKS)rc=SM_BAD_RANGE;
  else{
   rc=sm_validate(&shared_mem,local_epoch,in[17],0,SM_BYTES);
   if(!rc&&shared_mem.version[in[17]]!=expected)rc=SM_CONFLICT;
   if(!rc){memcpy(memjob.owner,in+1,NLP_UID_LEN);memjob.state=1;memjob.error=memjob.attempts=memjob.waiting=0;memjob.ticket++;memjob.overall=phy_ms()+3000;
    memjob.operation_id=operation;memjob.remote_epoch=remote;memjob.local_epoch=local_epoch;memjob.local_version=expected;memjob.original_local_version=expected;memjob.remote_version=0;memjob.remote_block=in[16];memjob.local_block=in[17];}
  }
 }
 uint8_t b[38],*p=b+14;p[0]=rc;p[1]=memjob.state;p[2]=memjob.error;p[3]=memjob.attempts;write16(p+4,memjob.ticket);sm_put32(p+6,memjob.local_version);sm_put32(p+10,memjob.remote_version);
 sm_put32(p+14,memjob.operation_id);
 uint8_t nout=extended?18:14;if(query){sm_put32(p+18,query);nout=22;}uint8_t len=app_frame(b,0xf2,uid,p,nout);if(from_usb)uart_send(b,len);else enqueue(b,len);
}
#endif
#ifdef NLP_COMBINED
static void __attribute__((noinline)) handle_regular(decoder*d,uint8_t from_usb){
#else
static void handle(decoder*d,uint8_t from_usb){
#endif
 uint8_t op=d->bytes[2];uint8_t *dst=d->bytes+3;
 if(op&0x80){if(!from_usb)uart_send(d->bytes,d->need);return;}
 uint8_t local=!memcmp(dst,uid,NLP_UID_LEN);
#if !defined(NLP_TRACE) && !defined(NLP_COMBINED)
 if(op==SM_REQ&&local){sm_serve(d,from_usb);return;}
 if(op==SM_RESULT&&local&&!from_usb){sm_receive(d);return;}
 if(op==SM_JOB_CTL&&local&&d->bytes[1]>=13){sm_job_ctl(d,from_usb);return;}
#endif
 if(op==INFO&&d->bytes[1]==12&&(local||(from_usb&&zero_uid(dst)))){
  uint8_t b[19];make_info(b);if(from_usb){uart_send(b,sizeof(b));if(zero_uid(dst))enqueue(d->bytes,d->need);}else enqueue(b,sizeof(b));return;
 }
#ifdef NLP_TRACE
 if(op==0x6e&&local&&d->bytes[1]>=13){
  uint8_t action=d->bytes[14],b[51],*p=b+14,n=11,offset=0;
  p[0]=0;
  if(action==1&&d->bytes[1]==14&&!trace_armed&&!phy_trace_busy()&&packet_trace.state!=PKT_ARMED&&!queued&&!sending){
   if(phy_trace_packet_reset())pkt_arm(&packet_trace,d->bytes[15],phy_ms());else p[0]=1;
  }else if(action==0&&d->bytes[1]==13){}
  else if(action==3&&d->bytes[1]==13&&packet_trace.state==PKT_ARMED){packet_trace.state=PKT_IDLE;packet_trace.count=0;}
  else if(action==2&&d->bytes[1]==14&&(packet_trace.state==PKT_FULL||packet_trace.state==PKT_PARTIAL)){
   offset=d->bytes[15];if(offset>=packet_trace.count)p[0]=1;
   else{uint8_t count=packet_trace.count-offset;if(count>24)count=24;volatile uint8_t *store=phy_trace_packet_buffer();
    for(uint8_t i=0;i<count;i++)p[n++]=store[offset+i];}
  }else p[0]=1;
  p[1]=packet_trace.state;p[2]=packet_trace.count;p[3]=offset;p[4]=packet_trace.crc_ok;p[5]=packet_trace.reason;p[6]=packet_trace.filter;
  write16(p+7,packet_trace.start);write16(p+9,packet_trace.end);
  uint8_t len=app_frame(b,0xee,uid,p,n);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==TRACE_CTL&&local&&d->bytes[1]>=13){
  uint8_t action=d->bytes[14],b[54],*p=b+14,n=6;
  p[0]=0;p[1]=phy_trace_state();p[2]=phy_trace_count();p[3]=0;write16(p+4,phy_get_ticks());
  /* ARM replies before capture; READ pages only after capture ended. */
  if(action==1&&d->bytes[1]==13&&!trace_armed&&!phy_trace_busy()&&packet_trace.state!=PKT_ARMED&&!queued&&!sending
#ifdef NLP_COMBINED
    &&memjob.state!=1
#endif
  ){
    packet_trace.state=PKT_IDLE;packet_trace.count=0;trace_armed=1;trace_at=phy_ms()+10;trace_arm_deadline=phy_ms()+150;p[1]=5;p[2]=0;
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
 if(op==0x61&&local&&from_usb&&d->bytes[1]>=13){
  uint8_t action=d->bytes[14],b[46],*p=b+14;p[0]=0;
  if(action==1&&d->bytes[1]==15)rtc_read(read16(d->bytes+15));
  else if(action==2&&d->bytes[1]==22)p[0]=rtc_set(read16(d->bytes+15),d->bytes+17);
  else if(action==3&&d->bytes[1]==14&&d->bytes[15]<=3)rtc_source(d->bytes[15]);
  else if(action!=0||d->bytes[1]!=13)return;
  rtc_diag_status(p+1);uart_send(b,app_frame(b,0xe1,uid,p,sizeof(b)-16));return;
 }
 if((op==0x62||op==0x63||op==0x67)&&!from_usb&&zero_uid(dst)){
  rtc_rx(op,d->bytes+14,d->bytes[1]-12,phy_ms());return;
 }
 if(op==0x65&&local&&d->bytes[1]==12){uint8_t b[60],*p=b+14;rtc_state(p);uint8_t len=app_frame(b,0xe5,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;}
 if(op==0x66&&local&&d->bytes[1]==14){rtc_event_request(read16(d->bytes+14));return;}
 if(op==0x68&&local&&d->bytes[1]==12){uint8_t b[31],*p=b+14;rtc_event_status(p);uint8_t len=app_frame(b,0xe8,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;}
 if(op==0x6c&&local&&(d->bytes[1]==13||d->bytes[1]==17)){
  uint8_t action=d->bytes[14],b[22],*p=b+14;uint16_t now=phy_ms();quiet_poll(now);
  uint8_t was=quiet.active,status=1;
  if((action==0&&d->bytes[1]==13)||(action!=0&&d->bytes[1]==17)){
   uint16_t token=action?read16(d->bytes+15):0,ttl=action?read16(d->bytes+17):0;
   status=maintenance_command(&quiet,action,token,ttl,now);
   if(!status&&!was&&quiet.active){quiet_restore_bcast=rtc_bcast_enabled();if(quiet_restore_bcast)rtc_source(2);}
   if(!status&&was&&!quiet.active)quiet_resume(now);
  }
  p[0]=status;p[1]=quiet.active;write16(p+2,quiet.token);write16(p+4,maintenance_remaining(&quiet,now));
  uint8_t len=app_frame(b,0xec,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==0x6b&&local&&(d->bytes[1]==12||(d->bytes[1]==13&&d->bytes[14]==1))){
  uint8_t extended=d->bytes[1]==13;uint16_t stop_errors,overflows;uint8_t b[42],*p=b+14;
  phy_diag_read(&stop_errors,&overflows);
  write16(p,diag_q_forward);write16(p+2,diag_q_reply);write16(p+4,diag_q_peer);
  write16(p+6,diag_q_other);write16(p+8,diag_tx_drop);write16(p+10,diag_bus_crc);
  write16(p+12,phy_collisions());write16(p+14,stop_errors);write16(p+16,overflows);write16(p+18,diag_deferred);write16(p+20,diag_peer_cached);write16(p+22,diag_third_deferred);
  if(extended)write16(p+24,phy_tx_late());
  uint8_t len=app_frame(b,0xeb,uid,p,extended?26:24);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==0x6f&&local&&d->bytes[1]==12){
  uint8_t b[24],*p=b+14;write16(p,diag_queue_expired);write16(p+2,diag_blocked_start);
  write16(p+4,diag_rate_drop);write16(p+6,diag_lease_revert);
  uint8_t len=app_frame(b,0xef,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==0x6d&&local&&d->bytes[1]==12){uint8_t b[26],*p=b+14;rtc_recovery_diag(p);uint8_t len=app_frame(b,0xed,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;}
 if(op==0x6a&&local&&d->bytes[1]==12){uint8_t b[54],*p=b+14;lcd_rtc_buffer(p);uint8_t len=app_frame(b,0xea,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;}
 if(op==0x69&&local&&d->bytes[1]==12){uint8_t b[22],*p=b+14;uint16_t sp;ATOMIC_BLOCK(ATOMIC_RESTORESTATE){sp=SP;}write16(p,(uint16_t)(uintptr_t)&__bss_end-RAMSTART);write16(p+2,sp-(uint16_t)(uintptr_t)&__bss_end);write16(p+4,stack_free_marked());uint8_t len=app_frame(b,0xe9,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;}
 if(op==CAPS&&local&&d->bytes[1]==12){
  uint8_t b[34],*p=b+14;p[0]=0;p[1]=1;
#ifdef __AVR_ATmega328PB__
  p[2]=2;
#else
  p[2]=1;
#endif
  p[3]=5;p[4]=2;p[5]=5;p[6]=(bus_active?1:0)|(usb_active?2:0);p[7]=0;
#if !defined(NLP_TRACE) || defined(NLP_COMBINED)
  p[3]=6;p[5]=6;
#endif
  write16(p+8,26496);write16(p+10,RAMEND-RAMSTART+1);write16(p+12,(uint16_t)(uintptr_t)&__bss_end-RAMSTART);
  write16(p+14,SP-(uint16_t)(uintptr_t)&__bss_end);write16(p+16,phy_get_ticks());
  uint8_t len=app_frame(b,CAPS|0x80,uid,p,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==RESOURCE&&local&&d->bytes[1]==13){
  uint8_t index=d->bytes[14],b[40],*p=b+14,n=0;uint16_t a=0,c=0;const char*name=0;
  p[0]=0;p[1]=index;p[2]=index+1;p[3]=index+1;p[4]=1;
  if(index==0){p[4]|=2|(led_mode?4:0);p[5]=GPIO;p[6]=0x0f;a=4;c=led_interval;name=name_gpio;n=7;}
  else if(index==1){uint8_t ls[15];lcd_status(ls);p[4]|=(ls[1]?2:0)|(ls[4]?4:0);p[5]=LCD;p[6]=0x1f;a=ls[0];c=ls[2];name=name_lcd;n=8;}
  else if(index==2){p[4]|=2;p[5]=ML;p[6]=1;a=1;c=link_ml_recommend();name=name_ml;n=7;}
  else if(index==3){p[4]|=2|(peer_active?4:0);p[5]=PEER_CTL;p[6]=7;a=peer_period;c=peer_rate;name=name_peer;n=9;}
  else if(index==4){uint8_t q=rtc_quality();p[4]|=(q?2|4:0);p[5]=0x65;p[6]=1;a=q;c=rtc_detected();name=name_rtc;n=8;}
#if !defined(NLP_TRACE) || defined(NLP_COMBINED)
  else if(index==5){p[4]|=2|(shared_mem.epoch?4:0);p[5]=SM_REQ;p[6]=0x0f;a=SM_BLOCKS;c=SM_BYTES;name=name_mem;n=10;}
#endif
  else{p[0]=1;p[2]=p[3]=p[4]=p[5]=p[6]=0;}
  write16(p+7,a);write16(p+9,c);p[11]=n;if(n)memcpy_P(p+12,name,n);
  uint8_t len=app_frame(b,RESOURCE|0x80,uid,p,12+n);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==PEER_JOB&&local&&!from_usb&&d->bytes[1]==26){
  const uint8_t*p=d->bytes+14;uint8_t rate=p[13];if(rate<12||rate>100)return;
  uint16_t ticket=read16(p+11);
  uint8_t same=peer_cache_valid&&peer_cache_ticket==ticket&&peer_cache_rate==rate&&!memcmp(peer_cache_uid,p,NLP_UID_LEN);
  if(peer_reply_pending&&!same&&!peer_reply_flush()){diag_q_peer++;return;} /* preserve earlier response */
  if(!same){
   uint16_t start=timer1_read_atomic();peer_cache_prob=link_ml_predict(rate);peer_cache_cycles=timer1_read_atomic()-start;peer_cache_ticket=ticket;peer_cache_rate=rate;memcpy(peer_cache_uid,p,NLP_UID_LEN);peer_cache_valid=1;peer_worker_exec++;
  }
  uint8_t already=peer_reply_pending;peer_reply_pending=1;
  if(!peer_reply_flush()&&!already)diag_peer_cached++;
  return;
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
  uint8_t b[51],*payload=b+14;payload[0]=status;payload[1]=peer_active;payload[2]=peer_waiting;payload[3]=peer_rate;write16(payload+4,peer_period);write16(payload+6,peer_sent);write16(payload+8,peer_completed);write16(payload+10,peer_failed);write16(payload+12,peer_last_prob);write16(payload+14,peer_last_cycles);write16(payload+16,peer_last_rtt);write16(payload+18,peer_served);memcpy(payload+20,peer_worker,NLP_UID_LEN);write16(payload+31,peer_retries);write16(payload+33,peer_worker_exec);
  uint8_t len=app_frame(b,PEER_CTL|0x80,uid,payload,sizeof(b)-16);if(from_usb)uart_send(b,len);else enqueue(b,len);return;
 }
 if(op==ML&&local&&d->bytes[1]==13){
  uint8_t rate=d->bytes[14],status=(rate<12||rate>100)?1:0;
  uint16_t start=timer1_read_atomic(),prob=status?0:link_ml_predict(rate),elapsed=timer1_read_atomic()-start;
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
  else if(action==4&&n==29)status=lcd_set_rtc_header(d->bytes+15);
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
  if(from_usb&&usb_active&&!due(now,usb_expire))usb_expire=now+(op==LEASE_RENEW?12000:350);
  if(from_usb&&bus_active&&!due(now,bus_expire)&&!enqueue(d->bytes,d->need))return;
  if(bus_active&&!due(now,bus_expire))bus_expire=now+(op==LEASE_RENEW?12000:300);
  last_ota=now;return;
 }
 if(op==BUS_RATE&&zero_uid(dst)&&d->bytes[1]==14){
  uint16_t ticks=(uint16_t)d->bytes[14]|((uint16_t)d->bytes[15]<<8);
  if(ticks<160||ticks>2000||bus_active||bus_pending)return;
  if(from_usb&&!enqueue(d->bytes,d->need))return;
  bus_ticks_pending=ticks;bus_pending=from_usb?1:2;bus_switch=phy_ms()+60;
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
  /* Enter Stage 0 for an authenticated update. Only the root writes firmware.
     Wait for the Stage 0 response before acknowledging the request. */
  cli();wdt_enable(WDTO_15MS);for(;;){}
 }
 if(from_usb&&!local)enqueue(d->bytes,d->need);
}
#ifdef NLP_COMBINED
static void __attribute__((noinline)) handle(decoder*d,uint8_t from_usb){
#if !defined(NLP_TRACE) || defined(NLP_COMBINED)
 uint8_t op=d->bytes[2];uint8_t local=!memcmp(d->bytes+3,uid,NLP_UID_LEN);
 if(op==SM_REQ&&local){sm_serve(d,from_usb);return;}
 if(op==SM_RESULT&&local&&!from_usb){sm_receive(d);return;}
 if(op==SM_JOB_CTL&&local&&d->bytes[1]>=13){sm_job_ctl(d,from_usb);return;}
#endif
 handle_regular(d,from_usb);
}
#endif
static void __attribute__((noinline)) service_tick(void){
  uint8_t r=phy_result();if(sending&&r){sending=0;if(r==1||++attempts>=5){if(r!=1)diag_tx_drop++;if(bus_pending==1&&q[2]==BUS_RATE&&q[1]==14&&zero_uid(q+3)){bus_pending=r==1?2:0;bus_switch=phy_ms()+60;}if(r==1&&q[2]==PROBE&&zero_uid(q+3))rtc_trace_stamp(read16(q+queued-2),phy_ms());rtc_tx_done(q[2],r==1,phy_ms(),q+14);queued=0;
   /* PHY ISR has released the active borrowed buffer. Promote only now. */
   promote_pending();
}else next_delay=2+(jitter()%12);}
  uint16_t now=phy_ms();queue_expire(now);
  if(bus_pending==2&&due(now,bus_switch)&&rate_transition(now,bus_ticks_pending)){bus_pending=0;bus_active=1;bus_expire=now+12000;}
  if(bus_active&&due(now,bus_expire)&&rate_transition(now,1333)){bus_active=0;if(diag_lease_revert!=255)diag_lease_revert++;last_hello=now;}
  (void)peer_reply_flush();
  quiet_poll(now);led_tick(now);rtc_tick(now);if(!rtc_busy()){if(lcd_rtc_enabled()&&(uint16_t)(now-lcd_rtc_due)>=250){uint8_t f[6],v,dst;int16_t t;uint8_t q=rtc_display_data(f,&t,&v,&dst);lcd_rtc_display(f,q,t,v,dst);lcd_rtc_due=now;}lcd_tick(now);}
  if(!quiet.active&&!queued&&!sending
#ifdef NLP_TRACE
  &&!trace_armed&&!phy_trace_busy()
#endif
  ){uint8_t n;uint8_t op=rtc_tx_frame(q+14,uid,&n);if(op){
    q[0]=SYNC;q[1]=12+n;q[2]=op;memset(q+3,0,NLP_UID_LEN);
    uint16_t c=0xffff;for(uint8_t i=1;i<14+n;i++)c=crc(c,q[i]);q[14+n]=(uint8_t)c;q[15+n]=c>>8;queued=16+n;tx_age.active=phy_ms();attempts=0;
  }}
#ifdef NLP_TRACE
  phy_trace_tick();
  if(trace_armed&&!queued&&!sending&&due(now,trace_at)){
    if(phy_trace_start()){trace_armed=0;bus.used=0;}
    else if(due(now,trace_arm_deadline))trace_armed=0;
  }
#ifdef NLP_COMBINED
  if(!trace_armed&&!phy_trace_busy()){
    sm_job_tick(now);
    peer_tick(now);
  }
#else
  if(!trace_armed&&!phy_trace_busy())peer_tick(now);
#endif
#else
  sm_job_tick(now);peer_tick(now);
#endif
  if(usb_pending&&due(now,usb_switch)){uart_div(usb_div_pending);usb_pending=0;usb_active=1;usb_expire=now+12000;}
  if(usb_active&&due(now,usb_expire)){uart_div(7);usb_active=0;last_hello=now;}
  if(!quiet.active&&!bus_pending&&!bus_active&&!usb_pending&&!usb_active&&!queued&&(uint16_t)(now-last_ota)>4000&&(uint16_t)(now-last_hello)>1200+(rng%400)){
   uint8_t x[19];make_info(x);enqueue(x,sizeof(x));uart_send(x,sizeof(x));last_hello=now;next_delay=3+(jitter()%9);
  }
  if(queued&&!sending&&bus_pending!=2&&!(bus_active&&due(phy_ms(),bus_expire)))sending=phy_send_bytes(q,queued,next_delay?next_delay:3);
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
 stack_mark();sei();last_hello=phy_ms();last_ota=phy_ms()-5000;
 for(;;){
  if(uart_fault){ATOMIC_BLOCK(ATOMIC_RESTORESTATE){uart_tail=uart_head;uart_fault=0;}usb.used=0;}
  for(uint8_t i=0;i<24&&uart_tail!=uart_head;i++){uint8_t b=uart_ring[uart_tail++];if(feed(&usb,b))handle(&usb,1);}
  uint8_t b;while(phy_receive(&b)){if(feed(&bus,b))handle(&bus,0);}
#ifdef NLP_TRACE
  if(packet_trace.state==PKT_ARMED){uint16_t pkt_now=phy_ms();
   if(bus.used&&(uint16_t)(pkt_now-bus.last)>10){pkt_finish(&packet_trace,phy_trace_packet_buffer(),bus.bytes,bus.used,0,PKT_BYTE_GAP,pkt_now);bus.used=0;}
   pkt_expire(&packet_trace,pkt_now);
  }
#endif
  service_tick();
 }
}
