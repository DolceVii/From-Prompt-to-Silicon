/* NLP-BUS v0.2 experimental ATmega328P recovery bootloader.
 * Build for BOOTSZ=2048 words, BOOTRST=0, .text=0x7000.
 * A per-installation key.h MUST be generated; no default key.
 * Normal application is at 0x0000..0x6FFF; do not program the boot region.
 */
#include <avr/io.h>
#include <avr/boot.h>
#include <avr/eeprom.h>
#include <avr/interrupt.h>
#include <avr/wdt.h>
#include <avr/pgmspace.h>
#include <stdint.h>
#include <string.h>
#include "nlp_mac_halfloop.h"
#include "key.h"
#ifndef NLP_PHY_DIV
#define NLP_PHY_DIV 1
#endif
#ifndef UART_UBRR
#define UART_UBRR 34
#endif
#define T(x) ((x)/12)
#define FS 17
#define LIMIT 0x7000U
#define UID_ADDR 68
#define BOOT_PRESENT_ADDR 96
#define BOOT_REQUEST_ADDR 97
#define APP_VALID_ADDR 98
#define COUNTER_ADDR 100
#define BOOT_PRESENT 0xB2
#define BOOT_REQUEST 0xA7
#define APP_VALID 0xA5
#define ENTER 30
#define BEGIN 31
#define AUTH_LO 32
#define AUTH_HI 33
#define DATA 34
#define PAGE_LO 35
#define PAGE_HI 36
#define FINISH 37
#define ACK 38
#define ERROR 39
#define ENTER_HI 43
#define BURST 44
#define QUERY 45
#define BURST_MASK 0x003FFFFFUL
#define KEY_ADDR 112
static const uint8_t key[16]=NLP_KEY_BYTES;
static uint8_t rxTransport, ownerTransport, uartPos, busArmed;
static uint8_t frame[FS], macbuf[140], sessionTag[8], uid[8];
#define page (macbuf+12)
static uint16_t node, owner, total, counter, committedCounter;
static uint8_t expectedPage,packMode;
static uint32_t imageCRC, bitmap;
static uint8_t manifestFlags, pageFlags, authorized, validApp, exitAfterAck, totalPages;
static __attribute__((noinline)) uint16_t rd16(const uint8_t *p){return ((uint16_t)p[0]<<8)|p[1];}
static uint32_t rd32(const uint8_t *p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static void wr16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void wr32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static uint16_t crc16(const uint8_t*p,uint8_t n){
  uint16_t c=0xFFFF;while(n--){c^=(uint16_t)*p++<<8;for(uint8_t i=0;i<8;i++)c=(c&0x8000)?(c<<1)^0x1021:c<<1;}return c;
}
static uint32_t flashCRC(uint16_t size){
  uint32_t c=0xFFFFFFFFUL;for(uint16_t a=0;a<size;a++){c^=pgm_read_byte_near(a);for(uint8_t i=0;i<8;i++)c=(c&1)?(c>>1)^0xEDB88320UL:c>>1;}return ~c;
}
static inline uint8_t high(void){return !!(PINB&_BV(PB0));}
static inline void low(void){DDRB|=_BV(PB0);}
static inline void release(void){DDRB&=~_BV(PB0);}
static void waitTicks(uint16_t start,uint16_t us){while((uint16_t)(TCNT1-start)<(uint16_t)(us*2)){}}
static void delayUs(uint16_t us){waitTicks(TCNT1,us);}
static uint8_t waitLevel(uint8_t level,uint16_t timeout){
  uint16_t t=TCNT1;while(high()!=level)if((uint16_t)(TCNT1-t)>=timeout*2U)return 0;return 1;
}
static uint8_t waitRxLevel(uint8_t level,uint16_t timeout){
  uint16_t t=TCNT1;
  for(;;){
    if(UCSR0A&_BV(RXC0))return 0;
    if(high()==level)return 1;
    if((uint16_t)(TCNT1-t)>=timeout*2U)return 0;
  }
}
static __attribute__((noinline)) uint8_t validFrame(void){uint16_t src=rd16(frame);return frame[2]==2 && src && src!=0xffff && rd16(frame+15)==crc16(frame,15);}
static uint8_t readFrame(void){
  uint16_t t=TCNT1;if(!waitRxLevel(1,T(4500)))return 0;
  uint16_t w=(uint16_t)(TCNT1-t)/2;if(w<T(1600)||w>T(4200))return 0;
  for(uint8_t i=0;i<FS;i++){
    uint8_t b=0;
    for(uint8_t k=0;k<8;k++){
      if(!waitRxLevel(0,T(2200)))return 0;
      t=TCNT1;if(!waitRxLevel(1,T(1100)))return 0;w=(uint16_t)(TCNT1-t)/2;
      if(w>=T(100)&&w<=T(430))b=(b<<1)|1;
      else if(w>=T(530)&&w<=T(1000))b<<=1;
      else return 0;
    } frame[i]=b;
  }
  return validFrame();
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
/* Direct USB serial, same authenticated protocol. 57600 8N1 U2X,
 * one complete 0x7e+17B frame, CRC checked by common parser.
 * Stop-and-wait on UART including BURST. No new flash command. */
static void uartByte(uint8_t b){while(!(UCSR0A&_BV(UDRE0))){} UDR0=b;}
static void uartFrame(const uint8_t *f){uartByte(0x7e);for(uint8_t i=0;i<FS;i++)uartByte(f[i]);}

// 0=no traffic; 1=partial/invalid traffic; 2=complete valid frame.
static uint8_t receive(void){
  uint16_t now=TCNT1;
  while(!(UCSR0A&_BV(RXC0))){
    if(high())busArmed=1;
    else if(busArmed&&!uartPos){busArmed=0;rxTransport=0;return readFrame()?2:1;}
    if((uint16_t)(TCNT1-now)>=20000U){uartPos=0;return 0;}
  }
  uint8_t flags=UCSR0A,b=UDR0;
  if(flags&(_BV(FE0)|_BV(DOR0)|_BV(UPE0))){uartPos=0;return 1;}
  if(!uartPos){if(b==0x7e)uartPos=1;return 1;}
  frame[uartPos-1]=b;if(++uartPos<=FS)return 1;
  uartPos=0;rxTransport=1;return validFrame()?2:1;
}
static uint8_t tagOK(const uint8_t *tag,uint8_t len){
  uint8_t t[8];nlp_mac(key,macbuf,len,t);
  uint8_t diff=0;for(uint8_t i=0;i<8;i++)diff|=tag[i]^t[i];return diff==0;
}
static __attribute__((noinline)) void answer(uint8_t status){
  uint8_t f[FS];wr16(f,node);f[2]=2;f[3]=status?ERROR:ACK;
  wr16(f+4,rd16(frame));f[6]=frame[6];f[7]=frame[3];f[8]=status;
  wr16(f+9,expectedPage);wr32(f+11,(frame[3]==QUERY&&!status)?(packMode?(bitmap&0xFFFFUL):bitmap):0);wr16(f+15,crc16(f,15));if(rxTransport)uartFrame(f);else sendFrame(f);
}
static __attribute__((noinline)) uint8_t pageEqual(uint16_t addr){ for(uint8_t i=0;i<128;i++){ if(pgm_read_byte_near(addr+i)!=page[i])return 0; } return 1; }
static uint8_t pageWrite(void){
  uint16_t addr=expectedPage*128U;
  if(addr>=LIMIT)return 0;
  if(pageEqual(addr))return 1;
  boot_page_erase(addr);boot_spm_busy_wait();
  for(uint8_t i=0;i<128;i+=2)boot_page_fill(addr+i,(uint16_t)page[i]|((uint16_t)page[i+1]<<8));
  boot_page_write(addr);boot_spm_busy_wait();boot_rww_enable();
  return pageEqual(addr);
}
static void clearPage(void){bitmap=packMode?0x003F0000UL:0;pageFlags=0;/* No stale bytes can be committed: bitmap must contain all 22 chunks (128 bytes), or QUERY reads the entire flash page and page MAC must match. */}
/* Counter mirror at legacy address100, one write-ahead shadow at 960. When
 * shadow marker is valid, it is authoritative (mirror may have torn). On load
 * repair mirror before any future commit invalidates the shadow. ISP must
 * provision the existing authenticated counter and explicitly verified marker. */
#define SHADOW_ADDR 960
#define SHADOW_MARK 964
static uint8_t floorLoad(void){
  committedCounter=eeprom_read_word((const uint16_t*)COUNTER_ADDR);
  if(eeprom_read_byte((const uint8_t*)SHADOW_MARK)==0xa5){
    committedCounter=eeprom_read_word((const uint16_t*)SHADOW_ADDR);
    if(eeprom_read_word((const uint16_t*)(SHADOW_ADDR+2))!=(uint16_t)~committedCounter)committedCounter=0xffff;
    if(committedCounter!=0xffff)eeprom_update_word((uint16_t*)COUNTER_ADDR,committedCounter);
  }
  return committedCounter!=0xffff;
}
static void floorCommit(void){
  eeprom_update_byte((uint8_t*)SHADOW_MARK,0);
  eeprom_update_word((uint16_t*)SHADOW_ADDR,counter);
  eeprom_update_word((uint16_t*)(SHADOW_ADDR+2),(uint16_t)~counter);
  eeprom_update_byte((uint8_t*)SHADOW_MARK,0xa5);
  eeprom_update_word((uint16_t*)COUNTER_ADDR,counter);
  committedCounter=counter;
}
static __attribute__((noinline)) void putHalf(uint8_t *tag,uint8_t *flags,uint8_t half){memcpy(tag+4*half,frame+11,4);*flags|=half?2:1;}
static __attribute__((noinline)) void macHeader(void){memcpy(macbuf,uid,8);wr16(macbuf+8,counter);}
static __attribute__((noinline)) uint8_t process(void){
  uint8_t k=frame[3];uint16_t source=rd16(frame),arg=rd16(frame+7);
  if(k==QUERY&&arg==0xFFFC)return 14;
  if(k==ENTER||k==ENTER_HI||(k==QUERY&&arg>=0xFFFE))return 0;
  if(k==BEGIN){
    uint16_t length=arg&0x7fff,newCounter=rd16(frame+9);
    if(committedCounter==0xffff||!length||length>LIMIT||!newCounter||newCounter==0xFFFF||
       newCounter<committedCounter||(validApp&&newCounter==committedCounter))return 1;
    packMode=!!(arg&0x8000);owner=source;ownerTransport=rxTransport;total=length;totalPages=(length+127U)/128U;counter=newCounter;imageCRC=rd32(frame+11);
    authorized=0;manifestFlags=0;expectedPage=0;clearPage();return 0;
  }
  if(!owner||source!=owner||ownerTransport!=rxTransport)return 2;
  if(k==AUTH_LO||k==AUTH_HI){
    if(authorized)return 0;
    putHalf(sessionTag,&manifestFlags,k==AUTH_HI);
    if(manifestFlags==3){
      macHeader();wr16(macbuf+10,total);wr32(macbuf+12,imageCRC);
      macbuf[16]=0xa8;
      if(!tagOK(sessionTag,packMode?17:16)){manifestFlags=0;return 3;}
      // Πρώτα ακυρώνεται η εφαρμογή. Μόνο ο bootloader εκτελείται μετά από διακοπή.
      eeprom_update_byte((uint8_t*)APP_VALID_ADDR,0);validApp=0;authorized=1;clearPage();
    }return 0;
  }
  if(!authorized)return 4;
  if(k==QUERY){
    if((arg&0x7FFF)!=expectedPage||expectedPage>=totalPages)return 5;
    if(arg&0x8000){
      clearPage();
      uint16_t addr=expectedPage*128U;
      for(uint8_t i=0;i<128;i++)page[i]=pgm_read_byte_near(addr+i);
      if(crc16(page,128)==rd16(frame+9))bitmap=BURST_MASK;
    }
    return 0;
  }
  if(k==BURST){
    uint8_t offset,count;const uint8_t *src;uint32_t mask=1;
    if(expectedPage>=totalPages)return 5;
    if(packMode){uint8_t seq=frame[6],chunk=seq&15;if((seq>>4)!=(expectedPage&15))return 5;offset=8*chunk;count=8;src=frame+7;mask=(uint32_t)(1U<<chunk);}
    else{uint16_t p=arg/128U;offset=arg%128U;uint8_t rem=offset;while(rem>=6){rem-=6;mask<<=1;}if(rem||p!=expectedPage)return 5;count=128-offset;if(count>6)count=6;src=frame+9;}
    memcpy(page+offset,src,count);bitmap|=mask;return 0;
  }
  if(k==PAGE_LO||k==PAGE_HI){
    if(arg<expectedPage)return 0;
    if(arg!=expectedPage||arg>=totalPages||bitmap!=BURST_MASK)return 5;
    putHalf(sessionTag,&pageFlags,k==PAGE_HI);
    if(pageFlags==3){
      macHeader();wr16(macbuf+10,expectedPage);
      if(!tagOK(sessionTag,140)){clearPage();return 3;}
      if(!pageWrite())return 6;
      ++expectedPage;clearPage();
    }return 0;
  }
  if(k==FINISH){
    if(arg!=counter||expectedPage!=totalPages||flashCRC(total)!=imageCRC||pgm_read_word_near(0)==0xFFFF)return 7;
    floorCommit();
    eeprom_update_byte((uint8_t*)APP_VALID_ADDR,APP_VALID);
    eeprom_update_byte((uint8_t*)BOOT_REQUEST_ADDR,0);validApp=1;exitAfterAck=1;return 0;
  }
  return 8;
}
static void jumpApplication(void){
  UCSR0B=0;release();PORTB&=~_BV(PB5);DDRB&=~_BV(PB5);TCCR1B=0;TCCR1A=0;TCNT1=0;wdt_disable();cli();
#ifdef __AVR__
  asm volatile("jmp 0");
  __builtin_unreachable();
#else
  // Host-test only: never called by the state-machine harness.
  for(;;){}
#endif
}
int main(void){
  uint8_t reset=MCUSR;MCUSR=0;wdt_disable();cli();
  release();PORTB&=~_BV(PB0);
  TCCR1A=0;TCCR1B=_BV(CS11);TCNT1=0;
  eeprom_update_block(key,(void*)KEY_ADDR,16);
  eeprom_update_byte((uint8_t*)BOOT_PRESENT_ADDR,BOOT_PRESENT);
  uint8_t marker=eeprom_read_byte((const uint8_t*)APP_VALID_ADDR);
  // Αρχικό ενιαίο ISP upload bootloader+application.
  validApp=floorLoad()&&marker==APP_VALID;
  uint8_t requested=eeprom_read_byte((const uint8_t*)BOOT_REQUEST_ADDR)==BOOT_REQUEST;
  if(validApp&&!requested&&!(reset&_BV(EXTRF)))jumpApplication();
  UCSR0A=_BV(U2X0);UBRR0H=0;UBRR0L=34;UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);UCSR0B=_BV(RXEN0)|_BV(TXEN0);
  node=eeprom_read_word((const uint16_t*)2);
  eeprom_read_block(uid,(const void*)UID_ADDR,8);
  // Σε αποτυχημένη μεταφορά δεν εκτελείται η μερικώς γραμμένη εφαρμογή.
  
  DDRB|=_BV(PB5);PORTB&=~_BV(PB5);
  uint16_t idle=0;
  for(;;){
    uint8_t got=receive();
    if(got==0){
      ++idle;if(!(idle&31))PINB=_BV(PB5);
      if(validApp&&idle>=(exitAfterAck?300:requested?1000:100)){eeprom_update_byte((uint8_t*)BOOT_REQUEST_ADDR,0);jumpApplication();}
      continue;
    }
    if(got!=2||rd16(frame+4)!=node||!((frame[3]>=ENTER&&frame[3]<=FINISH)||frame[3]==ENTER_HI||frame[3]==BURST||frame[3]==QUERY))continue;
    idle=0;PINB=_BV(PB5);uint8_t status=process();if(rxTransport||frame[3]!=BURST)answer(status);
    // Παραμένουμε διαθέσιμοι για επανάληψη του FINISH αν χαθεί το τελευταίο ACK.
    // Μετά από 3 s αδράνειας εκτελείται η επαληθευμένη εφαρμογή.
  }
}

