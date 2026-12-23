#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include <vector>
#include <string>
struct Frame{uint8_t b[17];};
enum{VERSION=2,ANY=0,NONE=0,NO_UNIT=0,INTEGER=2,DESC0=56,DESC_END=68};
#define NLP_AGENT 1
#define NLP_RAW 1
#define NLP_ENABLE_DS18B20 0
#define NLP_ENABLE_TMP102 0
#define NLP_MCU 2
#define NLP_PHY_DIV 8
static uint16_t wireid=3;static uint64_t nodeUid=1;static uint16_t wireId(){return wireid;}
static void write16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void write32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static void write64(uint8_t*p,uint64_t v){for(int i=7;i>=0;i--){p[i]=v;v>>=8;}}
static uint16_t crc16(const uint8_t*p,uint8_t n){uint16_t c=0xffff;while(n--){uint8_t x=(c>>8)^*p++;x^=x>>4;c=(c<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x;}return c;}
struct Capability{char name[17];char unit[5];uint8_t driver,pin;};
static const Capability ioCapability={{'I','O',0},{'R','A','W',0},8,0};
static uint8_t typeOf(uint8_t){return 0;}static uint8_t accessOf(uint8_t){return 0;}
#define MOCK_STATE struct {uint8_t count=0;Capability cap[4];} config;uint8_t annIndex=0,annPart=0,annSeq=0,queueCount=0;uint16_t annTarget=0;bool pending=false;std::vector<Frame> frames;static bool queueFrame(const Frame&f){frames.push_back(f);return true;}
namespace old {
MOCK_STATE
#include "../work/old_wire.inc"
}
namespace fresh {
MOCK_STATE
#include "../work/new_wire.inc"
}
struct {std::string value;void write(uint8_t c){value.push_back((char)c);}} Serial;
#include "../work/printhex_exact.inc"
static void same(Frame x,Frame y){assert(!memcmp(x.b,y.b,17));}
int main(){
 uint32_t seed=1234;for(unsigned i=0;i<50000;i++){
  seed=seed*1664525UL+1013904223UL;uint32_t x=seed;seed=seed*1664525UL+1013904223UL;uint32_t y=seed;wireid=x;
  same(old::makeFrame(x,y,x>>8,y>>8,x>>16,y>>16,x>>24,y),fresh::makeFrame(x,y,x>>8,y>>8,x>>16,y>>16,x>>24,y));
  same(old::semanticFrame(x,y,x>>8,x,y),fresh::semanticFrame(x,y,x>>8,x,y));
  nodeUid=((uint64_t)x<<32)|y;same(old::identityFrame(x,y),fresh::identityFrame(x,y));
 }
 for(unsigned dst: {0,2}){
  old::frames.clear();fresh::frames.clear();old::annIndex=fresh::annIndex=0;old::annPart=fresh::annPart=0;old::annSeq=fresh::annSeq=8;old::annTarget=fresh::annTarget=dst;
  for(unsigned i=0;i<10;i++){old::serviceAnnouncement();fresh::serviceAnnouncement();}
  assert(old::frames.size()==fresh::frames.size());assert(old::frames.size()==(dst?7:6));
  for(unsigned i=0;i<old::frames.size();i++)same(old::frames[i],fresh::frames[i]);
 }
 for(unsigned id=1;id<=65533;id++)for(unsigned seq=0;seq<256;seq++){
  for(unsigned m:{11,41})assert((id*17UL+seq*13UL)%m==((uint16_t)(id%m)*17U+(uint16_t)seq*13U)%m);
  assert((id*7UL+seq)%47==((id%47U)*7U+seq)%47U);
 }
 const char h[]="0123456789ABCDEF";uint8_t vals[256];for(unsigned i=0;i<256;i++)vals[i]=i;
 printHex(vals,255);printHex(vals+255,1);assert(Serial.value.size()==512);
 for(unsigned i=0;i<256;i++)assert(Serial.value[2*i]==h[i>>4]&&Serial.value[2*i+1]==h[i&15]);
 puts("Wire equivalent 50000 random frame/semantic/UID triples; both descriptor modes exact; all 50329344 backoff residues; 256 hex bytes PASS");
}
