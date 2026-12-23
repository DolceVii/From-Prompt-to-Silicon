#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include <vector>
#include "../work/peer_common.inc"
struct{uint16_t id;}config;
struct{uint16_t tag;}peerIn[4];uint16_t peerOut[4];
bool identifying=false,pending=false,blocked=false,armed=true,joined=true;uint8_t queueCount=0;const uint8_t QUEUE_SIZE=8;
std::vector<Frame> q;
static bool peerAllowed(uint16_t p){return p>=1&&p<=3&&p!=config.id;}
static bool peerRole(){return joined&&config.id>=1&&config.id<=3;}
static bool peerEnabled(){return armed&&peerRole();}
static bool peerBlocked(uint32_t){return blocked;}
static Frame frameHeader(uint8_t kind,uint16_t dst,uint8_t seq){return req(config.id,dst,seq,0,0,0,0,kind);}
static bool queueFrame(const Frame& f){if(queueCount>=QUEUE_SIZE)return false;q.push_back(f);queueCount++;return true;}
#include "../NLP_BUS_v041/NLP_Helper.h"
static Frame pop(){assert(queueCount&&q.size());Frame f=q.front();q.erase(q.begin());queueCount--;return f;}
static void send(uint16_t src,uint32_t t,uint8_t op,uint8_t arg,uint16_t tag=77,uint8_t seq=1){helperDispatch(req(src,config.id,seq,t,op,arg,tag,HELP_REQUEST));}
static void zero(){for(uint8_t b:helperArena)assert(!b);}
int main(){
 for(uint8_t target=1;target<=3;target++)for(uint8_t owner=1;owner<=3;owner++)if(owner!=target){
  config.id=target;nowMs=0;helperReset();zero();send(owner,1,64,0);assert(!queueCount);assert(!helperGrant(target)&&!helperGrant(4));assert(helperGrant(owner));assert(!peerIn[owner].tag);peerIn[owner].tag=77;
  send(owner,1,64,1);send(owner,1,64,0,76);send(4,1,64,0);assert(!queueCount);send(owner,1,64,0);Frame begun=pop();assert(helperActive&&!read16(begun.b+13));send(owner,1,64,0);assert(!memcmp(pop().b,begun.b,17));
  send(owner,2,0,255);Frame w=pop();assert(helperArena[0]==255);send(owner,2,0,254);send(owner,2,0,255,77,2);assert(!queueCount&&helperArena[0]==255);send(owner,2,0,255);assert(!memcmp(pop().b,w.b,17));
  for(uint8_t i=1;i<64;i++){send(owner,2+i,i,255);pop();}send(owner,66,65,0);Frame sum=pop();assert(read16(sum.b+13)==16320);send(owner,66,65,0);assert(!memcmp(sum.b,pop().b,17));
  send(owner,67,67,0);send(owner,67,65,1);send(owner,65,0,0);assert(!queueCount);send(owner,67,66,0);Frame released=pop();zero();assert(!helperActive);send(owner,67,66,0);assert(!memcmp(released.b,pop().b,17));send(owner,68,0,1);assert(!queueCount);
  send(owner,68,64,0);pop();send(owner,69,0,42);pop();nowMs=10000;helperTick(nowMs);zero();assert(!helperActive);send(owner,69,0,42);assert(!queueCount);
  send(owner,70,64,0);pop();send(owner,71,63,255);blocked=true;helperTick(nowMs);zero();assert(helperDiscard(pop(),nowMs));blocked=false;send(owner,71,63,255);assert(!queueCount);send(owner,72,64,0);pop();send(owner,73,3,33);pop();helperSession(owner);zero();assert(!helperActive);peerIn[owner].tag=78;send(owner,1,64,0,77);assert(!queueCount);send(owner,1,64,0,78);pop();helperIdentity(owner);assert(!helperOwner);zero();
  assert(helperGrant(owner));peerIn[owner].tag=79;nowMs=0xfffffff0;send(owner,1,64,0,79);pop();nowMs=9983;helperTick(nowMs);assert(helperActive);nowMs=9984;helperTick(nowMs);assert(!helperActive);zero();
  peerOut[owner]=77;Frame f=req(target,owner,1,42,64,0,0,HELP_REQUEST);assert(helperForward(f));Frame tx=pop();assert(read16(tx.b+13)==77&&valid(tx)&&!helperDiscard(tx,nowMs));peerOut[owner]=78;assert(helperDiscard(tx,nowMs));assert(!helperForward(tx));helperReset();
 }
 puts("6 directed role pairs, exact replay, no arbitrary access, bounds, 64B sum, expiry/wrap, revoke, identity and forward PASS");
}
