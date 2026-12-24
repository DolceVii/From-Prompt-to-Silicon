#pragma once
#ifndef NLP_HELPER
#define NLP_HELPER 0
#endif
// v0.7 experimental: runtime resource ownership and generic transactions.
#include <Wire.h>
#include <SPI.h>
#if !NLP_PEER || NLP_COMPACT_USB
#include <SoftwareSerial.h>
#endif
#include <new.h>
static constexpr uint32_t IO_PINS=0xFFFFCUL & ~(1UL<<8) & ~(1UL<<13);
static constexpr uint32_t I2C_PINS=(1UL<<18)|(1UL<<19), SPI_PINS=0x3C00UL;
enum IoMode:uint8_t { FREE, IN, PULLUP, OUT, OD, PWM_MODE, ADC_MODE, I2C_MODE, SPI_MODE, OW_MODE, UART_MODE };
enum IoOp:uint8_t { IO_MAP=1, IO_MODE=2, IO_WRITE=3, IO_READ=4, IO_PORT=5, IO_PWM=6, IO_ADC=7, IO_RELEASE=8, IO_CONFIG=9, IO_BEGIN=10, IO_PUSH=11, IO_XFER=12, IO_FETCH=13, IO_END=14, IO_SCAN=15, IO_SEQ=16 };
static uint8_t ioMode[20]={}, ioBuffer[32]={}, ioLen=0, ioCs=255, ioOw=255, ioRx=255, ioTx=255, ioSpiOpts=0;
static bool ioSpi=false,ioI2c=false;
extern uint8_t periodicMode,periodicPin;
#if NLP_PEER && !NLP_COMPACT_USB
static const bool ioUart=false;
#else
static bool ioUart=false;
#endif
static uint16_t ioOwner=0;static uint32_t ioUntil=0;
#include "NLP_Lease.h"

#if !NLP_PEER || NLP_COMPACT_USB
alignas(SoftwareSerial) static uint8_t ioUartStorage[sizeof(SoftwareSerial)];
static SoftwareSerial* ioSerial=nullptr;
#endif
static uint32_t ioNamedMask(){
#if NLP_AGENT
 return 0;
#else
 uint32_t m=0;for(uint8_t i=0;i<config.count;i++){const Capability&c=config.cap[i];if(c.driver==TMP102)m|=I2C_PINS;else if(c.pin<20)m|=1UL<<c.pin;}return m;
#endif
}
static uint32_t ioMask(){uint32_t m=0;for(uint8_t p=20;p>2;)m=(m<<1)|(ioMode[--p]!=FREE);return m<<2;}
static bool ioPin(uint8_t p){
 static_assert(IO_PINS==0xFDEFCUL,"IO pin limit changed");
#if NLP_AGENT
 return p>=2&&p<20&&p!=8&&p!=13&&!(periodicMode==1&&p==periodicPin);
#else
 return p<20&&(IO_PINS&(1UL<<p))&&!(ioNamedMask()&(1UL<<p));
#endif
}
static bool ioCan(uint32_t m){return !(m&(ioNamedMask()|ioMask()));}
static void ioResetPin(uint8_t p){if(ioMode[p]==PWM_MODE)analogWrite(p,0);digitalWrite(p,LOW);pinMode(p,INPUT);ioMode[p]=FREE;}
static __attribute__((noinline)) void ioMark(uint32_t m,uint8_t mode){m>>=2;for(uint8_t p=2;m&&p<20;p++,m>>=1)if(m&1){if(mode==FREE)ioResetPin(p);else ioMode[p]=mode;}}
static void ioReleaseMask(uint32_t m){ioMark(m,FREE);}
static void ioLow(uint8_t p){digitalWrite(p,LOW);pinMode(p,OUTPUT);}
static void ioFloat(uint8_t p){pinMode(p,INPUT);}
static bool ioOwReset(uint8_t p){ioLow(p);delayMicroseconds(500);ioFloat(p);delayMicroseconds(70);bool ok=!digitalRead(p);delayMicroseconds(410);return ok&&digitalRead(p);}
static void ioOwBitWrite(uint8_t p,bool bit){uint8_t old=SREG;cli();ioLow(p);if(bit){delayMicroseconds(6);ioFloat(p);SREG=old;delayMicroseconds(64);}else{delayMicroseconds(60);ioFloat(p);SREG=old;delayMicroseconds(10);}}
static void ioOwWrite(uint8_t p,uint8_t b){for(uint8_t i=0;i<8;i++,b>>=1)ioOwBitWrite(p,b&1);}
static bool ioOwBitRead(uint8_t p){uint8_t old=SREG;cli();ioLow(p);delayMicroseconds(3);ioFloat(p);delayMicroseconds(10);bool b=digitalRead(p);SREG=old;delayMicroseconds(53);return b;}
static uint8_t ioOwRead(uint8_t p){uint8_t b=0;for(uint8_t i=0;i<8;i++)if(ioOwBitRead(p))b|=1<<i;return b;}
#if NLP_SIZE_OPT
static uint32_t ioBaud(uint8_t n){return n<=4?(1200UL<<n):0;}
static uint32_t ioSpiRate(uint8_t n){return n<=4?(125000UL<<n):0;}

#else
static uint32_t ioBaud(uint8_t n){switch(n){case 0:return 1200;case 1:return 2400;case 2:return 4800;case 3:return 9600;case 4:return 19200;default:return 0;}}
static uint32_t ioSpiRate(uint8_t n){switch(n){case 0:return 125000;case 1:return 250000;case 2:return 500000;case 3:return 1000000;case 4:return 2000000;default:return 0;}}

#endif
static bool ioConfigure(uint8_t bus,uint8_t a,uint8_t b){
 if(bus==1){ // I2C hardware, external pull-ups mandatory
  if(b>1||ioI2c||!ioCan(I2C_PINS))return false;
  Wire.begin();if(b)Wire.setClock(400000UL);else Wire.setClock(100000UL);Wire.setWireTimeout(2500,true);digitalWrite(A4,LOW);digitalWrite(A5,LOW);ioMark(I2C_PINS,I2C_MODE);ioI2c=true;return true;
 }
 if(bus==2){ // SPI master, explicit CS, SS (D10) also reserved
  if(!ioPin(a)||a==11||a==12||(b>>2)>4||ioSpi||!ioCan(SPI_PINS|(1UL<<a)))return false;
  identifying=false;digitalWrite(a,HIGH);pinMode(a,OUTPUT);SPI.begin();ioMark(SPI_PINS|(1UL<<a),SPI_MODE);ioCs=a;ioSpiOpts=b;ioSpi=true;return true;
 }
 if(bus==3){if(!ioPin(a)||ioMode[a]||ioOw!=255)return false;digitalWrite(a,LOW);pinMode(a,INPUT);ioMode[a]=OW_MODE;ioOw=a;return true;}
#if !NLP_PEER || NLP_COMPACT_USB
 if(bus==4){uint8_t tx=b&31,rate=b>>5;if(rate>4||a==tx||!ioPin(a)||!ioPin(tx)||ioMode[a]||ioMode[tx]||ioUart)return false;
  ioSerial=new(ioUartStorage) SoftwareSerial(a,tx);ioSerial->begin(ioBaud(rate));ioSerial->stopListening();ioMode[a]=ioMode[tx]=UART_MODE;ioRx=a;ioTx=tx;ioUart=true;return true;
 }
#endif
 return false;
}
static bool ioRelease(uint8_t bus){
 if(bus==1&&ioI2c&&periodicMode<2){Wire.end();ioReleaseMask(I2C_PINS);ioI2c=false;return true;}
 if(bus==2&&ioSpi){SPI.end();ioReleaseMask(SPI_PINS|(1UL<<ioCs));pinMode(13,OUTPUT);digitalWrite(13,LOW);ioSpi=false;return true;}
 if(bus==3&&ioOw!=255){ioResetPin(ioOw);ioOw=255;return true;}
#if !NLP_PEER || NLP_COMPACT_USB
 if(bus==4&&ioUart){ioSerial->end();ioSerial->~SoftwareSerial();ioResetPin(ioRx);ioResetPin(ioTx);ioSerial=nullptr;ioUart=false;return true;}
#endif
 return false;
}
// Shared bounded I2C transaction, no global stage buffer alias for a local service.
static __attribute__((noinline)) int8_t ioI2cTransfer(uint8_t a,uint8_t*buffer,uint8_t&len,uint8_t b){
 Wire.clearWireTimeoutFlag();
 if(len||!b){Wire.beginTransmission(a);Wire.write(buffer,len);uint8_t e=Wire.endTransmission((uint8_t)(!b));if(e||Wire.getWireTimeoutFlag()){len=0;return -1-e;}}
 len=0;if(b){uint8_t got=Wire.requestFrom(a,b,(uint8_t)true);while(len<got&&len<b&&Wire.available())buffer[len++]=Wire.read();if(got!=b||len!=b||Wire.getWireTimeoutFlag())return -8;}
 return len;
}
#include "NLP_Periodic.h"
static SPISettings ioFixedSpi(uint8_t opts){
 uint8_t mode=(opts&3)*4;
 switch(opts>>2){
 case 0:return SPISettings(125000UL,MSBFIRST,mode);
 case 1:return SPISettings(250000UL,MSBFIRST,mode);
 case 2:return SPISettings(500000UL,MSBFIRST,mode);
 case 3:return SPISettings(1000000UL,MSBFIRST,mode);
 case 4:return SPISettings(2000000UL,MSBFIRST,mode);
 default:return SPISettings(0,MSBFIRST,mode);
 }
}
static bool ioXfer(uint8_t bus,uint8_t a,uint8_t b,int32_t&v){
 if(bus==1&&ioI2c&&periodicMode<2){ // a=7-bit address, b=read count; zero-byte write is a scan probe
  if(a<8||a>119||b>32)return false;v=ioI2cTransfer(a,ioBuffer,ioLen,b);return true;
 }
 if(bus==2&&ioSpi){SPI.beginTransaction(ioFixedSpi(ioSpiOpts));digitalWrite(ioCs,LOW);for(uint8_t i=0;i<ioLen;i++)ioBuffer[i]=SPI.transfer(ioBuffer[i]);digitalWrite(ioCs,HIGH);SPI.endTransaction();v=ioLen;return true;}
 if(bus==3&&ioOw!=255){if(b>16||ioLen>16)return false;if(a&&!ioOwReset(ioOw)){ioLen=0;v=-1;return true;}for(uint8_t i=0;i<ioLen;i++)ioOwWrite(ioOw,ioBuffer[i]);for(uint8_t i=0;i<b;i++)ioBuffer[i]=ioOwRead(ioOw);ioLen=b;v=b;return true;}
#if !NLP_PEER || NLP_COMPACT_USB
 if(bus==4&&ioUart){ // write operation; receive window is bounded, software UART only
  if(b>32||ioLen>16)return false;ioSerial->listen();for(uint8_t i=0;i<ioLen;i++)ioSerial->SoftwareSerial::write(ioBuffer[i]);ioLen=0;uint32_t until=millis()+30;while(ioLen<b&&!due(millis(),until)){if(ioSerial->SoftwareSerial::available())ioBuffer[ioLen++]=ioSerial->SoftwareSerial::read();}ioSerial->stopListening();v=ioLen;return true;
 }
#endif
 return false;
}
// Validate the full I/O operation before executing; sequence can validate every step first.
static bool ioGPIO(uint8_t op,uint8_t a,uint8_t b,uint8_t c,uint8_t&v,bool validate=false){
 if(op==IO_WRITE){if(!ioPin(a)||(ioMode[a]!=OUT&&ioMode[a]!=OD)||c>1)return false;if(!validate){if(ioMode[a]==OUT)digitalWrite(a,c);else pinMode(a,c?INPUT:OUTPUT);v=c;}return true;}
 if(op==IO_READ){if(!ioPin(a)||!ioMode[a]||ioMode[a]>OD)return false;if(!validate)v=digitalRead(a);return true;}
 if(op!=IO_PORT)return false;
 bool rd=a&128;a&=127;uint8_t start=a*8;if(a>2)return false;
 for(uint8_t p=start,mask=b;mask;p++,mask>>=1)if(mask&1){if(!ioPin(p)||(rd?(!ioMode[p]||ioMode[p]>OD):ioMode[p]!=OUT))return false;}
 if(validate)return true;v=rd?0:c&b;
 for(uint8_t p=start,mask=b,bit=1;mask;p++,mask>>=1,bit<<=1)if(mask&1){if(rd){if(digitalRead(p))v|=bit;}else digitalWrite(p,(c&bit)!=0);}
 return true;
}
#if NLP_AGENT
static bool ioScan(uint8_t bus,int32_t&v){
 if(bus==1&&ioI2c&&periodicMode<2){ // non-data address probe. 112 addresses, 14-byte bitmap.
  memset(ioBuffer,0,14);ioLen=14;Wire.clearWireTimeoutFlag();
  for(uint8_t addr=8;addr<120;addr++){uint8_t len=0;int8_t e=ioI2cTransfer(addr,ioBuffer,len,0);if(Wire.getWireTimeoutFlag()||e==-5){ioLen=0;v=-8;return true;}if(!e)ioBuffer[(addr-8)>>3]|=1<<((addr-8)&7);}
  v=14;return true;
 }
 if(bus==3&&ioOw!=255){ // one ROM search branch per call; 8 ROM bytes + last discrepancy
  if(ioLen!=0&&ioLen!=9)return false;
  uint8_t d=ioLen?ioBuffer[8]:0,lastZero=0;
  if(d>64)return false;if(!ioLen)memset(ioBuffer,0,9);
  if(!ioOwReset(ioOw)){ioLen=0;v=0;return true;}ioOwWrite(ioOw,0xF0);
  for(uint8_t bit=1;bit<=64;bit++){
   bool id=ioOwBitRead(ioOw),cmp=ioOwBitRead(ioOw),dir;
   if(id&&cmp){ioLen=0;v=-1;return true;}
   uint8_t idx=(bit-1)>>3,mask=1<<((bit-1)&7);
   if(id!=cmp)dir=id;else {dir=bit<d?(ioBuffer[idx]&mask)!=0:bit==d;if(!dir)lastZero=bit;}
   if(dir)ioBuffer[idx]|=mask;else ioBuffer[idx]&=~mask;
   ioOwBitWrite(ioOw,dir);
  }
  ioBuffer[8]=lastZero;ioLen=9;v=9;return true;
 }
 return false;
}
static bool ioSequence(int32_t&v){
 // up to eight 4-byte steps; no new pin claims; invalid sequences perform zero writes.
 if(!ioLen||ioLen%4)return false;
 uint8_t dummy=0;
 for(uint8_t i=0;i<ioLen;i+=4){uint8_t op=ioBuffer[i],a=ioBuffer[i+1],b=ioBuffer[i+2],c=ioBuffer[i+3];if(op==32){if(a||((uint16_t)b<<8|c)>2000)return false;}else if(!ioGPIO(op,a,b,c,dummy,true))return false;}
 uint8_t n=ioLen,out=0;
 for(uint8_t i=0;i<n;i+=4){uint8_t op=ioBuffer[i],a=ioBuffer[i+1],b=ioBuffer[i+2],c=ioBuffer[i+3];if(op==32)delayMicroseconds((uint16_t)b<<8|c);else{uint8_t value=0;ioGPIO(op,a,b,c,value);if(op==IO_READ||(op==IO_PORT&&(a&128)))ioBuffer[out++]=(uint8_t)value;}}
 ioLen=out;v=out;return true;
}
#endif
#if NLP_AGENT
static bool ibBlockOld();
#endif
static bool ioExecute(uint32_t word,uint16_t owner,int32_t&v){
 uint8_t op=word>>24,a=word>>16,b=word>>8,c=word;v=0;
 #if NLP_AGENT
 if(op!=IO_MAP&&ibBlockOld())return false;
 #endif
 if(ioOwner&&due(millis(),ioUntil)){ioOwner=0;ioLen=0;}
 #if NLP_PEER
 if(op==17)return peerPolicy(owner,a,b,c,v);
#endif
 if(op==IO_MAP){
  if(a<=2){v=a==0?(IO_PINS&~(ioMask()|ioNamedMask())):a==1?ioMask():ioNamedMask();return true;}
#if NLP_AGENT
  if(a==3&&b<20){v=ioMode[b];return true;}
  if(a==4){v=0x0900;return true;}
  if(a==5){v=IO_PINS;return true;}
  if(a==9&&!b&&!c){v=periodicMode|(uint32_t(periodicReason)<<2)|(uint32_t(periodicPin&31)<<5)|(uint32_t(periodicOwner)<<10);return true;}
  #if NLP_PEER
  if(a==6){v=NLP_HELPER?0x5FFFFFUL:NLP_COMPACT_USB?0xEEFFFFFUL:0x7FF7FUL;return true;}
  if(a==7||a==8)return !c&&peerMap(b,v,a==8);
#else
  if(a==6){v=0x1FFFFUL;return true;}
#endif
#endif
  return false;
 }
 if(op==IO_MODE){if(!ioPin(a)||c<IN||c>OD||ioMode[a]>OD)return false;
  if(c==IN||c==PULLUP)pinMode(a,c==IN?INPUT:INPUT_PULLUP);else if(c==OUT){digitalWrite(a,b&1);pinMode(a,OUTPUT);}else{digitalWrite(a,LOW);pinMode(a,b&1?INPUT:OUTPUT);}ioMode[a]=c;v=c;return true;}
 if(op==IO_WRITE||op==IO_READ||op==IO_PORT){uint8_t value=0;bool ok=ioGPIO(op,a,b,c,value);v=value;return ok;}
 if(op==IO_PWM){if(!ioPin(a)||(!((a>=3&&a<=6&&a!=4)||(a>=9&&a<=11)))||(ioMode[a]&&ioMode[a]!=PWM_MODE))return false;pinMode(a,OUTPUT);analogWrite(a,c);ioMode[a]=PWM_MODE;v=c;return true;}
 if(op==IO_ADC){if(a<14||!ioPin(a)||(ioMode[a]&&ioMode[a]!=ADC_MODE))return false;pinMode(a,INPUT);ioMode[a]=ADC_MODE;v=analogRead(a);return true;}
 if(op==IO_RELEASE){if(a==0){if(!ioPin(c)||!ioMode[c]||ioMode[c]>ADC_MODE)return false;ioResetPin(c);return true;}return !ioOwner&&ioRelease(a);}
 if(op==IO_CONFIG)return !ioOwner&&ioConfigure(a,b,c);
 if(op==IO_BEGIN){if(ioOwner&&ioOwner!=owner)return false;ioOwner=owner;ioRenewLease();ioLen=0;return true;}
 if(!ioOwner||ioOwner!=owner)return false;ioRenewLease();
 if(op==IO_PUSH){if((a!=1&&a!=2)||ioLen+a>32)return false;ioBuffer[ioLen++]=b;if(a==2)ioBuffer[ioLen++]=c;v=ioLen;return true;}
 if(op==IO_XFER)return ioXfer(a,b,c,v);
#if NLP_AGENT
 if(op==IO_SCAN)return ioScan(a,v);
 if(op==IO_SEQ)return ioSequence(v);
#endif
 if(op==IO_FETCH){if(a>=ioLen)return false;v=ioBuffer[a];return true;}
 if(op==IO_END){ioOwner=0;ioLen=0;return true;}return false;
}
struct IoReplay { uint16_t owner; uint8_t seq; bool ok; uint32_t word; int32_t value; uint32_t until; };
static IoReplay ioReplay[3]={};static uint8_t ioReplayNext=0;
static bool ioDispatch(const Frame&f,int32_t&v){
 if(f.b[3]==S_GET){v=IO_PINS&~(ioMask()|ioNamedMask());return true;}
 // Only directed raw commands, never broadcast control.
 if(read16(f.b+4)!=config.id)return false;
 uint16_t owner=read16(f.b);uint32_t word=read32(f.b+11);
 for(auto&r:ioReplay)if(r.owner==owner&&r.seq==f.b[6]&&r.word==word&&!due(millis(),r.until)){v=r.value;return r.ok;}
 bool ok=ioExecute(word,owner,v);IoReplay&r=ioReplay[ioReplayNext];if(++ioReplayNext==3)ioReplayNext=0;r={owner,f.b[6],ok,word,v,millis()+5000};return ok;
}
static const Capability ioCapability={{'I','O',0},{'R','A','W',0},8,0};

#if NLP_AGENT
#include "NLP_IOBatch.h"
#endif






