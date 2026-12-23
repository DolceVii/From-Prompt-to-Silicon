#include <stdint.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#include <vector>
#include <string>
static uint8_t ioMode[20]={},ioBuffer[32]={};
static uint32_t nowMs=0;
static const uint8_t LOW=0,OUTPUT=1,OUT=3;
static uint8_t level[20],mode[20];static unsigned effects=0,xfer=0;
static uint32_t millis(){return nowMs;}
static bool due(uint32_t n,uint32_t t){return int32_t(n-t)>=0;}
static uint16_t read16(const uint8_t*p){return (uint16_t(p[0])<<8)|p[1];}
static struct{uint16_t id=1;}config;
extern uint8_t periodicMode,periodicPin;
static bool ioPin(uint8_t p){return p>=2&&p<20&&p!=8&&p!=13&&!(periodicMode==1&&p==periodicPin);}
static bool ioConfigure(uint8_t b,uint8_t,uint8_t){assert(b==1);if(ioMode[18]||ioMode[19])return false;ioMode[18]=ioMode[19]=7;return true;}
static void digitalWrite(uint8_t p,uint8_t v){level[p]=v;effects++;}
static void pinMode(uint8_t p,uint8_t v){mode[p]=v;}
static void ioResetPin(uint8_t p){ioMode[p]=0;mode[p]=0;level[p]=0;}
static bool ioRelease(uint8_t b){assert(b==1);assert(periodicMode==0);ioMode[18]=ioMode[19]=0;return true;}
struct LCDMock{
 std::vector<uint8_t> bytes;bool fail=false,timeout=false;unsigned ninit=0,cursor=0;std::string screen=std::string(16,' ');
 void clearWireTimeoutFlag(){}
 void beginTransmission(uint8_t addr){assert(addr==0x27);bytes.clear();}
 void write(uint8_t b){bytes.push_back(b);}
 uint8_t endTransmission(bool stop){assert(stop);xfer++;assert(bytes.size()==3||bytes.size()==6);if(fail)return 2;
  for(unsigned i=0;i<bytes.size();i+=3){assert((bytes[i]&0xe)==8);assert(bytes[i+1]==(bytes[i]|4));assert(bytes[i+2]==bytes[i]);}
  if(bytes.size()==3){ninit++;return 0;}
  uint8_t value=(bytes[0]&0xf0)|(bytes[3]>>4);assert((bytes[0]&1)==(bytes[3]&1));
  if(bytes[0]&1){assert(cursor<16);screen[cursor++]=char(value);}
  else if(value==0x80)cursor=0;else if(value==1){screen=std::string(16,' ');cursor=0;}
  return 0;
 }
 bool getWireTimeoutFlag(){return timeout;}
}Wire;
static unsigned rtcReads=0;static bool rtcOSF=false,rtcFail=false;
static uint8_t rtcData[16]={0x59,0x59,0x23,7,0x31,0x12,0x26};
static int8_t ioI2cTransfer(uint8_t a,uint8_t*buf,uint8_t&len,uint8_t reads){
 if(a==0x27){assert(!reads);Wire.clearWireTimeoutFlag();Wire.beginTransmission(a);for(unsigned i=0;i<len;i++)Wire.write(buf[i]);len=0;return Wire.endTransmission(true)||Wire.getWireTimeoutFlag()?-1:0;}
 assert(a==0x68&&len==1&&buf[0]==0&&reads==16);rtcReads++;xfer++;if(rtcFail)return -8;memcpy(buf,rtcData,16);if(rtcOSF)buf[15]|=128;len=16;return 16;
}
#include "../NLP_BUS_v041/NLP_Periodic.h"
static void reset(uint32_t n=0){periodicStop(4);periodicReason=0;memset(ioMode,0,20);memset(ioBuffer,0,32);memset(level,0,20);memset(mode,0,20);effects=xfer=rtcReads=0;rtcOSF=rtcFail=false;nowMs=n;Wire=LCDMock();}
static bool led(uint16_t owner,uint8_t pin,uint16_t period,uint16_t ttl){ioBuffer[0]=pin;ioBuffer[1]=period>>8;ioBuffer[2]=period;ioBuffer[3]=ttl>>8;ioBuffer[4]=ttl;int32_t result;return periodicCommand(1,owner,result);}
static bool lcd(uint16_t owner,uint8_t address,uint32_t sec,uint16_t ttl){ioBuffer[0]=address;ioBuffer[1]=sec>>16;ioBuffer[2]=sec>>8;ioBuffer[3]=sec;ioBuffer[4]=ttl>>8;ioBuffer[5]=ttl;int32_t result;return periodicCommand(2,owner,result);}
static bool rtc(uint16_t owner,uint8_t address,uint16_t ttl){ioBuffer[0]=0x27;ioBuffer[1]=address;ioBuffer[2]=ttl>>8;ioBuffer[3]=ttl;int32_t result;return periodicCommand(3,owner,result);}
static bool stop(uint16_t owner){int32_t result;return periodicCommand(0,owner,result);}
static void tick(uint32_t n,bool idle=true){nowMs=n;unsigned prior=xfer;periodicTick(n,idle);assert(xfer-prior<=1);}
static void run(uint32_t start,unsigned ms){for(unsigned i=0;i<ms;i++)tick(start+i);}
int main(){
 for(uint8_t id=1;id<=3;id++)for(uint8_t owner=1;owner<=3;owner++){
  config.id=id;reset(0xffffff00);assert(led(owner,4,50,2));assert(!ioPin(4)&&ioMode[4]==OUT);assert(!lcd(owner,0x27,0,2));tick(0xffffff00+49);assert(!level[4]);tick(0xffffff00+50);assert(level[4]);tick(0xffffff00+100);assert(!level[4]);
  for(uint8_t other=1;other<=3;other++)if(other!=owner&&other!=id)assert(!stop(other));
  tick(0xffffff00+2000);assert(!periodicMode&&!level[4]&&!ioMode[4]&&periodicReason==2);
  reset(0xffffff00);assert(lcd(owner,0x27,86399,3));assert(ioMode[18]==7&&ioMode[19]==7);for(unsigned i=0;i<100;i++)tick(0xffffff00+i,false);assert(xfer==0);
  run(0xffffff00+100,500);assert(Wire.ninit==4&&Wire.screen.substr(0,8)=="23:59:59");run(0xffffff00+1100,500);assert(Wire.screen.substr(0,8)=="00:00:00");assert(stop(id)&&periodicReason==1&&!ioMode[18]&&!ioMode[19]);
 }
 reset();assert(!led(1,8,50,2)&&!led(1,4,49,2)&&!led(1,4,50,0)&&!lcd(1,0x26,0,2)&&!lcd(1,0x27,86400,2));assert(!effects&&!xfer);
 ioMode[4]=3;assert(!led(1,4,50,2));ioMode[18]=7;assert(!lcd(1,0x27,0,2));assert(!periodicMode);
 reset();assert(lcd(1,0x27,0,2));Wire.fail=true;tick(50);assert(periodicReason==3&&!periodicMode&&!ioMode[18]);tick(51);assert(xfer==1);
 reset();assert(lcd(1,0x27,0,2));Wire.timeout=true;tick(50);assert(periodicReason==3&&!periodicMode&&!ioMode[18]);
 reset();assert(led(1,4,50,2));periodicStop(4);assert(!periodicMode&&!ioMode[4]&&periodicReason==4);tick(100);assert(!level[4]);
 for(unsigned id=1;id<=3;id++)for(unsigned owner=1;owner<=3;owner++){
  config.id=id;reset(0xffffff00);rtcData[0]=0x59;rtcData[1]=0x59;rtcData[2]=0x23;rtcData[4]=0x31;rtcData[5]=0x12;
  assert(rtc(owner,0x68,3));assert(periodicMode==3&&ioMode[18]==7&&ioMode[19]==7);for(unsigned i=0;i<100;i++)tick(0xffffff00+i,false);assert(!xfer&&!rtcReads);
  run(0xffffff00+100,500);assert(rtcReads==1&&Wire.screen.substr(0,8)=="23:59:59");rtcData[0]=0;rtcData[1]=0;rtcData[2]=0;rtcData[4]=1;rtcData[5]=1;run(0xffffff00+1200,300);assert(rtcReads==2&&Wire.screen.substr(0,8)=="00:00:00");
  rtcOSF=true;run(0xffffff00+2200,300);assert(periodicReason==3&&!periodicMode&&!ioMode[18]&&!ioMode[19]);
 }
 reset();assert(!rtc(1,0x67,3));assert(!rtcReads&&!periodicMode);assert(rtc(1,0x68,3));rtcFail=true;run(0,500);assert(!periodicMode&&periodicReason==3&&rtcReads==1);
 puts("RTC autonomous exact source, nine roles, midnight/wrap, pointer-only read, OSF and failed read: PASS");
 puts("Periodic exact source: 9 role permutations, wrap, midnight, LCD PCF bytes & DDRAM model, idle, TTL, scope, I2C fail/timeout & stop PASS");
}
