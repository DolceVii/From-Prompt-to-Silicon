/* Bounded read-only staged page server and peer pull client.
 * No signing key, no flash writes, no gateway reset. Caller supplies a trusted
 * immutable record reader and exclusive physical transport. CRC detects
 * corruption; target bootloader MAC authenticates the actual image. */
#include <stdint.h>
#include <string.h>
#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
#define ST_OPEN 80
#define ST_READY 81
#define ST_WINDOW 82
#define ST_CHUNK 83
#define SLOT_COUNT 35
#define CAP 6
typedef int (*record_reader)(uint16_t index,uint8_t*record,void*ctx);
typedef int (*store_exchange)(const uint8_t*request,uint8_t*replies,void*ctx);
struct store_state {uint8_t active,index;uint32_t ticket;};
static uint16_t g16(const uint8_t*p){return ((uint16_t)p[0]<<8)|p[1];}
static uint32_t g32(const uint8_t*p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static void s16(uint8_t*p,uint16_t v){p[0]=(uint8_t)(v>>8);p[1]=(uint8_t)v;}
static void s32(uint8_t*p,uint32_t v){p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;}
static uint16_t crc16(const uint8_t*p,uint16_t n){uint16_t c=0xffff;while(n--){c^=(uint16_t)*p++<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(uint16_t)((c<<1)^0x1021):(uint16_t)(c<<1);}return c;}
static uint8_t ok(const uint8_t*f,uint16_t source,uint16_t target){return f[2]==2&&g16(f)==source&&g16(f+4)==target&&crc16(f,15)==g16(f+15);}
static void f17(uint8_t*f,uint16_t src,uint16_t dst,uint8_t kind,uint8_t seq,uint32_t a,const uint8_t*v){memset(f,0,17);s16(f,src);f[2]=2;f[3]=kind;s16(f+4,dst);f[6]=seq;s32(f+7,a);memcpy(f+11,v,4);s16(f+15,crc16(f,15));}
static uint8_t count8(uint8_t v){uint8_t n=0;while(v){n+=(uint8_t)(v&1);v>>=1;}return n;}
static unsigned check_record(const uint8_t*r,uint8_t idx){return g16(r)==idx&&crc16(r,138)==g16(r+138);}
EXPORT unsigned relay_store_state_size(void){return sizeof(struct store_state);}
EXPORT int relay_store_handle(void*state,uint16_t server,uint16_t leader,uint32_t plan_id,uint16_t pages,const uint8_t*req,uint8_t*replies,record_reader read,void*ctx){
 struct store_state*s=(struct store_state*)state;
 uint8_t record[140],v[4],n=0;
 if(!s||!req||!replies||!read||!server||!leader||server>=65534||leader>=65534||server==leader||pages>224||!ok(req,leader,server))return 0;
 if(req[3]==ST_OPEN){
  uint8_t index=req[6];uint32_t ticket=g32(req+11);
  if(g32(req+7)!=plan_id||index>=pages||!ticket)return 0;
  if(read(index,record,ctx)!=1||!check_record(record,index))return 0;
  s->active=1;s->index=index;s->ticket=ticket;
  v[0]=index;v[1]=140;v[2]=v[3]=0;
  f17(replies,server,leader,ST_READY,index,ticket,v);return 1;
 }
 if(req[3]!=ST_WINDOW||!s->active||g32(req+7)!=s->ticket||req[12]||req[13]||req[14])return 0;
 uint8_t base=req[6],mask=req[11];
 if(base>=SLOT_COUNT||!mask||count8(mask)>CAP)return 0;
 for(uint8_t i=0;i<8;i++)if((mask&(1<<i))&&(uint16_t)base+i>=SLOT_COUNT)return 0;
 if(read(s->index,record,ctx)!=1||!check_record(record,s->index))return 0;
 for(uint8_t i=0;i<8;i++){
  if(!(mask&(1<<i)))continue;
  const uint8_t slot=(uint8_t)(base+i);f17(replies+17U*n,server,leader,ST_CHUNK,slot,s->ticket,record+4U*slot);n++;
 }
 return n;
}
/* Preflight/transfer caller supplies a fresh non-zero ticket per pull attempt;
 * exchange() returns 0..6 complete 17B frames, possibly reordered, or <0 on
 * uncertainty. Partial data never leaves this function as verified. */
EXPORT int relay_pull_record(uint16_t leader,uint16_t server,uint32_t plan_id,uint8_t index,uint32_t ticket,uint8_t*out,store_exchange exchange,void*ctx){
 uint8_t req[17],replies[17*CAP],v[4],received=0;
 if(!leader||!server||leader==server||leader>=65534||server>=65534||index>=224||!ticket||!out||!exchange)return -1;
 s32(v,ticket);f17(req,leader,server,ST_OPEN,index,plan_id,v);
 for(uint8_t attempt=0;attempt<3&&!received;attempt++){
  int n=exchange(req,replies,ctx);if(n<0||n>CAP)return -2;
  for(uint8_t a=0;a<(uint8_t)n;a++){
   uint8_t*r=replies+17U*a;
   if(ok(r,server,leader)&&r[3]==ST_READY&&r[6]==index&&g32(r+7)==ticket&&r[11]==index&&r[12]==140&&!r[13]&&!r[14])received=1;
  }
 }
 if(!received)return -3;
 memset(out,0,140);
 for(uint8_t base=0;base<SLOT_COUNT;base+=CAP){
  uint8_t slots=(SLOT_COUNT-base)>CAP?CAP:(uint8_t)(SLOT_COUNT-base);
  uint8_t wanted=(uint8_t)((1U<<slots)-1),have=0;
  for(uint8_t attempt=0;attempt<3&&have!=wanted;attempt++){
   v[0]=(uint8_t)(wanted&~have);v[1]=v[2]=v[3]=0;
   f17(req,leader,server,ST_WINDOW,base,ticket,v);
   int n=exchange(req,replies,ctx);if(n<0||n>CAP)return -2;
   for(uint8_t a=0;a<(uint8_t)n;a++){
    uint8_t*r=replies+17U*a;uint8_t slot=r[6];
    if(!ok(r,server,leader)||r[3]!=ST_CHUNK||g32(r+7)!=ticket||slot<base||slot>=base+slots)continue;
    uint8_t bit=(uint8_t)(1U<<(slot-base));
    if((have&bit)&&memcmp(out+4U*slot,r+11,4))return -4;
    memcpy(out+4U*slot,r+11,4);have|=bit;
   }
  }
  if(have!=wanted)return -3;
 }
 return check_record(out,index)?0:-4;
}
