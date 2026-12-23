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
#ifndef NLP_MCU
#define NLP_MCU 2
#endif
#define NLP_PHY_DIV 8
#define F(s) s
static uint16_t wireid=3;static uint64_t nodeUid=1;static uint16_t wireId(){return wireid;}
static void write16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void write32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static void write64(uint8_t*p,uint64_t v){for(int i=7;i>=0;i--){p[i]=v;v>>=8;}}
static uint16_t read16(const uint8_t*p){return (uint16_t(p[0])<<8)|p[1];}
static uint32_t read32(const uint8_t*p){return (uint32_t(p[0])<<24)|(uint32_t(p[1])<<16)|(uint32_t(p[2])<<8)|p[3];}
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
namespace receiver {
struct{uint16_t id=1;} config;
struct MockSerial{unsigned errors=0;void print(const char*){errors++;}void println(uint16_t){errors++;}} Serial;
static unsigned count=0;static uint16_t actualNode=0;static Capability actual={};static uint8_t dtype=0,daccess=0;
static void printCapability(uint16_t node,const Capability&c,uint8_t t,uint8_t a){count++;actualNode=node;actual=c;dtype=t;daccess=a;}
#include "../work/v17_descriptor_validate.inc"
#include "../work/v17_receive_desc.inc"
}
int main(){
 for(uint16_t bridge=1;bridge<=3;bridge++)for(uint16_t target=1;target<=3;target++)if(bridge!=target){
  wireid=target;old::frames.clear();fresh::frames.clear();old::annIndex=fresh::annIndex=0;old::annPart=fresh::annPart=0;old::annSeq=fresh::annSeq=123;old::annTarget=fresh::annTarget=bridge;
  memset(receiver::desc,0,sizeof receiver::desc);receiver::descNext=0;receiver::config.id=bridge;receiver::count=0;receiver::Serial.errors=0;
  for(unsigned i=0;i<10;i++){old::serviceAnnouncement();fresh::serviceAnnouncement();}
  assert(old::frames.size()==7&&fresh::frames.size()==7);
  for(unsigned i=0;i<7;i++){const Frame& f=fresh::frames[i];assert(!memcmp(f.b,old::frames[i].b,17)&&read16(f.b+15)==crc16(f.b,15));if(i<6)receiver::receiveDescription(f);else assert(f.b[3]==68&&f.b[11]==1&&f.b[12]==0&&f.b[13]==NLP_MCU&&f.b[14]==8);}
  assert(receiver::count==1&&!receiver::Serial.errors&&receiver::actualNode==target);
  assert(!strcmp(receiver::actual.name,"IO")&&!strcmp(receiver::actual.unit,"RAW")&&receiver::actual.driver==8&&receiver::actual.pin==0&&receiver::dtype==2&&receiver::daccess==3);
 }
 printf("Actual v17 decoder accepts byte-identical v27 descriptors: all 6 directed pairs, MCU=%u, PHY=8k PASS\n",NLP_MCU);
}
