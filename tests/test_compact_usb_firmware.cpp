#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include <vector>
#include <deque>
#include <string>
struct Frame{uint8_t b[17];};
enum {VERSION=2,FW_ENTER=30,FW_FINISH=37,FW_ENTER_LO=42,FW_ENTER_HI=43,FW_BURST=44,FW_QUERY=45,DISCOVER=1,DESCRIBE=67,S_GET=50,S_SET=51,IDENTIFY=22};
#define NLP_MCU 2
#define NLP_PHY_DIV 8
#define F(s) s
static unsigned nowMs=0;static uint32_t millis(){return nowMs;}static bool due(uint32_t n,uint32_t t){return int32_t(n-t)>=0;}
static bool usbSession=false,joined=true,pending=false,ownMatched=false,identifying=false,identifyState=false;
static uint8_t attempts=0,queueCount=0;static uint32_t dueAt=0,identifyNext=0,identifyUntil=0;
static uint64_t nodeUid=0x123456789abcdef0ULL;static struct{uint16_t id=1;}config;
static Frame pendingFrame;
enum {BOOT_PRESENT_ADDR=3,BOOT_PRESENT=0xa5};
static struct{uint8_t read(uint8_t p){assert(p==BOOT_PRESENT_ADDR);return BOOT_PRESENT;}}EEPROM;
static uint16_t read16(const uint8_t*p){return (uint16_t(p[0])<<8)|p[1];}
static uint32_t read32(const uint8_t*p){return (uint32_t(p[0])<<24)|(uint32_t(p[1])<<16)|(uint32_t(p[2])<<8)|p[3];}
static void write16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void write32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static void write64(uint8_t*p,uint64_t v){for(int i=7;i>=0;i--){p[i]=v;v>>=8;}}
static uint16_t crc16(const uint8_t*p,uint8_t n){uint16_t c=0xffff;while(n--){uint8_t x=(c>>8)^*p++;x^=x>>4;c=(c<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x;}return c;}
static void seal(Frame&f){write16(f.b+15,crc16(f.b,15));}
static bool permanentId(uint32_t i){return i>=1&&i<=65533;}
static Frame req(uint8_t k,uint16_t s,uint16_t d,uint8_t seq,uint32_t a=0,uint32_t b=0){Frame f={};write16(f.b,s);f.b[2]=2;f.b[3]=k;write16(f.b+4,d);f.b[6]=seq;write32(f.b+7,a);write32(f.b+11,b);seal(f);return f;}
static Frame frameHeader(uint8_t k,uint16_t d,uint8_t seq){return req(k,config.id,d,seq);}
struct SerialMock{
 std::deque<uint8_t> in;std::vector<uint8_t> out;std::vector<std::string> warnings;
 int available(){return (int)in.size();}int read(){assert(in.size());int b=in.front();in.pop_front();return b;}
 void write(uint8_t b){out.push_back(b);}void write(const uint8_t*p,unsigned n){out.insert(out.end(),p,p+n);}
 void println(const char*s){warnings.emplace_back(s);}
}Serial;
std::vector<Frame> queueFrames,localBatch,localSemantic;bool queueFail=false;unsigned regens=0,joins=0;
static void usbWrite(const Frame&f);
static bool queueFrame(const Frame&f){if(queueFail)return false;queueFrames.push_back(f);queueCount++;return true;}
static bool ibRequest(uint8_t k){return k==69||k==70||k==71||k==72||k==74||k==76;}
static void ibDispatch(const Frame&f,bool local){assert(local);localBatch.push_back(f);usbWrite(req(73,config.id,config.id,f.b[6],read32(f.b+7),0x09040001));}
static bool executeLocal(const Frame&f,bool local){assert(local);if(read32(f.b+7)!=0x61e8fcb1)return false;localSemantic.push_back(f);usbWrite(req(53,config.id,config.id,f.b[6],read32(f.b+7),0x900));return true;}
static void startJoin(uint16_t n){joins++;config.id=n;joined=false;usbSession=false;}
static void renewUID(){regens++;joined=false;usbSession=false;}
#if NLP_HELPER
#define HELP_REQUEST 79
static uint8_t helperOwner=0;static unsigned erasures=0;
static bool helperGrant(uint16_t n){if(n==config.id||n>3)return false;helperOwner=n;return true;}
static bool helperForward(Frame f){if(read16(f.b+4)==config.id||read16(f.b+13))return false;return queueFrame(f);}
static void helperErase(){erasures++;}
#endif
#include "../NLP_BUS_v041/NLP_CompactUSB.h"
static void feed(const Frame&f){Serial.in.push_back(0xA5);Serial.in.push_back(0x5A);for(auto b:f.b)Serial.in.push_back(b);while(Serial.available())serialService();}
static std::vector<Frame> output(){
 assert(Serial.out.size()%19==0);std::vector<Frame> result;
 for(unsigned i=0;i<Serial.out.size();i+=19){assert(Serial.out[i]==0xa5&&Serial.out[i+1]==0x5a);Frame f;memcpy(f.b,&Serial.out[i+2],17);assert(read16(f.b+15)==crc16(f.b,15));result.push_back(f);}
 Serial.out.clear();return result;
}
static void ack(const Frame&orig,uint8_t status){auto x=output();assert(x.size()==1);auto r=x[0];assert(r.b[3]==USB_ACK&&r.b[6]==orig.b[6]&&r.b[7]==orig.b[3]&&r.b[8]==status&&read16(r.b+9)==read16(orig.b+4)&&read16(r.b+11)==read16(orig.b+15));}
static void clear(){queueFrames.clear();queueCount=0;pending=false;}
static void hello(uint16_t id){
 config.id=id;joined=true;usbSession=false;
 feed(req(USB_HELLO,0,0,12));auto x=output();assert(x.size()==2&&x[0].b[3]==USB_IDENTITY&&x[1].b[3]==USB_INFO&&read16(x[0].b)==id&&read16(x[1].b)==id&&read32(x[1].b+7)==(NLP_HELPER?0x1fffff:0xfffff)&&x[1].b[13]==2&&x[1].b[14]==8);
}
int main(){
 const char*old="DISCOVER\n";for(;*old;old++){Serial.in.push_back(*old);serialService();}
 assert(!usbSession&&queueFrames.empty()&&Serial.warnings.size()==1);
 feed(req(USB_HELLO,1,0,1));feed(req(USB_HELLO,0,0,2,1));assert(!usbSession&&output().empty());
 Frame bad=req(USB_HELLO,0,0,2);bad.b[7]^=1;feed(bad);assert(!usbSession&&!output().size());
 for(uint16_t id=1;id<=3;id++){
   hello(id);uint16_t other=id%3+1;
#if NLP_HELPER
   Frame g0=req(USB_CONTROL,id,id,1,0x05000000,other);feed(g0);auto z=output();assert(z.size()==1&&z[0].b[3]==USB_CONTROL_RESULT&&z[0].b[8]==other&&helperOwner==other);
   g0=req(USB_CONTROL,id,id,2,0x05000000,id);feed(g0);ack(g0,USB_INVALID);
   g0=req(USB_CONTROL,id,other,3,0x05000000,id);feed(g0);ack(g0,USB_INVALID);
   g0=req(HELP_REQUEST,id,other,4,1,0x40000000);feed(g0);ack(g0,USB_QUEUED);clear();
   g0=req(HELP_REQUEST,id,id,4,1,0x40000000);feed(g0);ack(g0,USB_INVALID);
#endif
   Frame f=req(72,id,id,4,123,0x010b0400);feed(f);auto out=output();assert(out.size()==2&&out[0].b[3]==73&&out[1].b[3]==USB_ACK&&out[1].b[8]==USB_TX_OK);
   f=req(72,id,other,5,123,0x010b0400);feed(f);ack(f,USB_QUEUED);assert(!memcmp(queueFrames.back().b,f.b,17));clear();
   f=req(FW_ENTER,id,other,6,0x01020304,0x05060708);feed(f);ack(f,USB_QUEUED);assert(!memcmp(queueFrames.back().b,f.b,17));clear();
   f=req(S_SET,id,id,7,0x61e8fcb1,0x01040000);feed(f);out=output();assert(out.size()==1&&out[0].b[3]==53);
   f=req(S_GET,id,other,8,0x61e8fcb1);feed(f);assert(output().empty()&&pending&&!memcmp(pendingFrame.b,f.b,17));
   Frame g=req(S_SET,id,id,9,0x61e8fcb1,0x01040000);feed(g);ack(g,USB_BUSY);clear();
   unsigned batch=localBatch.size(),sem=localSemantic.size();
   for(uint8_t kind:{uint8_t(77),uint8_t(78),uint8_t(73),uint8_t(USB_HELLO)}){
      f=req(kind,id,other,9);feed(f);ack(f,USB_INVALID);assert(queueFrames.empty());
   }
   f=req(FW_ENTER,id,id,10);feed(f);ack(f,USB_INVALID);
   f=req(S_SET,id,0,10,0x61e8fcb1,0x01040000);feed(f);ack(f,USB_INVALID);
   f=req(72,other,id,10);feed(f);ack(f,USB_INVALID);
   f=req(USB_CONTROL,id,other,10,0x02000000,3);feed(f);ack(f,USB_INVALID);
   f=req(USB_CONTROL,id,id,10,0x02010000,3);feed(f);ack(f,USB_INVALID);
   assert(localBatch.size()==batch&&localSemantic.size()==sem&&queueFrames.empty());
   queueFail=true;f=req(72,id,other,11);feed(f);ack(f,USB_BUSY);queueFail=false;
   f=req(USB_CONTROL,id,id,12,0x01000000);feed(f);out=output();assert(out.size()==1&&out[0].b[3]==USB_CONTROL_RESULT&&out[0].b[8]==1);
 }
 // Partial envelope timed out; malformed/corrupt bytes cannot act, next valid sync works.
 Serial.in.push_back(0xA5);Serial.in.push_back(0x5A);Serial.in.push_back(1);while(Serial.available())serialService();
 nowMs+=101;serialService();hello(3);
 auto f=req(USB_CONTROL,3,3,17,0x02000000,2);feed(f);assert(joins==1&&config.id==2&&!usbSession&&!joined);
 assert(output().size()==1);hello(2);f=req(USB_CONTROL,2,2,18,0x03000000);feed(f);assert(regens==1&&!usbSession);
 puts("Compact USB exact parser: 3 gateway identities, malformed/legacy rejection, local typed IO, queue, exact ACK, remote FW bytes and explicit root controls PASS");
}
