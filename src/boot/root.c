#include <avr/io.h>
#include <avr/boot.h>
#include <avr/eeprom.h>
#include <avr/wdt.h>
#include <avr/interrupt.h>
#include <avr/pgmspace.h>
#include <string.h>
#include "update.h"
#ifndef NLP_TEST_BUILD
#ifndef NLP_KEY_BYTES
#error Production boot requires private per-device key header
#endif
#else
#define NLP_KEY_BYTES {0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0}
#endif
#ifndef NLP_RECOVERY_BAUD
#define NLP_RECOVERY_BAUD 12000UL
#endif
#ifndef NLP_UART_BAUD
#define NLP_UART_BAUD 250000UL
#endif
#define BIT (F_CPU/NLP_RECOVERY_BAUD)
#define SYNC 0xd5
#define MAX_BODY 158
enum {INFO=1,BEGIN=2,PAGE=3,FINISH=4,RUN=5};
enum {UART=0,BUS=1};
static const uint8_t secret[16] PROGMEM=NLP_KEY_BYTES;
static uint8_t key[16],uid[NLP_UID_LEN],frame[MAX_BODY],tick_count,blink;
static nlp_update upd;


void nlp_boot_tick(void){
 if(TIFR0&_BV(TOV0)){TIFR0=_BV(TOV0);if(++tick_count%16==0){PORTB^=_BV(PB5);blink++;}}
}
static void setup(void){
 cli();DDRB&=~_BV(DDB0);PORTB&=~_BV(PB0);DDRB|=_BV(DDB5);
 TCCR1A=0;TCCR1B=_BV(CS10);TCCR0A=0;TCCR0B=_BV(CS02)|_BV(CS00);
 TIMSK0=0;TIMSK1=0;UCSR0A=_BV(U2X0);UBRR0=(F_CPU+4UL*NLP_UART_BAUD)/(8UL*NLP_UART_BAUD)-1;
 UCSR0B=_BV(RXEN0)|_BV(TXEN0);UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);
 memcpy_P(key,secret,16);
#ifdef __AVR_ATmega328PB__
 uid[0]=1;for(uint8_t i=0;i<10;i++)uid[i+1]=boot_signature_byte_get(0x0e + i);
#else
 uid[0]=2;eeprom_read_block(uid+1,(void*)0,10);
#endif
}
static uint8_t high(void){return PINB&_BV(PB0);}
static inline void drive(uint8_t h){if(h)DDRB&=~_BV(DDB0);else DDRB|=_BV(DDB0);}
static void until(uint16_t t){while((int16_t)(TCNT1-t)<0){}}
static int16_t byte_get(uint8_t port){
 uint16_t end=TCNT1+20000;
 if(port==UART){while(!(UCSR0A&_BV(RXC0))){if((int16_t)(TCNT1-end)>=0)return -1;nlp_boot_tick();}
  uint8_t f=UCSR0A,b=UDR0;return f&(_BV(FE0)|_BV(DOR0))?-1:b;}
 while(high()){if((int16_t)(TCNT1-end)>=0)return -1;nlp_boot_tick();}
 uint16_t t=TCNT1+BIT+BIT/2;uint8_t b=0;
 for(uint8_t i=0;i<8;i++){until(t);b=(b>>1)|(high()?0x80:0);t+=BIT;}
 until(t);return high()?b:-1;
}
static uint8_t byte_put(uint8_t port,uint8_t b){
 if(port==UART){while(!(UCSR0A&_BV(UDRE0))){}UDR0=b;return 1;}
 uint16_t t=TCNT1;uint8_t h=0;
 for(uint8_t i=0;i<10;i++){
  until(t);drive(h);until(t+BIT/2);if(h&&!high()){drive(1);return 0;}
  t+=BIT;h=i<8?(b&1):1;b>>=1;
 }
 until(t);drive(1);return 1;
}
static uint16_t crc(uint16_t c,uint8_t b){c^=(uint16_t)b<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(c<<1)^0x1021:c<<1;return c;}
static uint8_t recv(uint8_t p){
 int16_t v=byte_get(p);if(v!=SYNC)return 0;v=byte_get(p);
 if(v<12||v>MAX_BODY)return 0;
 uint8_t n=v;
 for(uint8_t i=0;i<n;i++){v=byte_get(p);if(v<0)return 0;frame[i]=v;}
 int16_t lo=byte_get(p),hi=byte_get(p);if(lo<0||hi<0)return 0;
 uint16_t c=crc(0xffff,n);for(uint8_t i=0;i<n;i++)c=crc(c,frame[i]);
 if(c!=((uint16_t)lo|((uint16_t)hi<<8)))return 0;
 return n;
}
static uint8_t send(uint8_t p,uint8_t n){
 if(p==UART)UCSR0A=_BV(U2X0)|_BV(TXC0);
 if(p==BUS){uint16_t t=TCNT1+BIT*2;while((int16_t)(TCNT1-t)<0){if(!high())return 0;}}
 uint16_t c=crc(0xffff,n);for(uint8_t i=0;i<n;i++)c=crc(c,frame[i]);
 if(!byte_put(p,SYNC)||!byte_put(p,n))return 0;
 for(uint8_t i=0;i<n;i++)if(!byte_put(p,frame[i]))return 0;
 return byte_put(p,(uint8_t)c)&&byte_put(p,c>>8);
}
static uint8_t blank_uid(void){uint8_t v=0xff;for(uint8_t i=1;i<NLP_UID_LEN;i++)v&=uid[i];return v==0xff;}
static void reply(uint8_t p,uint8_t op,uint8_t status,uint16_t index){
 frame[0]=op|0x80;memcpy(frame+1,uid,NLP_UID_LEN);frame[12]=status;frame[13]=(uint8_t)index;frame[14]=index>>8;send(p,15);
}
static void go_app(void){
 UCSR0B=0;TCCR0B=0;TCCR1B=0;PORTB&=~_BV(PB5);DDRB&=~_BV(DDB5);
 /* The next stage initializes itself at its reset entry. */
 asm volatile("jmp 0x6800");
}
int main(void){
 setup();
 uint8_t can_run=!blank_uid()&&nlp_boot_valid(NLP_STAGE1,uid,key)&&nlp_boot_valid(NLP_APP,uid,key);
 uint8_t start=blink;
 for(;;){
  nlp_boot_tick();
  if(can_run==1&&(uint8_t)(blink-start)>=4)go_app();
  uint8_t p;
  if(UCSR0A&_BV(RXC0))p=UART;else if(!high())p=BUS;else continue;
  uint8_t n=recv(p);if(!n)continue;uint8_t op=frame[0];
  if(memcmp(frame+1,uid,NLP_UID_LEN) && !(op==INFO && (p==UART||!can_run)))continue;
  if(op&0x80)continue;
  uint8_t result=NLP_BAD;uint16_t index=0xffff;
  if(op==INFO&&n==12)result=NLP_OK;
  else if(op==BEGIN&&n==12+sizeof(nlp_manifest)&&!blank_uid()){
   result=nlp_begin(&upd,(const nlp_manifest*)(frame+12),uid,key);
   if(result==NLP_OK||result==NLP_FLASH)can_run=0;
  }else if(op==PAGE&&n==158){index=nlp_u16(frame+12);result=nlp_page(&upd,index,frame+14,frame+142,key);}
  else if(op==FINISH&&n==12){result=nlp_finish(&upd,key);if(result==NLP_OK)can_run=nlp_boot_valid(upd.m.region==NLP_APP?NLP_STAGE1:NLP_APP,uid,key)?2:0;}
  else if(op==RUN&&n==12&&can_run){reply(p,op,NLP_OK,index);if(p==UART)while(!(UCSR0A&_BV(TXC0))){}go_app();}
  reply(p,op,result,index);
 }
}
