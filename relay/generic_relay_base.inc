/* OFFLINE emergency gateway prototype. No embedded key or production signature.
 * Fixed verified node ID from EEPROM. Stable v0.6 8k PHY functions reused.
 * No pipeline queue; host uses window=0 and waits for each TX/response.
 */
#include <avr/io.h>
#include <avr/eeprom.h>
#include <avr/interrupt.h>
#include <avr/wdt.h>
#include <stdint.h>
#include <string.h>
#include "nlp_mac.h"
#define FS 17
#define T(x) ((x)/8)
#define UID_ADDR 68
#define PRESENT_ADDR 96
#define REQUEST_ADDR 97
#define VALID_ADDR 98
#define COUNTER_ADDR 100
#define CHALLENGE_ADDR 104
#define KEY_ADDR 112
#define ENTER 30
#define ENTER_LO 42
#define ENTER_HI 43
#define FINISH 37
#define ACK 38
#define ERROR 39
#define QUERY 45
#define BURST 44
#ifndef PEER_NODE
#error PEER_NODE required
#endif
static uint8_t frame[FS],uid[8],challengeTag[8],challengeFlags,challengeSeq;
static uint16_t node,challengeSource,lastTick;
static uint32_t elapsed,challengeStart,challengeNonce,peer_last;
static char line[48];static uint8_t lineLen,overflow;
static uint16_t rd16(const uint8_t *p){return ((uint16_t)p[0]<<8)|p[1];}
static uint32_t rd32(const uint8_t *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static void wr16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void wr32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static uint16_t crc16(const uint8_t*p,uint8_t n){
  uint16_t c=0xFFFF;while(n--){c^=(uint16_t)*p++<<8;for(uint8_t i=0;i<8;i++)c=(c&0x8000)?(c<<1)^0x1021:c<<1;}return c;
}
static inline uint8_t high(void){return !!(PINB&_BV(PB0));}
static inline void low(void){DDRB|=_BV(PB0);}
static inline void release(void){DDRB&=~_BV(PB0);}
static void waitTicks(uint16_t start,uint16_t us){while((uint16_t)(TCNT1-start)<(uint16_t)(us*2)){}}
static void delayUs(uint16_t us){waitTicks(TCNT1,us);}
static uint8_t waitLevel(uint8_t level,uint16_t timeout){
  uint16_t t=TCNT1;while(high()!=level)if((uint16_t)(TCNT1-t)>=timeout*2U)return 0;return 1;
}
static uint8_t readFrame(void){
  uint16_t t=TCNT1;if(!waitLevel(1,T(4500)))return 0;
  uint16_t w=(uint16_t)(TCNT1-t)/2;if(w<T(1600)||w>T(4200))return 0;
  for(uint8_t i=0;i<FS;i++){
    uint8_t b=0;
    for(uint8_t k=0;k<8;k++){
      if(!waitLevel(0,T(2200)))return 0;
      t=TCNT1;if(!waitLevel(1,T(1100)))return 0;w=(uint16_t)(TCNT1-t)/2;
      if(w>=T(100)&&w<=T(430))b=(b<<1)|1;
      else if(w>=T(530)&&w<=T(1000))b<<=1;
      else return 0;
    } frame[i]=b;
  }
  return frame[2]==2 && rd16(frame)>0 && rd16(frame)!=0xFFFF && rd16(frame+15)==crc16(frame,15);
}
static uint8_t sendFrame(const uint8_t *f){
  // Δεν οδηγούμε ποτέ HIGH. Αποσύρουμε το ACK αν υπάρξει διεκδίκηση.
  uint16_t start=TCNT1;while((uint16_t)(TCNT1-start)<16000U){if(!high())return 0;}
  low();delayUs(T(3000));release();if(!waitLevel(1,T(1200)))return 0;delayUs(T(1000));
  uint16_t slot=TCNT1;
  for(uint8_t i=0;i<FS;i++)for(int8_t j=7;j>=0;j--){
    low();
    if(f[i]&(1<<j)){waitTicks(slot,T(250));release();waitTicks(slot,T(500));if(!high())return 0;}
    else {waitTicks(slot,T(750));release();if(!waitLevel(1,T(180)))return 0;}
    waitTicks(slot,T(1000));slot+=T(2000);
  }return 1;
}

static void updateTime(void){uint16_t now=TCNT1;elapsed+=(uint16_t)(now-lastTick);lastTick=now;}
static void uartByte(uint8_t b){while(!(UCSR0A&_BV(UDRE0))){}UDR0=b;}
static void say(const char*s){while(*s)uartByte(*s++);}
static void hexByte(uint8_t v){const char h[]="0123456789ABCDEF";uartByte(h[v>>4]);uartByte(h[v&15]);}
static void dec(uint16_t v){char b[5];uint8_t n=0;do{b[n++]=(char)('0'+v%10);v/=10;}while(v);while(n)uartByte(b[--n]);}
static void printFrame(void){say("FW RX ");for(uint8_t i=0;i<FS;i++)hexByte(frame[i]);uartByte('\n');}
static void status(void){say("EMERGENCY GATEWAY NODE ");dec(node);say(" UID ");for(uint8_t i=0;i<8;i++)hexByte(uid[i]);say("\nBOOTLOADER PRESENT\n");}
static uint8_t ack(uint8_t err,uint8_t status,uint32_t value){uint8_t out[FS]={0};wr16(out,node);out[2]=2;out[3]=err?ERROR:ACK;wr16(out+4,rd16(frame));out[6]=frame[6];out[7]=frame[3];out[8]=status;wr32(out+11,value);wr16(out+15,crc16(out,15));updateTime();uint8_t ok=sendFrame(out);updateTime();return ok;}
static uint8_t freshChallenge(void){return challengeSource&&(uint32_t)(elapsed-challengeStart)<40000000UL;}
static void enter(void){uint16_t from=rd16(frame);uint8_t kind=frame[3],seq=frame[6];updateTime();
  if(eeprom_read_byte((const uint8_t*)PRESENT_ADDR)!=0xB2){ack(1,11,0);return;}
  if(kind==ENTER){
    if(freshChallenge()&&(challengeSource!=from||challengeSeq!=seq)){ack(1,10,0);return;}
    if(!freshChallenge()){challengeNonce=eeprom_read_dword((const uint32_t*)CHALLENGE_ADDR);if(challengeNonce==0xffffffffUL)challengeNonce=0;++challengeNonce;eeprom_update_dword((uint32_t*)CHALLENGE_ADDR,challengeNonce);challengeSource=from;challengeSeq=seq;challengeFlags=0;challengeStart=elapsed;}
    ack(0,1,challengeNonce);return;
  }
  if(!freshChallenge()||challengeSource!=from||(kind==ENTER_HI&&!(challengeFlags&1))){ack(1,10,0);return;}
  uint8_t half=(kind==ENTER_HI);memcpy(challengeTag+4*half,frame+11,4);challengeFlags|=1<<half;
  if(challengeFlags!=3){ack(0,0,0);return;}
  uint8_t key[16],msg[18],tag[8],diff=0;eeprom_read_block(key,(const void*)KEY_ADDR,16);memcpy(msg,uid,8);wr32(msg+8,challengeNonce);wr16(msg+12,from);memcpy(msg+14,"ENTR",4);nlp_mac(key,msg,18,tag);
  for(uint8_t i=0;i<8;i++)diff|=tag[i]^challengeTag[i];
  if(diff){challengeSource=0;ack(1,3,0);return;}
  if(ack(0,0,0)){challengeSource=0;eeprom_update_byte((uint8_t*)REQUEST_ADDR,0xA7);wdt_enable(WDTO_15MS);for(;;){}}
}
static void peer_dispatch(void);
static void resume_stage(void);
static void dispatch(void){uint8_t k=frame[3];uint16_t dst=rd16(frame+4);
  if(k==1||k==67||k==72||k==71||k==74||k==80||k==82){peer_dispatch();return;}
  if(dst!=node)return;
  if(k==ENTER||k==ENTER_LO||k==ENTER_HI){enter();return;}
  if(k==FINISH&&eeprom_read_byte((const uint8_t*)VALID_ADDR)==0xA5&&eeprom_read_word((const uint16_t*)COUNTER_ADDR)==rd16(frame+7)){ack(0,0,0);return;}
  if(k==ACK||k==ERROR)printFrame();
}
static int8_t nibble(char c){if(c>='0'&&c<='9')return c-'0';if(c>='A'&&c<='F')return c-'A'+10;return -1;}
static void command(void){line[lineLen]=0;if(!strcmp(line,"STATUS")){status();return;}
  if(1){say("FW INVALID\n");return;}
  uint8_t out[FS];for(uint8_t i=0;i<FS;i++){int8_t a=nibble(line[7+2*i]),b=nibble(line[8+2*i]);if(a<0||b<0){say("FW INVALID\n");return;}out[i]=(uint8_t)(a<<4)|b;}
  uint8_t k=out[3];uint16_t dst=rd16(out+4);
  if(out[2]!=2||rd16(out)!=node||!dst||dst>=65534||dst==node||rd16(out+15)!=crc16(out,15)||!((k>=30&&k<=37)||k==ENTER_LO||k==ENTER_HI||k==BURST||k==QUERY)){say("FW INVALID\n");return;}
  updateTime();uint8_t ok=sendFrame(out);updateTime();if(ok){say("FW TX OK ");dec(out[6]);uartByte('\n');}
}
int main(void){MCUSR=0;wdt_disable();cli();release();PORTB&=~_BV(PB0);TCCR1A=0;TCCR1B=_BV(CS11);TCNT1=0;
  UCSR0A=_BV(U2X0);UBRR0=16;UCSR0B=_BV(RXEN0)|_BV(TXEN0);UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);
  node=eeprom_read_word((const uint16_t*)2);eeprom_read_block(uid,(const void*)UID_ADDR,8);
  if(node!=PEER_NODE){eeprom_update_byte((uint8_t*)REQUEST_ADDR,0xA7);wdt_enable(WDTO_15MS);for(;;){}}
  /* Arm normal signed bootloader recovery before any peer activity.
   * If fixture stops responding, watchdog/idle expiry returns to the
   * original authenticated bus bootloader; no fuse/lock/key changes. */
  eeprom_update_byte((uint8_t*)REQUEST_ADDR,0xA7);wdt_enable(WDTO_8S);
  status();resume_stage();peer_last=elapsed;for(;;){wdt_reset();updateTime();
    if((uint32_t)(elapsed-peer_last)>=1200000000UL){wdt_enable(WDTO_15MS);for(;;){}}
    if(!high()){if(readFrame())dispatch();updateTime();}
    if(UCSR0A&_BV(RXC0)){uint8_t flags=UCSR0A;char ch=UDR0;if(flags&(_BV(FE0)|_BV(DOR0)|_BV(UPE0)))overflow=1;
      if(ch=='\n'||ch=='\r'){if(overflow)say("FW INVALID\n");else if(lineLen)command();lineLen=overflow=0;}
      else if(lineLen<sizeof(line)-1&&!overflow){if(ch>='a'&&ch<='z')ch-=32;line[lineLen++]=ch;}else overflow=1;
    }
  }
}
static uint8_t send_retry(const uint8_t*f){
 for(uint8_t i=0;i<5;i++){wdt_reset();if(sendFrame(f)){updateTime();return 1;}release();delayUs((uint16_t)(3500U+node*1500U+i*700U));updateTime();}
 return 0;
}
static void reply_diag(const uint8_t*request,uint8_t status,uint8_t index,uint16_t value){
 uint8_t out[17]={0};wr16(out,node);out[2]=2;out[3]=73;wr16(out+4,rd16(request));out[6]=request[6];memcpy(out+7,request+7,4);out[11]=status;out[12]=index;wr16(out+13,value);wr16(out+15,crc16(out,15));send_retry(out);
}
static void reply_identity(uint8_t kind,uint8_t seq,uint16_t target){
 uint8_t out[17]={0};wr16(out,node);out[2]=2;out[3]=kind;wr16(out+4,target);out[6]=seq;
 if(kind==21){memcpy(out+7,uid,8);}
 else {out[11]=0;out[12]=0;
#ifdef __AVR_ATmega328PB__
 out[13]=2;
#else
 out[13]=1;
#endif
 out[14]=8;}
 wr16(out+15,crc16(out,15));send_retry(out);
}
