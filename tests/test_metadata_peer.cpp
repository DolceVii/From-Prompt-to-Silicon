#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <vector>
#include <map>
#include <algorithm>
#include "../work/peer_common.inc"
#define NLP_COMPACT_USB 1
#define NLP_PEER_PIN 9
#define NLP_PEER_INTERVAL_MS 500
static uint8_t armGateway=1;
static bool metadataMode=true;
static void trackRequest(const Frame&){}
#define NLP_PEER_ID 1
#define NLP_PEER_MASK 12
namespace A{
#include "../work/peer_mock_metadata.inc"
}
#undef NLP_PEER_ID
#undef NLP_PEER_MASK
#define NLP_PEER_ID 2
#define NLP_PEER_MASK 10
namespace B{
#include "../work/peer_mock_metadata.inc"
}
#undef NLP_PEER_ID
#undef NLP_PEER_MASK
#define NLP_PEER_ID 3
#define NLP_PEER_MASK 6
namespace C{
#include "../work/peer_mock_metadata.inc"
}
static void reset_all(){
 nowMs=0;A::reset(100);B::reset(200);C::reset(300);
}
static void deliver(const Frame&f,bool drop3=false){
 assert(valid(f));A::receive(f);B::receive(f);if(!drop3)C::receive(f);
}
static bool pop_one(Frame&f,bool drop3=false){
 if(A::queueCount)f=A::pop();else if(B::queueCount)f=B::pop();else if(!drop3&&C::queueCount)f=C::pop();else return false;
 return true;
}
static void identity(uint8_t id,uint8_t val){
 uint8_t uid[8];memset(uid,val,8);
 A::peerObserveIdentity(id,uid);B::peerObserveIdentity(id,uid);C::peerObserveIdentity(id,uid);
}
static void all_six(){
 for(uint8_t gateway=1;gateway<=3;gateway++){
  armGateway=gateway;reset_all();identity(1,1);identity(2,2);identity(3,3);
  unsigned count[4][4]={};unsigned contended=0;
  for(nowMs=0;nowMs<=30000;nowMs+=25){
   A::peerTick(nowMs);B::peerTick(nowMs);C::peerTick(nowMs);
   if((!!A::queueCount+!!B::queueCount+!!C::queueCount)>1)contended++;
   Frame f;if(!pop_one(f))continue;
   assert(f.b[12]==255&&(f.b[11]==0||f.b[11]==2));
   if(f.b[3]==78&&f.b[11]==2){assert(read16(f.b+13)==1);count[read16(f.b+4)][read16(f.b)]++;}
   deliver(f);
  }
  for(uint8_t i=1;i<=3;i++)for(uint8_t j=1;j<=3;j++)if(i!=j){assert(count[i][j]>=4);printf("gateway=%u pair %u->%u status=%u\n",gateway,i,j,count[i][j]);}
  assert(A::samples+B::samples+C::samples==0);
  int32_t v=-1;assert(A::peerMap(2,v)&&(((v>>8)&255)==255)&&((v&15)==0)&&(v>>16)>=4);
  assert(A::peerMap(2,v,true)&&((v&0xffff)!=0));
  assert(A::peerMetaCount[2]==count[1][2]&&A::peerMetaCount[3]==count[1][3]);
  assert(B::peerMetaCount[1]==count[2][1]&&B::peerMetaCount[3]==count[2][3]);
  assert(C::peerMetaCount[1]==count[3][1]&&C::peerMetaCount[2]==count[3][2]);
  printf("contended model slots=%u GPIO samples=0\n",contended);
 }
}
static void reject_and_cleanup(){
 armGateway=1;reset_all();int32_t v=-1;
 // Legacy D9 sample requests and malformed metadata markers rejected.
 B::receive(req(1,2,1,100,0,9,0));
 B::receive(req(1,2,1,100,1,255,1));
 B::receive(req(1,2,1,100,2,9,1));
 assert(!B::queueCount&&!B::samples);
 Frame f=req(1,2,2,100,0,255,0);B::receive(f);Frame hello=B::pop();uint16_t tag=read16(hello.b+13);assert(tag);
 B::receive(f);assert(!memcmp(hello.b,B::pop().b,17));
 f=req(1,2,3,101,2,255,tag);B::receive(f);Frame r=B::pop();assert(read16(r.b+13)==1);
 B::receive(f);assert(!memcmp(r.b,B::pop().b,17));
 B::receive(req(1,2,4,99,0,255,0));assert(!B::queueCount);
 B::receive(req(1,2,4,101,2,255,tag));assert(!B::queueCount);
 B::receive(req(1,2,4,102,2,255,tag+1));assert(!B::queueCount);
 B::receive(req(1,2,4,102,2,255,tag));assert(B::queueCount);
 // Explicit policy release invalidates queued reply and resets metadata cache.
 assert(B::peerPolicy(1,0,0,0,v)&&v==0);
 assert(B::peerDiscard(B::frames[0],nowMs));B::pop();
 assert(B::peerMap(1,v)&&((v&255)==B::PEER_DISARMED<<4));
 B::receive(f);assert(!B::queueCount);
 assert(!B::peerPolicy(1,0,0,3,v));
 assert(B::peerPolicy(1,0,0,2,v)&&v==2&&B::samples==0);
}
static void partition_and_identity(){
 armGateway=1;reset_all();identity(1,1);identity(2,2);identity(3,3);
 bool timeout=false,online=false;
 for(nowMs=0;nowMs<35000;nowMs+=25){
  bool drop3=nowMs>=7000&&nowMs<15000;
  if(nowMs==7000){C::frames.clear();C::queueCount=0;}
  if(nowMs==15000){C::reset(300);identity(3,4);}
  A::peerTick(nowMs);B::peerTick(nowMs);if(!drop3)C::peerTick(nowMs);
  if((A::peerRecord[3]>>4)==A::PEER_TIMEOUT)timeout=true;
  if(nowMs>15000&&(A::peerRecord[3]>>4)==A::PEER_META_ONLINE)online=true;
  Frame f;if(pop_one(f,drop3)){if((read16(f.b+4)==3)&&drop3)continue;deliver(f,drop3);}
 }
 assert(timeout&&online);assert(A::samples+B::samples+C::samples==0);
 // Fresh direct identity change invalidates inbound/outbound/queued stale reply.
 B::peerIn[1].tag=55;B::peerIn[1].ticket=1000;B::peerFingerprint[1]=1;B::peerOut[1]=55;
 uint8_t uid[8];memset(uid,5,8);B::peerObserveIdentity(1,uid);
 assert(!B::peerOut[1]&&!B::peerIn[1].tag&&(B::peerRecord[1]>>4)==B::PEER_IDENTITY_CHANGED);
}
int main(){all_six();reject_and_cleanup();partition_and_identity();puts("metadata-only exact header: 6 directions x 3 gateways, replay/partition/identity/release; GPIO reads=0 PASS");}

