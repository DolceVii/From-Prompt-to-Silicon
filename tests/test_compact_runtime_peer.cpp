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
#define TEST_PIN NLP_PEER_PIN
#define NLP_PEER_INTERVAL_MS 500
static uint8_t armGateway=1;
static std::map<uint64_t,unsigned> queuedAt;
static unsigned helloAt[4][4];
static uint64_t key(uint16_t src,uint16_t dst,uint32_t ticket){return ((uint64_t)src<<48)|((uint64_t)dst<<32)|ticket;}
static void trackRequest(const Frame&f){queuedAt[key(read16(f.b),read16(f.b+4),read32(f.b+7))]=nowMs;if(f.b[11]==0)helloAt[read16(f.b)][read16(f.b+4)]=nowMs;}
#define NLP_PEER_ID 1
#define NLP_PEER_MASK 12
namespace A{
#include "../work/peer_mock.inc"
}
#undef NLP_PEER_ID
#undef NLP_PEER_MASK
#define NLP_PEER_ID 2
#define NLP_PEER_MASK 10
namespace B{
#include "../work/peer_mock.inc"
}
#undef NLP_PEER_ID
#undef NLP_PEER_MASK
#define NLP_PEER_ID 3
#define NLP_PEER_MASK 6
namespace C{
#include "../work/peer_mock.inc"
}
#undef NLP_PEER_ID
#undef NLP_PEER_MASK
static void deliver(const Frame&f){assert(valid(f));A::receive(f);B::receive(f);C::receive(f);}

static void quantiles(const char*label,std::vector<unsigned> vals){
 assert(!vals.empty());std::sort(vals.begin(),vals.end());
 printf("%s count=%zu median=%u p95=%u max=%u ms (model)\n",label,vals.size(),vals[vals.size()/2],vals[(95*vals.size()+99)/100-1],vals.back());
}
static void simulated_network(bool competing,uint8_t gateway=1){
 armGateway=gateway;
 nowMs=0;queuedAt.clear();memset(helloAt,0,sizeof(helloAt));
 A::reset(100);B::reset(200);C::reset(300);A::level=0;B::level=1;C::level=1;
 unsigned exchanges[4][4]={};unsigned collisions=0;
 std::vector<unsigned> hello,read,cold;
 for(nowMs=0;nowMs<=30000;nowMs+=25){
  A::peerTick(nowMs);if(competing){B::peerTick(nowMs);C::peerTick(nowMs);}
  if((!!A::queueCount+!!B::queueCount+!!C::queueCount)>1)collisions++;
  // One frame per model slot. Lower source ID wins; losers remain queued.
  Frame f;if(A::queueCount)f=A::pop();else if(B::queueCount)f=B::pop();else if(C::queueCount)f=C::pop();else continue;
  if(f.b[3]==78){
   unsigned src=read16(f.b+4),dst=read16(f.b);auto k=key(src,dst,read32(f.b+7));
   assert(queuedAt.count(k));unsigned ms=nowMs+25-queuedAt[k];queuedAt.erase(k);
   if(f.b[11]==0)hello.push_back(ms);
   else if(!f.b[13]){
    if(exchanges[src][dst]==0)cold.push_back(nowMs+25-helloAt[src][dst]);
    read.push_back(ms);exchanges[src][dst]++;
   }
  }
  deliver(f);
 }
 unsigned minimum=~0U,maximum=0,total=0;
 for(unsigned i=1;i<=3;i++)for(unsigned j=1;j<=3;j++)if(i!=j&&(competing||i==1)){
  assert(exchanges[i][j]>=4);minimum=std::min(minimum,exchanges[i][j]);maximum=std::max(maximum,exchanges[i][j]);total+=exchanges[i][j];
  printf("pair %u->%u READ completions=%u\n",i,j,exchanges[i][j]);
 }
 assert(total==A::samples+B::samples+C::samples);
 printf("%s model, gateway setup ID=%u: competing slots=%u pair min/max=%u/%u samples=%u/%u/%u\n",competing?"Contended":"Idle",gateway,collisions,minimum,maximum,A::samples,B::samples,C::samples);
 unsigned before=A::samples+B::samples+C::samples;int32_t v=-1;assert(A::peerMap(2,v)&&B::peerMap(3,v)&&C::peerMap(1,v));assert(before==A::samples+B::samples+C::samples);
 quantiles("HELLO",hello);quantiles("READ steady",read);quantiles("Cold HELLO+first READ",cold);
}
static void rejection_and_replay(){
 nowMs=0;B::reset(200);B::level=1;Frame f=req(1,2,1,100,0,TEST_PIN,0);
 B::receive(f);Frame result=B::pop();uint16_t token=read16(result.b+13);assert(token&&B::samples==0);
 B::receive(f);assert(!memcmp(B::pop().b,result.b,17));
 f=req(1,2,2,101,1,TEST_PIN,token);B::receive(f);result=B::pop();assert(result.b[13]==0&&result.b[14]==1&&B::samples==1);
 B::level=0;B::ioMode[TEST_PIN]=B::OUT;B::receive(f);assert(!memcmp(B::pop().b,result.b,17)&&B::samples==1);
 // Same ticket, altered seq/op and older read cannot sample/reply.
 B::receive(req(1,2,3,101,1,TEST_PIN,token));assert(!B::queueCount);
 B::receive(req(1,2,2,101,0,TEST_PIN,0));assert(!B::queueCount);
 B::receive(req(1,2,2,100,1,TEST_PIN,token));assert(!B::queueCount);
 B::receive(req(1,2,2,102,1,TEST_PIN,token));result=B::pop();assert(result.b[13]==1&&!result.b[14]&&B::samples==1);
 B::ioMode[TEST_PIN]=B::PULLUP;B::receive(req(1,2,3,103,1,TEST_PIN,token));result=B::pop();assert(!result.b[13]&&!result.b[14]&&B::samples==2);
 // Wrong tag, pin, source/dest, malformed op, CRC or no HELLO from node3.
 B::receive(req(1,2,4,104,1,TEST_PIN,token+1));B::receive(req(1,2,4,104,1,3,token));B::receive(req(4,2,4,104,1,TEST_PIN,token));
 B::receive(req(1,3,4,104,1,TEST_PIN,token));B::receive(req(1,2,4,104,3,TEST_PIN,token));B::receive(req(3,2,4,104,1,TEST_PIN,token));
 f=req(1,2,4,104,1,TEST_PIN,token);f.b[14]^=1;B::receive(f);assert(!B::queueCount&&B::samples==2);
 // Fresh HELLO resets session, prior tag invalid.
 B::receive(req(1,2,5,50,0,TEST_PIN,0));uint16_t newTag=read16(B::pop().b+13);assert(newTag!=token);
 B::receive(req(1,2,4,104,1,TEST_PIN,token));assert(!B::queueCount&&B::samples==2);
 B::ibPhase=1;B::ioUntil=1000;B::receive(req(1,2,6,51,1,TEST_PIN,newTag));assert(!B::queueCount&&B::samples==2);
 B::ibPhase=0;B::challengeSource=1;B::challengeDeadline=1000;B::receive(req(1,2,6,51,1,TEST_PIN,newTag));assert(!B::queueCount&&B::samples==2);
 B::challengeSource=0;B::receive(req(1,2,6,51,1,TEST_PIN,newTag));B::pop();assert(B::samples==3);
 B::config.id=4;B::receive(req(1,2,7,52,1,TEST_PIN,newTag));assert(!B::queueCount&&B::samples==3);
}

static void malformed_fuzz(){
 nowMs=0;B::reset(999);B::receive(req(1,2,1,100,0,TEST_PIN,0));uint16_t tag=read16(B::pop().b+13);
 for(unsigned i=0;i<65536;i++)if(i!=tag){B::receive(req(1,2,2,101,1,TEST_PIN,i));assert(!B::queueCount&&B::samples==0);}
 for(unsigned i=0;i<256;i++){
  if(i!=TEST_PIN){B::receive(req(1,2,2,101,1,i,tag));assert(!B::queueCount&&B::samples==0);}
  if(i>1){B::receive(req(1,2,2,101,i,2,tag));assert(!B::queueCount&&B::samples==0);}
 }
 for(unsigned i=0;i<=65535;i++)if(i!=1&&i!=3){B::receive(req(i,2,2,101,1,TEST_PIN,tag));assert(!B::queueCount&&B::samples==0);}
 B::receive(req(1,2,2,101,1,TEST_PIN,tag));B::pop();assert(B::samples==1);
 puts("Malformed peer sweeps: 65535 bad tags, 65534 disallowed source IDs, 255 pins, 254 opcodes PASS");
}

static void correlation_timeouts(){
 nowMs=0;A::reset(100);nowMs=3000;A::peerTick(nowMs);Frame f=A::pop();
 assert(f.b[3]==77&&read16(f.b+4)==2&&f.b[11]==0&&A::peerAwait==2);
 uint32_t ticket=read32(f.b+7);uint8_t seq=f.b[6];
 A::receive(req(3,1,seq,ticket,0,TEST_PIN,123,78));A::receive(req(2,1,seq+1,ticket,0,TEST_PIN,123,78));
 A::receive(req(2,1,seq,ticket+1,0,TEST_PIN,123,78));A::receive(req(2,1,seq,ticket,1,TEST_PIN,123,78));A::receive(req(2,1,seq,ticket,0,3,123,78));
 A::receive(req(2,1,seq,ticket,0,TEST_PIN,0,78));assert(A::peerAwait==2&&A::peerOut[2]==0);
 A::receive(req(2,1,seq,ticket,0,TEST_PIN,123,78));assert(!A::peerAwait&&A::peerOut[2]==123);
 nowMs=3025;A::peerTick(nowMs);f=A::frames[0];assert(f.b[11]==1&&read16(f.b+4)==2&&read16(f.b+13)==123);
 nowMs=6100;A::peerTick(nowMs);assert(A::peerRecord[2]==A::PEER_TIMEOUT<<4&&A::peerOut[2]==0&&A::peerDiscard(f,nowMs));A::pop();
 A::receive(req(2,1,f.b[6],read32(f.b+7),1,TEST_PIN,1,78));assert(A::peerRecord[2]==A::PEER_TIMEOUT<<4);
}
static void policy_gate(){
 nowMs=0;B::reset(999);int32_t v=-1;
 assert(!B::peerPolicy(4,0,0,0,v)&&B::peerArmed);
 assert(!B::peerPolicy(1,1,0,0,v)&&B::peerArmed);
 assert(B::peerPolicy(1,0,0,0,v)&&!B::peerArmed&&v==0);
 assert(B::peerMap(1,v)&&v==((TEST_PIN<<8)|(B::PEER_DISARMED<<4)));
 nowMs=5000;B::peerTick(nowMs);B::receive(req(1,2,1,100,0,TEST_PIN,0));assert(!B::queueCount&&!B::samples);
 assert(!B::peerPolicy(4,0,0,1,v)&&!B::peerArmed);
 assert(B::peerPolicy(3,0,0,1,v)&&B::peerArmed);
 B::peerReset();assert(!B::peerArmed);
}

static void disappear_rejoin(){
 nowMs=0;A::reset(100);B::reset(200);C::reset(300);
 bool sawTimeout=false,sawResetTimeout=false;unsigned beforeLost=0,beforeReset=0;uint16_t initialTag=0;
 for(nowMs=0;nowMs<=24000;nowMs+=25){
   if(nowMs==5000){beforeLost=B::samples;initialTag=A::peerOut[2];assert(beforeLost>0&&initialTag);}
   if(nowMs==15000){assert(B::samples>beforeLost&&A::peerOut[2]&&A::peerOut[2]!=initialTag);beforeReset=B::samples;B::peerReset();assert(!B::peerArmed);}
   if(nowMs==20500){assert(B::samples==beforeReset);int32_t v=-1;assert(B::peerPolicy(3,0,0,1,v)&&B::peerArmed);}
   A::peerTick(nowMs);
   Frame f;if(A::queueCount)f=A::pop();else if(B::queueCount)f=B::pop();else if(C::queueCount)f=C::pop();else {
      if(nowMs>=5000&&nowMs<10500&&A::peerRecord[2]==A::PEER_TIMEOUT<<4)sawTimeout=true;
      if(nowMs>=15000&&nowMs<20500&&A::peerRecord[2]==A::PEER_TIMEOUT<<4)sawResetTimeout=true;
      continue;
   }
   if(nowMs>=5000&&nowMs<10500){if(read16(f.b+4)!=2)deliver(f);assert(B::samples==beforeLost);}
   else deliver(f);
 }
 assert(sawTimeout&&sawResetTimeout&&B::samples>beforeReset);
 puts("Disappear/reappear: timeout, no samples during outage, fresh HELLO session recovered; reboot disarms until explicit role-authorized policy");
}

static void identity_directory(){
 nowMs=0;A::reset(100);uint8_t uid[8]={0,1,2,3,4,5,6,7},changed[8]={0,1,2,3,4,5,6,8};
 uint16_t fp=crc16(uid,8),newfp=crc16(changed,8);assert(fp&&newfp&&fp!=newfp);
 int32_t v=-1;assert(!A::peerMap(2,v,true));
 A::peerObserveIdentity(4,uid);assert(!A::queueCount&&!A::samples);
 A::peerObserveIdentity(2,uid);assert(A::peerMap(2,v,true)&&v==fp&&!A::queueCount&&!A::samples);
 A::peerIn[2].tag=321;A::peerOut[2]=123;A::peerRecord[2]=(A::PEER_SAMPLE<<4)|1;A::peerAwait=2;
 A::peerObserveIdentity(2,uid);assert(A::peerIn[2].tag==321&&A::peerOut[2]==123&&A::peerAwait==2);
 assert(A::peerMap(2,v,true)&&v==(fp|0x10000UL));
 A::peerObserveIdentity(2,changed);
 assert(!A::peerIn[2].tag&&!A::peerOut[2]&&!A::peerAwait&&A::peerRecord[2]==A::PEER_IDENTITY_CHANGED<<4);
 assert(A::peerMap(2,v,true)&&v==newfp&&!A::queueCount&&!A::samples);
 // No new traffic forwarded and old session cannot sample after changed identity.
 A::receive(req(2,1,7,500,1,TEST_PIN,321));assert(!A::queueCount&&!A::samples);
 A::peerAwait=2;A::peerOut[2]=123;A::peerNextAt=100;nowMs=101;A::peerTick(nowMs);
 assert(!A::peerOut[2]&&!A::peerFingerprint[2]&&!A::peerMap(2,v,true)&&!A::samples);
 A::peerObserveIdentity(2,uid);A::peerReset();assert(!A::peerMap(2,v,true));
 puts("Passive directory: same claim retained; differing fingerprint invalidates exact peer session/cache; timeout/reset erase hint; no gossip forwarding");
}

static void role_from_runtime_identity(){
 nowMs=0;A::reset(100);A::peerReset();A::config.id=2;A::joined=true;int32_t v=-1;
 assert(A::peerRole()&&!A::peerAllowed(2)&&A::peerAllowed(1)&&A::peerAllowed(3));
 assert(A::peerPolicy(3,0,0,1,v)&&A::peerArmed);
 A::peerReset();A::config.id=3;assert(!A::peerArmed&&A::peerRole());
 assert(A::peerAllowed(1)&&A::peerAllowed(2)&&!A::peerAllowed(3));
 assert(A::peerPolicy(1,0,0,1,v)&&A::peerArmed);
 A::peerReset();A::config.id=4;assert(!A::peerRole()&&!A::peerEnabled()&&!A::peerPolicy(1,0,0,1,v));
 puts("Same dynamic compact role code follows runtime joined ID; outside 1..3 peer disabled");
}
int main(){simulated_network(false);for(uint8_t gateway=1;gateway<=3;gateway++)simulated_network(true,gateway);armGateway=1;rejection_and_replay();correlation_timeouts();malformed_fuzz();policy_gate();disappear_rejoin();identity_directory();role_from_runtime_identity();puts("Exact peer source checks PASS");}
