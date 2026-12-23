#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include <vector>
#include <deque>
#include <string>
struct Frame{uint8_t b[17];};
enum {VERSION=2,FW_ENTER=30,FW_FINISH=37,FW_ENTER_LO=42,FW_ENTER_HI=43,FW_BURST=44,FW_QUERY=45,DISCOVER=1,DESCRIBE=67,S_GET=50,S_SET=51,IDENTIFY=22};
static uint8_t fixtureMcu=2;
#define NLP_MCU fixtureMcu
#define NLP_PHY_DIV 8
#define NLP_HELPER 0
#define F(s) s
static unsigned nowMs=0;static uint32_t millis(){return nowMs;}static bool due(uint32_t n,uint32_t t){return int32_t(n-t)>=0;}
static bool usbSession=false,joined=true,pending=false,ownMatched=false,identifying=false,identifyState=false;
static uint8_t attempts=0,queueCount=0;static uint32_t dueAt=0,identifyNext=0,identifyUntil=0;
static uint64_t nodeUid=1;static struct{uint16_t id=1;}config;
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
static Frame frameHeader(uint8_t k,uint16_t d,uint8_t seq){Frame f={};write16(f.b,config.id);f.b[2]=2;f.b[3]=k;write16(f.b+4,d);f.b[6]=seq;return f;}
struct SerialMock{
 std::deque<uint8_t> in,out;std::vector<std::string> warnings;
 int available(){return (int)in.size();}int read(){assert(in.size());int b=in.front();in.pop_front();return b;}
 void write(uint8_t b){out.push_back(b);}void write(const uint8_t*p,unsigned n){out.insert(out.end(),p,p+n);}
 void println(const char*s){warnings.emplace_back(s);}
}Serial;
struct Event{Frame f;uint8_t kind;}; // 1 queued, 2 local batch, 3 local semantic, 4 remote semantic
std::deque<Event> events;bool pendingEmitted=false;
static void usbWrite(const Frame&f);
static bool queueFrame(const Frame&f){if(queueCount>=8)return false;events.push_back({f,1});queueCount++;return true;}
static bool ibRequest(uint8_t k){return k==69||k==70||k==71||k==72||k==74||k==76;}
static void ibDispatch(const Frame&f,bool local){assert(local);events.push_back({f,2});}
static bool executeLocal(const Frame&f,bool local){assert(local);if(read32(f.b+7)!=0x61e8fcb1)return false;events.push_back({f,3});return true;}
static void startJoin(uint16_t n){config.id=n;joined=false;usbSession=false;}
static void renewUID(){joined=false;usbSession=false;}
#include "../NLP_BUS_v041/NLP_CompactUSB.h"
extern "C" {
__declspec(dllexport) void fixture_reset(uint16_t id,uint8_t mcu){config.id=id;fixtureMcu=mcu;nodeUid=id;nowMs=0;usbSession=false;joined=true;pending=false;ownMatched=false;pendingEmitted=false;queueCount=0;events.clear();Serial.in.clear();Serial.out.clear();Serial.warnings.clear();usbCount=0;usbWarned=false;}
__declspec(dllexport) void fixture_feed(const uint8_t *p,uint16_t n){for(uint16_t i=0;i<n;i++)Serial.in.push_back(p[i]);while(Serial.available())serialService();if(pending&&!pendingEmitted){events.push_back({pendingFrame,4});pendingEmitted=true;}}
__declspec(dllexport) uint16_t fixture_available(){return (uint16_t)Serial.out.size();}
__declspec(dllexport) uint16_t fixture_read(uint8_t*p,uint16_t n){uint16_t i=0;while(i<n&&!Serial.out.empty()){p[i++]=Serial.out.front();Serial.out.pop_front();}return i;}
__declspec(dllexport) uint8_t fixture_event(uint8_t*p){if(events.empty())return 0;Event e=events.front();events.pop_front();memcpy(p,e.f.b,17);if(e.kind==1){queueCount--;if(ibRequest(e.f.b[3])||usbFW(e.f.b[3]))usbAck(e.f,USB_TX_OK);}return e.kind;}
__declspec(dllexport) void fixture_response(const uint8_t*p){Frame f;memcpy(f.b,p,17);if(f.b[2]!=VERSION||read16(f.b+15)!=crc16(f.b,15))return;usbWrite(f);if(pendingEmitted&&f.b[3]>=52&&f.b[3]<=55){pending=false;pendingEmitted=false;}}
__declspec(dllexport) void fixture_advance(uint32_t ms){nowMs+=ms;serialService();}
__declspec(dllexport) uint16_t fixture_warnings(){return (uint16_t)Serial.warnings.size();}
}
