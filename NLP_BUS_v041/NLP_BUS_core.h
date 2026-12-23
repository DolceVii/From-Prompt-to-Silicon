#pragma once
/*
 * NLP-BUS v0.4.1 — πειραματικός κόμβος για ATmega328P / 16 MHz
 * Ίδιο firmware σε όλους τους κόμβους. Ρυθμίσεις μέσω Serial και EEPROM.
 * D8 = PB0, κοινός δίαυλος 3,3 V, εξωτερικό pull-up, open-drain.
 * Δυναμικές δυνατότητες, ανεξάρτητοι drivers.
 */
#include <Arduino.h>
#include <EEPROM.h>
#include <ctype.h>
#include <stdlib.h>
#include <string.h>
#ifndef NLP_SIZE_OPT
#define NLP_SIZE_OPT 0
#endif
#include "NLP_MAC.h"
#if defined(__AVR__)
#define NLP_STREQ(s, lit) (!strcmp_P((s), PSTR(lit)))
#else
#define NLP_STREQ(s, lit) (!strcmp((s), (lit)))
#endif
#if (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
#include <avr/interrupt.h>
#include <avr/wdt.h>
#endif

#ifndef NLP_AGENT
#define NLP_AGENT 0
#endif
#ifndef NLP_RAW
#define NLP_RAW 0
#endif
#ifndef NLP_PHY_DIV
#define NLP_PHY_DIV 1
#endif
#define NLP_T(x) ((x)/NLP_PHY_DIV)
#if defined(__AVR_ATmega328PB__)
#define NLP_MCU 2
#else
#define NLP_MCU 1
#endif
#ifdef NLP_USER_SKETCH
extern void nlp_user_setup();
extern void nlp_user_loop();
#endif
// Optional remote-only endpoint: omit USB parser and gateway logging entirely.
#if NLP_EDGE
struct NLPNullSerial {
  void begin(unsigned long) {}
  int available(){return 0;}
  int read(){return -1;}
  template<class... A> void print(A...) {}
  template<class... A> void println(A...) {}
  void flush(){}
};
static NLPNullSerial nlpSilent;
#define Serial nlpSilent
#endif
const uint8_t VERSION = 2, BUS_BIT = PB0, MAX_CAP = 4;
const uint16_t BIT_US = NLP_T(1000), SHORT_US = NLP_T(250), LONG_US = NLP_T(750);
const uint16_t SOF_US = NLP_T(3000), GAP_US = NLP_T(1000);
const uint8_t FRAME_SIZE = 17, QUEUE_SIZE = 8;
const uint16_t CONFIG_MAGIC = 0x4E31;
const uint16_t TEMP_CONSOLE_ID = 65534;
const uint8_t IDENTIFY_PIN = 13;
const uint16_t UID_ADDRESS=64;
const uint16_t BOOT_PRESENT_ADDR=96, BOOT_REQUEST_ADDR=97, APP_VALID_ADDR=98, FW_COUNTER_ADDR=100;
const uint8_t BOOT_PRESENT=0xB2, BOOT_REQUEST=0xA7;
const uint16_t CHALLENGE_ADDR=104, KEY_ADDR=112;
enum Kind : uint8_t { DISCOVER=1, CAPABILITY=2, SET=3, GET=4, ANSWER=5, CONFIRM=6, CONFIGURE=7, CONFIG_ACK=9, JOIN_PROBE=20, JOIN_CLAIM=21,
  IDENTIFY=22, IDENTIFY_ACK=23, FW_ENTER=30, FW_BEGIN=31, FW_AUTH_LO=32, FW_AUTH_HI=33,
  FW_DATA=34, FW_PAGE_LO=35, FW_PAGE_HI=36, FW_FINISH=37, FW_ACK=38, FW_ERROR=39, FW_ENTER_LO=42, FW_ENTER_HI=43, FW_BURST=44, FW_QUERY=45 };
#include "NLP_Drivers.h"
// Τα είδη 50+ μεταφέρουν γενικές δυνατότητες. Τα FW frames παραμένουν συμβατά.
enum SemanticKind : uint8_t { S_GET=50,S_SET=51,S_BOOL=52,S_INT=53,S_MILLI=54,S_ERROR=55,
  DESC0=56,DESC1=57,DESC2=58,DESC3=59,DESC_UNIT=60,DESC_META=61,
  CFG0=62,CFG1=63,CFG_COMMIT=64,CFG_DEL=65,CFG_ACK=66,DESCRIBE=67, DESC_END=68 };
const uint8_t ANY=0, NO_UNIT=0;
struct Frame { uint8_t b[FRAME_SIZE]; };
struct Configuration { uint16_t magic,id;
#if !NLP_SIZE_OPT
 uint8_t count; Capability cap[MAX_CAP];
#endif
};
Configuration config={};
#if !NLP_SIZE_OPT
Runtime runtime[MAX_CAP]={};
#endif
const uint16_t CAP_ADDR=128, CAP_MAGIC=0x3301;
struct StoredCaps { uint16_t magic; uint8_t count; Capability cap[MAX_CAP]; };
#if NLP_COMPACT_USB
static bool usbSession=false;
static void usbWrite(const Frame&f);
static void usbAck(const Frame&f,uint8_t result);
static bool usbFW(uint8_t k);
#endif
Frame queue[QUEUE_SIZE], pendingFrame;
uint8_t queueCount=0, nextSeq=0, attempts=0;
bool pending=false, ownMatched=false;
uint32_t dueAt=0, queueAt=0, lastActivity=0;
char commandLine[80];
uint8_t commandLen=0;
bool commandOverflow=false;
uint64_t nodeUid=0;
uint16_t candidateId=1;
bool joined=false, claimReply=false;
uint8_t joinPhase=0;
uint32_t joinDue=0, nextClaim=0;
uint32_t identifyUntil=0, identifyNext=0;
bool identifying=false, identifyState=false;
bool rebootAfterAck=false;
uint8_t rebootSeq=0;
uint16_t rebootOrigin=0;
uint16_t challengeSource=0;
uint8_t challengeSeq=0, challengeFlags=0, challengeTag[8];
uint32_t challengeNonce=0, challengeDeadline=0;
static uint16_t wireId() { return joined ? config.id : candidateId; }
static __attribute__((noinline)) bool permanentId(uint32_t id) { return id>0 && id<TEMP_CONSOLE_ID; }
static __attribute__((noinline)) uint64_t read64(const uint8_t *p) {
  uint64_t v=0; for(uint8_t i=0;i<8;i++) v=(v<<8)|p[i]; return v;
}
static __attribute__((noinline)) void write64(uint8_t *p,uint64_t v) {
  for(int8_t i=7;i>=0;i--) { p[i]=(uint8_t)v; v>>=8; }
}
struct Identity { uint32_t magic; uint8_t uid[8]; };
const uint32_t UID_MAGIC=0x4E4C5032UL;
#if (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
volatile uint16_t entropySample;
volatile uint8_t entropyReady;
ISR(WDT_vect) { entropySample=TCNT1; entropyReady=1; }
#endif
static uint64_t generateUID() {
  // Δείγματα ασύγχρονου watchdog / Timer1. Όχι κρυπτογραφική πηγή τυχαιότητας.
  uint64_t x=0x9E3779B97F4A7C15ULL;
#if (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
  uint8_t a=TCCR1A,b=TCCR1B,mask=TIMSK1;
  uint16_t old=TCNT1;
  TCCR1A=0; TCCR1B=_BV(CS10); TIMSK1=0; TCNT1=0;
  entropyReady=0;
  uint8_t saved=SREG; cli(); wdt_reset(); MCUSR &= ~_BV(WDRF);
  asm volatile("sts %0,%1\n\tsts %0,%2" : :
               "n"(_SFR_MEM_ADDR(WDTCSR)),
               "r"((uint8_t)(_BV(WDCE)|_BV(WDE))),
               "r"((uint8_t)_BV(WDIE)) : "memory");
  SREG=saved;
  for(uint8_t n=0;n<64;n++) {
    uint32_t t=millis();
    while(!entropyReady && (uint32_t)(millis()-t)<100) {}
    if(!entropyReady) { x^=(uint64_t)micros()+TCNT1; break; }
    saved=SREG; cli(); uint16_t v=entropySample; entropyReady=0; SREG=saved;
    x^=(uint64_t)v+((uint64_t)micros()<<16);
    x^=x<<13; x^=x>>7; x^=x<<17;
  }
  wdt_disable(); TCCR1B=0; TCCR1A=a; TCNT1=old; TIMSK1=mask; TCCR1B=b;
#else
  // Χρησιμοποιείται μόνο στον host simulator.
  x^=(uint64_t)micros()<<16;
#endif
  return x && x!=UINT64_MAX ? x : 1;
}
static void loadUID() {
  Identity i; EEPROM.get(UID_ADDRESS,i);
  nodeUid=read64(i.uid);
  if(i.magic!=UID_MAGIC || !nodeUid || nodeUid==UINT64_MAX) {
    nodeUid=generateUID(); i.magic=UID_MAGIC; write64(i.uid,nodeUid); EEPROM.put(UID_ADDRESS,i);
  }
}

// Ηλεκτρικό επίπεδο: ποτέ ενεργή οδήγηση HIGH.
static inline void busLow() { DDRB |= _BV(BUS_BIT); }
static inline void busRelease() { DDRB &= ~_BV(BUS_BIT); }
static inline bool busHigh() { return (PINB & _BV(BUS_BIT)) != 0; }
static bool due(uint32_t now,uint32_t target) { return (int32_t)(now-target)>=0; }
static void waitUntil(uint32_t t) { while(!due(micros(),t)) {} }
static bool waitLevel(bool high,uint16_t timeout) {
  uint32_t t=micros();
  while(busHigh()!=high) if((uint32_t)(micros()-t)>=timeout) return false;
  return true;
}
static uint16_t read16(const uint8_t *p) { return ((uint16_t)p[0]<<8)|p[1]; }
static void write16(uint8_t *p,uint16_t v) { p[0]=v>>8; p[1]=v; }
static void write32(uint8_t *p,uint32_t v) {
  p[0]=v>>24; p[1]=v>>16; p[2]=v>>8; p[3]=v;
}
static uint32_t read32(const uint8_t *p) {
  return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
}
#if NLP_SIZE_OPT
static uint16_t crc16Update(uint16_t crc,const uint8_t *p,uint8_t n) {
  while(n--) {
    uint8_t x=(uint8_t)(crc>>8)^*p++;x^=x>>4;
    crc=(uint16_t)((crc<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x);
  }
  return crc;
}
static uint16_t crc16(const uint8_t *p,uint8_t n){return crc16Update(0xFFFF,p,n);}
#else
static uint16_t crc16(const uint8_t *p,uint8_t n) {
  uint16_t crc=0xFFFF;
  while(n--) {
    uint8_t x=(uint8_t)(crc>>8)^*p++;x^=x>>4;
    crc=(uint16_t)((crc<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x);
  }
  return crc;
}
#endif
static bool validFrame(const Frame &f) {
  return f.b[2]==VERSION && read16(f.b)>0 && read16(f.b)!=0xFFFF &&
    read16(f.b+15)==crc16(f.b,15);
}
static Frame frameHeader(uint8_t kind,uint16_t origin,uint8_t seq) {
  Frame f={};
  write16(f.b,wireId()); f.b[2]=VERSION;f.b[3]=kind;write16(f.b+4,origin);f.b[6]=seq;
  return f;
}
static Frame makeFrame(uint8_t kind,uint16_t origin,uint8_t seq,
                       uint8_t sub,uint8_t sel,uint8_t type,uint8_t unit,uint32_t val) {
  Frame f=frameHeader(kind,origin,seq);
  f.b[7]=sub; f.b[8]=sel; f.b[9]=type; f.b[10]=unit;
  write32(f.b+11,val);
  write16(f.b+15,crc16(f.b,15));
  return f;
}

// Κάθε σύμβολο ξεκινά με κατερχόμενο μέτωπο. 0 = μακρύς LOW, 1 = σύντομος LOW.
static Frame identityFrame(uint8_t kind,uint8_t report=0) {
  Frame f=frameHeader(kind,wireId(),report);
  write64(f.b+7,nodeUid); write16(f.b+15,crc16(f.b,15)); return f;
}
static void printHex(const uint8_t* bytes,uint8_t n) {
  while(n--){
    uint8_t b=*bytes++;uint8_t hi=b>>4,lo=b&15;
    Serial.write(hi<10?'0'+hi:'A'+hi-10);
    Serial.write(lo<10?'0'+lo:'A'+lo-10);
  }
}
static void printUID(uint64_t u) {uint8_t bytes[8];write64(bytes,u);printHex(bytes,8);}
static void printIdentity(uint16_t id,uint64_t uid) {
#if !NLP_COMPACT_USB
  Serial.print(F("NODE ")); Serial.print(id); Serial.print(F(" UID ")); printUID(uid); Serial.println();
#endif
}
static uint32_t joinJitter() {
  return 20+((uint32_t)nodeUid^(uint32_t)(nodeUid>>32)^micros())%101;
}
#if NLP_PEER
static void peerReset();
static void peerObserveIdentity(uint16_t id,const uint8_t* uid);
#endif
#if NLP_RAW && NLP_AGENT
static void periodicStop(uint8_t reason);
#endif
static void startJoin(uint16_t candidate) {
#if NLP_RAW && NLP_AGENT
  periodicStop(4);
#endif
#if NLP_COMPACT_USB
  usbSession=false;
#endif
#if NLP_PEER
  peerReset();
#endif
  joined=false; claimReply=false; queueCount=0; pending=false;
  candidateId=permanentId(candidate)?candidate:1;
  joinPhase=0; joinDue=millis()+joinJitter();
}
static void nextCandidate() { startJoin(candidateId+1<TEMP_CONSOLE_ID?candidateId+1:1); }
static void renewUID() {
  Identity i={}; i.magic=UID_MAGIC; nodeUid=generateUID()^((uint64_t)micros()<<20);
  if(!nodeUid || nodeUid==UINT64_MAX) nodeUid=1;
  write64(i.uid,nodeUid); EEPROM.put(UID_ADDRESS,i); startJoin(1);
}
static __attribute__((noinline)) void handleIdentity(const Frame &f) {
  uint16_t other=read16(f.b); uint64_t uid=read64(f.b+7);
  if(!permanentId(other) || !uid || uid==UINT64_MAX) return;
  if(f.b[3]==JOIN_CLAIM && f.b[6]) printIdentity(other,uid);
  if(other!=wireId()){
#if NLP_PEER
    if(f.b[3]==JOIN_CLAIM&&read16(f.b+4)==other)peerObserveIdentity(other,f.b+7);
#endif
    return;
  }
  if(uid==nodeUid) {
    // Αν παρατηρηθεί άλλο ίδιο UID, επαναδημιουργείται χωρίς jumper.
    // Απόλυτα πανομοιότυπη και σύγχρονη εκπομπή δεν ανιχνεύεται πάντοτε.
    Serial.println(F("UID CONFLICT: REGENERATING")); renewUID(); return;
  }
  if(joined) {
    // Ενεργός κόμβος υπερισχύει νέου PROBE. Σε συγχώνευση δικτύων κερδίζει το μικρότερο UID.
    if(f.b[3]==JOIN_PROBE || nodeUid<uid) claimReply=true;
    else { Serial.println(F("ID CONFLICT: REJOIN")); nextCandidate(); }
  } else if(f.b[3]==JOIN_CLAIM || uid<nodeUid) nextCandidate();
}
static bool readBit(bool &bit) {
  if(!waitLevel(false,NLP_T(2200))) return false;
  uint32_t t=micros();
  if(!waitLevel(true,NLP_T(1100))) return false;
  uint32_t width=micros()-t;
  if(width>=NLP_T(100) && width<=NLP_T(430)) { bit=true; return true; }
  if(width>=NLP_T(530) && width<=NLP_T(1000)) { bit=false; return true; }
  return false;
}
static bool receiveFrame(Frame &f) {
  uint32_t t=micros();
  if(!waitLevel(true,NLP_T(4500))) return false;
  uint32_t width=micros()-t;
  if(width<NLP_T(1600) || width>NLP_T(4200)) return false;
  memset(&f,0,sizeof(f));
  for(uint8_t i=0;i<FRAME_SIZE;i++) {
    for(uint8_t j=0;j<8;j++) {
      bool bit;
      if(!readBit(bit)) return false;
      f.b[i]=(f.b[i]<<1)|bit;
    }
  }
  return validFrame(f);
}
enum TxResult : uint8_t { TX_FAILED, TX_SENT, TX_LOST_RECEIVED };

// Το αναγνωριστικό πηγής μεταδίδεται πρώτο, MSB first.
// Σε ταυτόχρονη εκπομπή, ο κόμβος που στέλνει 1 αλλά διαβάζει 0
// αποσύρεται και συνεχίζει ως δέκτης. Μικρότερο ID έχει προτεραιότητα.
static TxResult transmitFrame(const Frame &out,Frame &received) {
  if(!busHigh()) return TX_FAILED;
  memset(&received,0,sizeof(received));
  busLow();
  delayMicroseconds(SOF_US);
  busRelease();
  if(!waitLevel(true,NLP_T(1200))) return TX_FAILED;
  uint32_t slot=micros()+GAP_US;
  bool active=true;
  for(uint8_t i=0;i<FRAME_SIZE;i++) {
    for(int8_t j=7;j>=0;j--) {
      bool bit;
      if(active) {
        waitUntil(slot);
        bool intended=(out.b[i]&(1<<j))!=0;
        busLow();
        if(intended) {
          waitUntil(slot+SHORT_US);
          busRelease();
          waitUntil(slot+NLP_T(500));
          bit=busHigh();
          if(!bit) {
            active=false;
            if(!waitLevel(true,NLP_T(650))) return TX_FAILED;
          }
        } else {
          bit=false;
          waitUntil(slot+LONG_US);
          busRelease();
          if(!waitLevel(true,NLP_T(180))) return TX_FAILED;
        }
        slot+=BIT_US;
      } else {
        if(!readBit(bit)) return TX_FAILED;
      }
      received.b[i]=(received.b[i]<<1)|bit;
    }
  }
  busRelease();
  if(active) {
    waitUntil(slot);
    return TX_SENT;
  }
  return validFrame(received) ? TX_LOST_RECEIVED : TX_FAILED;
}

static bool queueFrame(const Frame &f) {
  if(queueCount==QUEUE_SIZE) {
#if !NLP_COMPACT_USB
    Serial.println(F("QUEUE FULL"));
#endif
    return false;
  }
  if(!queueCount){uint8_t m=f.b[3]==FW_BURST?11:41;queueAt=millis()+8+((uint16_t)(config.id%m)*17U+(uint16_t)f.b[6]*13U)%m;}
  queue[queueCount++]=f;
  return true;
}
#if NLP_AGENT
static bool ibRequest(uint8_t kind);
#endif
static void popFrame() {
  bool reset=false;
  if(queueCount) {
    const Frame &sent=queue[0];
    #if NLP_COMPACT_USB
    if(usbFW(sent.b[3])||ibRequest(sent.b[3]))usbAck(sent,0);
#else
    if((sent.b[3]>=FW_ENTER && sent.b[3]<=FW_FINISH) || sent.b[3]==FW_ENTER_LO || sent.b[3]==FW_ENTER_HI || sent.b[3]==FW_BURST || sent.b[3]==FW_QUERY) { Serial.print(F("FW TX OK ")); Serial.println(sent.b[6]); }
#if NLP_AGENT
    if(ibRequest(sent.b[3])) { Serial.print(F("IO TX OK ")); Serial.println(sent.b[6]); }
#endif
#endif
    if(rebootAfterAck && sent.b[3]==FW_ACK && sent.b[6]==rebootSeq &&
       read16(sent.b+4)==rebootOrigin && sent.b[7]==FW_ENTER_HI) reset=true;
    --queueCount; memmove(queue,queue+1,queueCount*sizeof(Frame));
  }
  if(reset) {
    rebootAfterAck=false;
#if NLP_RAW && NLP_AGENT
    periodicStop(4);
#endif
    EEPROM.update(BOOT_REQUEST_ADDR,BOOT_REQUEST);
#if (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
    Serial.flush(); busRelease(); wdt_enable(WDTO_15MS); while(true) {}
#else
    Serial.println(F("SIMULATED RESET"));
#endif
  }
  queueAt=millis()+8+(config.id%17);
}
static bool number(const char*s,uint16_t&out);
#if NLP_RAW
#if NLP_PEER
static bool peerMap(uint8_t id,int32_t&v,bool directory=false);
static bool peerEnabled();
static bool peerPolicy(uint16_t owner,uint8_t a,uint8_t b,uint8_t c,int32_t&v);
#endif
#include "NLP_IO.h"
#endif
#include "NLP_Semantic.h"
static void printRawFrame(const Frame &f,bool batch) {
#if NLP_COMPACT_USB
  usbWrite(f);
#else
  Serial.print(batch?F("IO RX "):F("FW RX "));
  printHex(f.b,FRAME_SIZE);
  Serial.println();
#endif
}
static void printFirmwareFrame(const Frame &f){printRawFrame(f,false);}
#if NLP_AGENT
static void printBatchFrame(const Frame &f){printRawFrame(f,true);}
#if NLP_PEER
#include "NLP_Peer.h"
#if NLP_HELPER
#include "NLP_Helper.h"
#endif
#endif
#endif
static __attribute__((noinline)) void firmwareEnter(const Frame &f) {
  uint16_t from=read16(f.b); uint8_t kind=f.b[3],seq=f.b[6];
  if(EEPROM.read(BOOT_PRESENT_ADDR)!=BOOT_PRESENT) {
    queueFrame(makeFrame(FW_ERROR,from,seq,kind,11,NONE,NO_UNIT,0)); return;
  }
  uint32_t now=millis();
  if(kind==FW_ENTER) {
    if(challengeSource && !due(now,challengeDeadline) && (challengeSource!=from || challengeSeq!=seq)) {
      queueFrame(makeFrame(FW_ERROR,from,seq,kind,10,NONE,NO_UNIT,0)); return;
    }
    if(!challengeSource || due(now,challengeDeadline)) {
      EEPROM.get(CHALLENGE_ADDR,challengeNonce);
      if(challengeNonce==0xFFFFFFFFUL) challengeNonce=0;
      ++challengeNonce; EEPROM.put(CHALLENGE_ADDR,challengeNonce);
      challengeSource=from; challengeSeq=seq; challengeFlags=0; challengeDeadline=now+20000;
    }
    queueFrame(makeFrame(FW_ACK,from,seq,kind,1,NONE,NO_UNIT,challengeNonce)); return;
  }
  if(challengeSource!=from || due(now,challengeDeadline) || !challengeSource) {
    queueFrame(makeFrame(FW_ERROR,from,seq,kind,10,NONE,NO_UNIT,0));return;
  }
  if(kind==FW_ENTER_HI && !(challengeFlags&1)) {
    queueFrame(makeFrame(FW_ERROR,from,seq,kind,10,NONE,NO_UNIT,0));return;
  }
  uint8_t half=(kind==FW_ENTER_HI); memcpy(challengeTag+half*4,f.b+11,4); challengeFlags|=1<<half;
  if(challengeFlags==3) {
    #if NLP_SIZE_OPT
uint8_t key[16];for(uint8_t i=0;i<16;i++)key[i]=EEPROM.read(KEY_ADDR+i);
    bool diff=!nlp_enter_verify(key,nodeUid,challengeNonce,from,challengeTag);
#else
uint8_t msg[18],key[16],tag[8],diff=0;
    write64(msg,nodeUid); write32(msg+8,challengeNonce); write16(msg+12,from);
    memcpy(msg+14,"ENTR",4);
    for(uint8_t i=0;i<16;i++)key[i]=EEPROM.read(KEY_ADDR+i);
    nlp_mac(key,msg,18,tag);
    for(uint8_t i=0;i<8;i++)diff|=tag[i]^challengeTag[i];
#endif
    challengeSource=0;
    if(diff) { queueFrame(makeFrame(FW_ERROR,from,seq,kind,3,NONE,NO_UNIT,0));return; }
    if(queueFrame(makeFrame(FW_ACK,from,seq,kind,0,NONE,NO_UNIT,0))) {
      rebootAfterAck=true; rebootOrigin=from; rebootSeq=seq;
    }
  } else queueFrame(makeFrame(FW_ACK,from,seq,kind,0,NONE,NO_UNIT,0));
}
static void printHardware(uint16_t n,uint8_t m,uint8_t d){
  if((m!=1&&m!=2)||(d!=1&&d!=2&&d!=4&&d!=8&&d!=16))return;
  Serial.print(F("MCU NODE "));Serial.print(n);Serial.print(m==2?F(" atmega328pb PHY "):F(" atmega328p PHY "));Serial.println(d*1000U);
}
static void dispatch(const Frame &f) {
  if(f.b[3]==JOIN_PROBE || f.b[3]==JOIN_CLAIM) {
#if NLP_COMPACT_USB
    if(f.b[3]==JOIN_CLAIM&&f.b[6])usbWrite(f);
#endif
    handleIdentity(f); return; }
  if(!joined) return;
  uint16_t from=read16(f.b),origin=read16(f.b+4);
  if(config.id && from==config.id) { Serial.println(F("WARNING: DUPLICATE NODE ID")); return; }
#if NLP_PEER
  if(f.b[3]==PEER_REQUEST||f.b[3]==PEER_RESULT){peerDispatch(f);return;}
#if NLP_HELPER
  if(f.b[3]==HELP_REQUEST){helperDispatch(f);return;}
  if(f.b[3]==HELP_RESULT){if(origin==config.id&&peerAllowed(from))usbWrite(f);return;}
  if(origin==config.id&&(ibRequest(f.b[3])||f.b[3]==S_SET||f.b[3]==FW_ENTER||f.b[3]==FW_ENTER_LO||f.b[3]==FW_ENTER_HI||f.b[3]==IDENTIFY))helperErase();
#endif
#endif
  #if NLP_AGENT
  if(ibRequest(f.b[3])){if(origin==config.id)ibDispatch(f,false);return;}
  if(f.b[3]==IB_RESULT||f.b[3]==IB_BYTES){if(origin==config.id)printBatchFrame(f);return;}
  #endif
  switch(f.b[3]) {
    case DISCOVER: case DESCRIBE:
      if(f.b[3]==DISCOVER||origin==config.id){queueFrame(identityFrame(JOIN_CLAIM,1));announce(from,f.b[6]);}break;
    case DESC0: case DESC1: case DESC2: case DESC3: case DESC_UNIT: case DESC_META:
#if NLP_COMPACT_USB
      if(!origin||origin==config.id)usbWrite(f);
#else
      receiveDescription(f);
#endif
      break;
    case DESC_END:
      if(origin==config.id&&f.b[11]<=MAX_CAP+NLP_RAW&&f.b[12]<=3){
#if NLP_COMPACT_USB
        usbWrite(f);
#else
        Serial.print(F("DESCRIBE DONE NODE "));Serial.print(from);
        Serial.print(F(" COUNT "));Serial.print(f.b[11]);
        Serial.print(F(" PROFILE "));Serial.println(f.b[12]);
        printHardware(from,f.b[13],f.b[14]);
#endif
      }break;
    case S_GET: case S_SET: if(!origin||origin==config.id) executeLocal(f,false);break;
    case CFG0: case CFG1: case CFG_COMMIT: case CFG_DEL:
#if NLP_AGENT
      if(origin==config.id){Frame a=frameHeader(CFG_ACK,from,f.b[6]);a.b[7]=f.b[3];a.b[8]=0;seal(a);queueFrame(a);}
#else
      if(origin==config.id) applyConfig(f,false);
#endif
      break;
    case CFG_ACK:
#if !NLP_AGENT
      configAck(f);
#endif
      break;
    case S_BOOL:case S_INT:case S_MILLI:case S_ERROR: if(origin==config.id) response(f);break;
    case FW_ENTER: case FW_ENTER_LO: case FW_ENTER_HI:
      if(origin==config.id) firmwareEnter(f);
      break;
    case FW_FINISH:
      if(origin==config.id && EEPROM.read(APP_VALID_ADDR)==0xA5) {
        uint16_t counter; EEPROM.get(FW_COUNTER_ADDR,counter);
        if(counter==read16(f.b+7))
          queueFrame(makeFrame(FW_ACK,from,f.b[6],FW_FINISH,0,NONE,NO_UNIT,0));
      } break;
    case FW_ACK: case FW_ERROR:
      if(origin==config.id) printFirmwareFrame(f);
      break;
    case IDENTIFY:
      if(read32(f.b+11)==config.id) {
        identifying=true; identifyState=false; identifyNext=millis(); identifyUntil=millis()+4000;
        queueFrame(makeFrame(IDENTIFY_ACK,origin,f.b[6],ANY,0,INTEGER,NO_UNIT,config.id));
      } break;
    case IDENTIFY_ACK:
      if(origin==config.id) {
#if NLP_COMPACT_USB
        usbWrite(f);
#else
        Serial.print(F("IDENTIFY NODE ")); Serial.println(from);
#endif
      }
      break;
    default: break;
  }
}
static bool unsignedDecimal(const char*s,uint32_t threshold,uint8_t last,uint32_t&out){
  if(!s||!*s)return false;
  uint32_t v=0;
  do {uint8_t d=(uint8_t)(*s++-'0');if(d>9||v>threshold||(v==threshold&&d>last))return false;
    v=v*10+d;
  }while(*s);
  out=v;return true;
}
static bool number(const char*s,uint16_t&out){uint32_t v;if(!unsignedDecimal(s,6553UL,4,v))return false;out=(uint16_t)v;return true;}
static bool signedDecimal(const char*s,int32_t&out){
  bool neg=*s=='-';if(neg||*s=='+')++s;
  uint32_t v;if(!unsignedDecimal(s,214748364UL,neg?8:7,v))return false;
  out=neg?(v==2147483648UL?INT32_MIN:-(int32_t)v):(int32_t)v;return true;
}
#if NLP_COMPACT_USB
#include "NLP_CompactUSB.h"
static void readyStatus(){}
#else
static void readyStatus(){
  Serial.print(joined?F("READY NODE "):F("JOINING NODE "));
  Serial.print(wireId());Serial.print(F(" COUNT "));
#if NLP_AGENT
  Serial.print(1);
#else
  Serial.print(config.count+NLP_RAW);
#endif
  Serial.print(F(" PROFILE "));Serial.println((uint8_t)(NLP_ENABLE_DS18B20|(NLP_ENABLE_TMP102<<1)));
}
static void status() {
  #if NLP_RAW
  #if NLP_AGENT
  Serial.print(F("NLP-BUS v0.9 "));
  #else
  Serial.print(F("NLP-BUS v0.7 "));
  #endif
#else
  Serial.print(F("NLP-BUS v0.6 "));
#endif
  printIdentity(wireId(),nodeUid);
  #if !NLP_AGENT
  for(uint8_t i=0;i<config.count;i++)printCapability(config.id,config.cap[i],typeOf(config.cap[i].driver),accessOf(config.cap[i].driver));
  #endif
  #if NLP_RAW
  printCapability(config.id,ioCapability,INTEGER,3);
  #endif
  readyStatus();
  printHardware(wireId(),NLP_MCU,NLP_PHY_DIV);
}
static void help(){
#if NLP_AGENT
 Serial.println(F("IO RAW"));
#else
#if defined(__AVR_ATmega328PB__)
  Serial.println(F("DISCOVER | DESCRIBE id | IDENTIFY id | CONFIG id ADD name driver pin [unit]"));
#else
  Serial.println(F("DISCOVER | DESCRIBE id | IDENTIFY id | CONFIG id ADD name driver PIN [unit]"));
#endif
  Serial.println(F("CONFIG id DEL name | GET [id] name | SET [id] name value | STATUS"));
  Serial.println(F("DRIVERS: GPIO_OUT GPIO_IN GPIO_PULLUP PWM ADC DS18B20 TMP102"));
#if NLP_RAW
  Serial.println(F("IO_RAW: GET id IO | SET id IO packed-op"));
  #if NLP_AGENT
  Serial.println(F("IO_BATCH: IO RAW frame"));
  #endif
#endif
#endif
}
static int8_t hexNibble(char c) {
  if(c>='0' && c<='9') return c-'0';
  if(c>='A' && c<='F') return c-'A'+10;
  return -1;
}
#include "NLP_CommandCode.h"
static void parse(char *line) {
  char *tokens[8]; uint8_t n=0;
  for(char *p=strtok(line," \t");p;p=strtok(NULL," \t")){if(n==8){Serial.println(F("TOO MANY TOKENS"));return;}tokens[n++]=p;}
  if(!n)return;
  const CommandCode command=commandCode(tokens[0]);
  if((command==CMD_HELP)){help();return;}
  if((command==CMD_STATUS)){status();return;}
  if(n==2&&(command==CMD_REGEN)&&NLP_STREQ(tokens[1],"UID")){if(!pending)renewUID();return;}
  if(!joined){Serial.println(F("JOIN IN PROGRESS"));return;}
  if((command==CMD_CONFIG)){
#if NLP_AGENT
    Serial.println(F("USE IO_RAW"));
#else
    parseConfig(tokens,n);
#endif
    return;}
  if(n==2&&(command==CMD_NODE)){uint16_t id;if(!pending&&number(tokens[1],id)&&permanentId(id))startJoin(id);else Serial.println(F("INVALID ID"));return;}
  if(n==1&&(command==CMD_CLEAR)){if(pending)return;
#if NLP_AGENT
    Serial.println(F("USE IO_RAW"));
#else
    releasePins();config.count=0;saveConfig();status();
#endif
    return;}
  if(n==1&&(command==CMD_DISCOVER)){status();queueFrame(makeFrame(DISCOVER,0,++nextSeq,0,0,0,0,0));return;}
  if(n==2&&(command==CMD_DESCRIBE)){uint16_t id;if(number(tokens[1],id)&&permanentId(id)){if(id==config.id)status();else queueFrame(makeFrame(DESCRIBE,id,++nextSeq,0,0,0,0,0));}return;}
  bool rawFW=(command==CMD_FW);
  #if NLP_AGENT
  bool rawIO=(command==CMD_IO);
  #else
  bool rawIO=false;
  #endif
  if((rawFW||rawIO) && n==3 && NLP_STREQ(tokens[1],"RAW")) {
    Frame f={};
    if(strlen(tokens[2])!=2*FRAME_SIZE) { Serial.println(rawIO?F("IO INVALID"):F("FW INVALID")); return; }
    for(uint8_t i=0;i<FRAME_SIZE;i++) {
      int8_t hi=hexNibble(tokens[2][2*i]),lo=hexNibble(tokens[2][2*i+1]);
      if(hi<0 || lo<0) { Serial.println(rawIO?F("IO INVALID"):F("FW INVALID")); return; }
      f.b[i]=(hi<<4)|lo;
    }
    bool valid=validFrame(f)&&read16(f.b)==config.id&&permanentId(read16(f.b+4));
    #if NLP_AGENT
    if(rawIO){
      if(!valid||!ibRequest(f.b[3])){Serial.println(F("IO INVALID"));return;}
      if(read16(f.b+4)==config.id){ibDispatch(f,true);Serial.print(F("IO TX OK "));Serial.println(f.b[6]);return;}
      if(queueFrame(f))Serial.println(F("IO QUEUED"));return;
    }
    #endif
    if(!valid || read16(f.b+4)==config.id || !((f.b[3]>=FW_ENTER && f.b[3]<=FW_FINISH) || f.b[3]==FW_ENTER_LO || f.b[3]==FW_ENTER_HI || f.b[3]==FW_BURST || f.b[3]==FW_QUERY)) {
      Serial.println(F("FW INVALID TARGET OR FRAME")); return;
    }
    if(queueFrame(f)) Serial.println(F("FW QUEUED"));
    return;
  }
  if((command==CMD_FIRMWARE) && n==2 && NLP_STREQ(tokens[1],"INFO")) {
    Serial.print(F("BOOTLOADER ")); Serial.println(EEPROM.read(BOOT_PRESENT_ADDR)==BOOT_PRESENT?F("PRESENT"):F("NOT INSTALLED")); return;
  }
  if((command==CMD_IDENTIFY) && n==2) {
    uint16_t id; if(!number(tokens[1],id) || !permanentId(id)) { Serial.println(F("INVALID ID")); return; }
    if(id==config.id) {
      identifying=true; identifyState=false; identifyNext=millis(); identifyUntil=millis()+4000;
      Serial.println(F("IDENTIFY LOCAL"));
    } else queueFrame(makeFrame(IDENTIFY,config.id,++nextSeq,ANY,0,INTEGER,NO_UNIT,id));
    return;
  }
#if !NLP_AGENT
  if((n==3||n==4)&&(command==CMD_TURN)&&(NLP_STREQ(tokens[1],"ON")||NLP_STREQ(tokens[1],"OFF"))){
    startRequest(S_SET,0,tokens[2],NLP_STREQ(tokens[1],"ON"));return;}
#endif
  if((n==2||n==3)&&(command==CMD_GET)){
    uint16_t target=0;const char*name=tokens[1];
    if(n==3){if(number(tokens[1],target)&&permanentId(target))name=tokens[2];else if(NLP_AGENT||!NLP_STREQ(tokens[2],"LED")){Serial.println(F("INVALID TARGET"));return;}}
    startRequest(S_GET,target,name,0);return;
  }
  if((n==3||n==4)&&(command==CMD_SET)){
    uint16_t target=0;const char*name=tokens[1];const char*val=tokens[n-1];
    if(n==4){if(!number(tokens[1],target)||!permanentId(target)){Serial.println(F("INVALID TARGET"));return;}name=tokens[2];}
    int32_t v;
#if !NLP_AGENT
    if(NLP_STREQ(val,"ON"))v=1;else if(NLP_STREQ(val,"OFF"))v=0;else
#endif
    if(!signedDecimal(val,v)){Serial.println(F("INVALID VALUE"));return;}
    startRequest(S_SET,target,name,v);return;
  }
  Serial.println(F("UNKNOWN COMMAND — HELP"));
}
static void serialService() {
  if(!Serial.available()) return;
  char ch=(char)Serial.read();
  if(ch=='\n' || ch=='\r') {
    if(commandOverflow) Serial.println(F("COMMAND TOO LONG"));
    else if(commandLen) { commandLine[commandLen]=0; parse(commandLine); }
    commandLen=0; commandOverflow=false;
  } else if(commandLen<sizeof(commandLine)-1 && !commandOverflow) {
    commandLine[commandLen++]=(char)toupper((unsigned char)ch);
  } else commandOverflow=true;
}
#endif
// Autonomous D4 demo for the three provisioned units only.
// The interval is time between edges, not a full on/off cycle.
static uint16_t blinkPeriodMs;
static uint32_t blinkAt;
#ifndef NLP_DEMO_BLINK_MS
#define NLP_DEMO_BLINK_MS 0
#endif
static_assert(NLP_DEMO_BLINK_MS==0 || NLP_DEMO_BLINK_MS==500 ||
              NLP_DEMO_BLINK_MS==1000 || NLP_DEMO_BLINK_MS==2000,
              "Set blink interval to 0, 500, 1000 or 2000 ms");
static void setupAutonomousBlink(){
  blinkPeriodMs=NLP_DEMO_BLINK_MS;
  blinkAt=millis()+blinkPeriodMs;
}
static void serviceAutonomousBlink(uint32_t now){
  if(!blinkPeriodMs || !due(now,blinkAt))return;
  blinkAt+=blinkPeriodMs;
  if(due(now,blinkAt))blinkAt=now+blinkPeriodMs;
  if(DDRD&_BV(DDD4))PIND=_BV(PD4); // Toggle D4 only, leaving other ports intact.
}
void setup() {
  busRelease(); PORTB &= ~_BV(BUS_BIT);
  Serial.begin(115200);
  pinMode(IDENTIFY_PIN,OUTPUT); digitalWrite(IDENTIFY_PIN,LOW);
  loadUID();
  loadConfig();
  #if NLP_AGENT
  ibSeed((uint32_t)generateUID());
#if NLP_PEER
  peerSeed(ibNext^0xA5763CB1UL);
#endif // new anti-stale ticket generation each reset; no EEPROM write
  #endif
  #if !NLP_AGENT
  activatePins();
  #endif
  setupAutonomousBlink();
#ifdef NLP_USER_SKETCH
  nlp_user_setup();
#endif
  lastActivity=millis();
  #if !NLP_COMPACT_USB
  status(); help();
#endif
  startJoin(config.id?config.id:1);
}
void loop() {
#if NLP_RAW && NLP_AGENT
  if(periodicMode&&due(millis(),periodicUntil))periodicStop(2);
#endif
#if NLP_HELPER
 helperTick(millis());
#endif
  // Ο δίαυλος παρακολουθείται ακόμη και όταν δεν υπάρχει αίτημα.
  if(!busHigh()) {
    Frame incoming;
    if(receiveFrame(incoming)) dispatch(incoming);
    lastActivity=millis(); return;
  }
  serialService();
#ifdef NLP_USER_SKETCH
  if(joined&&busHigh()&&!queueCount&&!pending)nlp_user_loop();
#endif
  uint32_t now=millis();
#if NLP_RAW && NLP_AGENT
  periodicTick(now,busHigh()&&!pending&&!queueCount);
#endif
  serviceAutonomousBlink(now);
#if NLP_PEER
  peerTick(now);
#endif
  #ifndef NLP_SKETCH_SPI
  #if NLP_RAW
  if(ioSpi)identifying=false;
  #endif
  if(identifying && due(now,identifyUntil)) { identifying=false; digitalWrite(IDENTIFY_PIN,LOW); }
  if(identifying && due(now,identifyNext)) { identifyState=!identifyState; digitalWrite(IDENTIFY_PIN,identifyState?HIGH:LOW); identifyNext=now+200; }
  #endif
  if(!busHigh() || (uint32_t)(now-lastActivity)<8) return;
  Frame received;
  if(!joined) {
    if(!due(now,joinDue)) return;
    Frame joinMessage=identityFrame(joinPhase?JOIN_CLAIM:JOIN_PROBE);
    TxResult r=transmitFrame(joinMessage,received); lastActivity=millis();
    if(r==TX_SENT) {
      if(!joinPhase) { joinPhase=1; joinDue=millis()+650+joinJitter(); }
      else {
        config.id=candidateId; config.magic=CONFIG_MAGIC; saveConfig();
        joined=true; nextClaim=millis()+10000+joinJitter()*20;
        printIdentity(config.id,nodeUid); readyStatus(); announce(0,0);
        queueFrame(makeFrame(DISCOVER,config.id,++nextSeq,ANY,0,NONE,NO_UNIT,0));
      }
    } else { joinDue=millis()+joinJitter(); if(r==TX_LOST_RECEIVED) dispatch(received); }
    return;
  }
  if(claimReply || due(now,nextClaim)) {
    Frame claim=identityFrame(JOIN_CLAIM);
    TxResult r=transmitFrame(claim,received); lastActivity=millis();
    claimReply=false; nextClaim=millis()+10000+joinJitter()*20;
    if(r==TX_LOST_RECEIVED) dispatch(received);
    return;
  }
  serviceAnnouncement();
  if(queueCount && due(now,queueAt)) {
#if NLP_PEER
    if(peerDiscard(queue[0],now)
#if NLP_HELPER
       ||helperDiscard(queue[0],now)
#endif
      ){popFrame();return;}
#endif
    TxResult r=transmitFrame(queue[0],received);
    lastActivity=millis();
    if(r==TX_SENT) popFrame();
    else {
      queueAt=millis()+12+((config.id%47U)*7U+queue[0].b[6])%47U;
      if(r==TX_LOST_RECEIVED) dispatch(received);
    }
    return;
  }
  if(pending && due(now,dueAt)) {
    if(attempts>=3) {
      #if NLP_COMPACT_USB
      if(!ownMatched)usbAck(pendingFrame,4);
#else
      if(pendingFrame.b[3]>=CFG0 && pendingFrame.b[3]<=CFG_DEL)
        Serial.println(F("NO CONFIG CONFIRMATION: check ID and DISCOVER"));
      else if(!ownMatched) Serial.println(F("NO CONFIRMATION"));
#endif
      pending=false; return;
    }
    TxResult r=transmitFrame(pendingFrame,received);
    lastActivity=millis();
    if(r==TX_SENT) {
      ++attempts;
      if(ownMatched && pendingFrame.b[3]<CFG0) pending=false;
      else dueAt=millis()+(pendingFrame.b[3]>=CFG0?3000:2200)+(wireId()%23)*3;
    } else {
      // Η απώλεια arbitration δεν σημαίνει ότι μεταδόθηκε η αίτηση.
      // Περιορίζουμε όμως και τις συνεχείς αποτυχημένες προσπάθειες.
      ++attempts; dueAt=millis()+25+(config.id*13UL+attempts*17UL)%89;
      if(r==TX_LOST_RECEIVED) dispatch(received);
    }
  }
  #if !NLP_AGENT
  if(!pending&&!queueCount&&busHigh()&&config.count){static uint8_t d=0;if(d>=config.count)d=0;serviceDriver(config.cap[d],runtime[d],millis());d++;}
  #endif
}
