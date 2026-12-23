/* Relay sender state machine. Offline research; no key, no ISP, no boot write.
 * Caller must prove target identity, authorized authenticated ENTER, and
 * stage all signed records. Transport and storage are injected. */
#include <stdint.h>
#include <string.h>
#if defined(_WIN32)
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
enum {QUERY=45,BEGIN=31,AUTH_LO=32,AUTH_HI=33,BURST=44,PAGE_LO=35,PAGE_HI=36,FINISH=37,ACK=38,ERROR=39};
enum {REL_OK=0,REL_BAD_ARGS=-1,REL_TRANSPORT=-2,REL_REJECT=-3,REL_RECORD=-4,REL_PROTOCOL=-5,REL_PARTIAL=-6};
#define MASK 0x003FFFFFUL
#define FRAME 17
typedef int (*relay_exchange)(const uint8_t*request,uint8_t*response,void*context);
typedef int (*relay_read_record)(uint16_t index,uint8_t*record,void*context);
struct relay_session {uint16_t src,dst;uint8_t seq;relay_exchange x;relay_read_record read;void*ctx;};
static uint16_t u16(const uint8_t*p){return ((uint16_t)p[0]<<8)|p[1];}
static uint32_t u32(const uint8_t*p){return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];}
static void w16(uint8_t*p,uint16_t v){p[0]=(uint8_t)(v>>8);p[1]=(uint8_t)v;}
static void w32(uint8_t*p,uint32_t v){p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;}
static uint16_t crc16(const uint8_t*p,uint16_t n){uint16_t c=0xffff;while(n--){c^=(uint16_t)*p++<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(uint16_t)((c<<1)^0x1021):(uint16_t)(c<<1);}return c;}
static void make(struct relay_session*s,uint8_t*f,uint8_t k,uint16_t arg,uint16_t aux,const uint8_t*v){memset(f,0,17);w16(f,s->src);f[2]=2;f[3]=k;w16(f+4,s->dst);f[6]=++s->seq;w16(f+7,arg);w16(f+9,aux);if(v)memcpy(f+11,v,4);w16(f+15,crc16(f,15));}
static int control(struct relay_session*s,uint8_t k,uint16_t arg,uint16_t aux,const uint8_t*v,uint8_t*r){
 uint8_t f[17];make(s,f,k,arg,aux,v);
 for(uint8_t i=0;i<4;i++){
  int received=s->x(f,r,s->ctx);
  if(received<0)return REL_TRANSPORT;
  if(!received||r[2]!=2||u16(r)!=s->dst||u16(r+4)!=s->src||r[6]!=f[6]||r[7]!=k||crc16(r,15)!=u16(r+15))continue;
  if(r[3]==ERROR)return r[8]?-(100+(int)r[8]):REL_PROTOCOL;
  if(r[3]==ACK&&r[8]==0)return REL_OK;
 }
 return REL_TRANSPORT;
}
static int query(struct relay_session*s,uint16_t idx,uint8_t use_hint,uint16_t hint,uint32_t*bits){
 uint8_t r[17];int rc=control(s,QUERY,idx|(use_hint?0x8000:0),hint,0,r);
 if(rc)return rc;
 if(u16(r+9)!=idx||(u32(r+11)&~MASK))return REL_PROTOCOL;
 *bits=u32(r+11);return REL_OK;
}
static int fill(struct relay_session*s,uint16_t idx,const uint8_t*d,uint32_t bits){
 uint8_t f[17],r[17],chunk[6];
 for(uint8_t pass=0;pass<4;pass++){
  if(bits==MASK)return REL_OK;
  for(uint8_t n=0;n<22;n++){
   if(bits&(1UL<<n))continue;
   uint8_t off=(uint8_t)(n*6),len=(uint8_t)(128-off);if(len>6)len=6;
   memset(chunk,0xff,6);memcpy(chunk,d+off,len);
   make(s,f,BURST,(uint16_t)(idx*128U+off),u16(chunk),chunk+2);
   if(s->x(f,r,s->ctx)<0)return REL_TRANSPORT;
  }
  int rc=query(s,idx,0,0,&bits);if(rc)return rc;
 }
 return bits==MASK?REL_OK:REL_PARTIAL;
}
static int commit(struct relay_session*s,uint16_t idx,const uint8_t*tag){
 uint8_t r[17];int rc=control(s,PAGE_LO,idx,0,tag,r);if(rc)return rc;
 rc=control(s,PAGE_HI,idx,0,tag+4,r);if(rc)return rc;
 return u16(r+9)==(uint16_t)(idx+1)?REL_OK:REL_PROTOCOL;
}
/* Caller passes signed manifest tag and records; target bootloader checks both.
 * No signing or EEPROM access here. Any ambiguous error stops this attempt.
 * Starting again is only valid for same authenticated counter while target boot
 * remains active; it is the caller's responsibility to prove this. */
EXPORT int relay_transfer(uint16_t source,uint16_t target,uint16_t length,uint16_t counter,uint32_t image_crc,const uint8_t*manifest_tag,relay_exchange exchange,relay_read_record read_record,void*context){
 if(!source||source>=65534||!target||target>=65534||source==target||length<2||length>28672||!counter||counter==65535||!manifest_tag||!exchange||!read_record)return REL_BAD_ARGS;
 struct relay_session s={source,target,0,exchange,read_record,context};
 uint8_t r[17],crc[4],record[140];int rc;
 uint16_t pages=(uint16_t)((length+127U)/128U);w32(crc,image_crc);
 if((rc=control(&s,QUERY,0xffff,0,0,r)))return rc;
 if((rc=control(&s,BEGIN,length,counter,crc,r)))return rc;
 if(u16(r+9))return REL_PROTOCOL;
 if((rc=control(&s,AUTH_LO,0,0,manifest_tag,r)))return rc;
 if((rc=control(&s,AUTH_HI,0,0,manifest_tag+4,r)))return rc;
 for(uint16_t i=0;i<pages;i++){
  if(read_record(i,record,context)!=1||u16(record)!=i||crc16(record,138)!=u16(record+138))return REL_RECORD;
  uint32_t bits;if((rc=query(&s,i,1,crc16(record+2,128),&bits)))return rc;
  uint8_t hinted=bits==MASK;
  if((rc=fill(&s,i,record+2,bits)))return rc;
  rc=commit(&s,i,record+130);
  if(rc==-103&&hinted){if((rc=query(&s,i,0,0,&bits)))return rc;if((rc=fill(&s,i,record+2,bits)))return rc;rc=commit(&s,i,record+130);}
  if(rc)return rc;
 }
 rc=control(&s,FINISH,counter,0,0,r);
 if(rc)return rc;
 /* Correlated app FINISH ACK may have zero metadata; only after all pages. */
 return u16(r+9)==pages||u16(r+9)==0?REL_OK:REL_PROTOCOL;
}
/* Preflight BEFORE target ENTER. Checks every index, record CRC, image CRC,
 * padding, reset vector and record bounds without mutating target. It does
 * not validate signatures: only the target bootloader knows the real key.
 * Callback is side-effect-free record storage (local or verified remote). */
EXPORT int relay_preflight(uint16_t length,uint32_t expected_crc,relay_read_record read_record,void*context){
 if(length<2||length>28672||!read_record)return REL_BAD_ARGS;
 uint8_t record[140];uint32_t crc=0xffffffffUL;
 uint16_t pages=(uint16_t)((length+127U)/128U),remaining=length;
 for(uint16_t i=0;i<pages;i++){
  if(read_record(i,record,context)!=1||u16(record)!=i||crc16(record,138)!=u16(record+138))return REL_RECORD;
  if(i==0&&record[2]==0xff&&record[3]==0xff)return REL_RECORD;
  uint8_t count=remaining>128U?128U:(uint8_t)remaining;
  for(uint8_t j=0;j<count;j++){
   crc^=record[2+j];
   for(uint8_t k=0;k<8;k++)crc=(crc>>1)^((crc&1)?0xedb88320UL:0);
  }
  for(uint8_t j=count;j<128U;j++)if(record[2+j]!=0xff)return REL_RECORD;
  remaining-=count;
 }
 return remaining==0&&(crc^0xffffffffUL)==expected_crc?REL_OK:REL_RECORD;
}
