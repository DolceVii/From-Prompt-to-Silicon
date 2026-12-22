#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
#include <vector>

// Native harness around the exact AVR batch state machine; peripherals are mocked.
// No Arduino, Windows COM or hardware calls.
struct Frame {uint8_t b[17];};
struct {uint16_t id=9;} config;
enum {IO_WRITE=3,IO_READ=4,IO_PORT=5};
const uint8_t QUEUE_SIZE=8;
uint8_t queueCount=0;
uint16_t ioOwner=0;
uint32_t ioUntil=0, fakeTime=0;
uint8_t ioBuffer[32]={},ioLen=0;
uint8_t ioOw=4;
bool ioI2c=true,ioSpi=true,ioUart=true;
uint8_t values[20]={};
const uint32_t IO_PINS=0xFDEFC;uint8_t ioMode[20]={};
static uint32_t ioNamedMask(){return 0;}
unsigned effects=0,xferCount=0,delayCount=0;
int32_t nextXfer=0;
std::vector<Frame> replies;
static uint32_t millis(){return fakeTime;}
static bool due(uint32_t n,uint32_t t){return (int32_t)(n-t)>=0;}
static bool permanentId(uint32_t id){return id>0&&id<65534;}
static uint16_t read16(const uint8_t*p){return (uint16_t(p[0])<<8)|p[1];}
static uint32_t read32(const uint8_t*p){return (uint32_t(p[0])<<24)|(uint32_t(p[1])<<16)|(uint32_t(p[2])<<8)|p[3];}
static void write16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void write32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static uint16_t crc16(const uint8_t*p,uint8_t n){
 uint16_t crc=0xFFFF;while(n--){crc^=uint16_t(*p++)<<8;for(int j=0;j<8;j++)crc=(crc&0x8000)?uint16_t((crc<<1)^0x1021):uint16_t(crc<<1);}return crc;
}
static Frame makeFrame(uint8_t kind,uint16_t dst,uint8_t seq,uint8_t,uint8_t,uint8_t,uint8_t,uint32_t){
 Frame f={};write16(f.b,config.id);f.b[2]=2;f.b[3]=kind;write16(f.b+4,dst);f.b[6]=seq;return f;
}
static bool queueFrame(const Frame& f){if(queueCount>=QUEUE_SIZE)return false;queueCount++;replies.push_back(f);return true;}
static void delayMicroseconds(uint16_t){delayCount++;}
static bool validPin(uint8_t p){return p>=2&&p<20&&p!=8&&p!=13;}
static bool ioGPIO(uint8_t op,uint8_t a,uint8_t b,uint8_t c,int32_t& v,bool validate=false){
 if(op==IO_WRITE||op==IO_READ){
  if(!validPin(a)||c>1)return false;
  if(!validate){if(op==IO_WRITE){values[a]=c;effects++;}else v=values[a];}
  return true;
 }
 if(op!=IO_PORT||(a&127)>2)return false;
 uint8_t start=(a&127)*8;
 for(uint8_t i=0;i<8;i++)if((b&(1<<i))&&!validPin(start+i))return false;
 if(!validate)for(uint8_t i=0;i<8;i++)if(b&(1<<i)){
  if(a&128)v|=values[start+i]<<i;else{values[start+i]=(c>>i)&1;effects++;}
 }
 return true;
}
static bool ioXfer(uint8_t,uint8_t,uint8_t,int32_t& v){xferCount++;v=nextXfer;if(v>0)memset(ioBuffer,0x55,(unsigned)v);return true;}
static bool ioScan(uint8_t,int32_t& v){v=14;memset(ioBuffer,0x22,14);return true;}

#include "../NLP_BUS_v041/NLP_IOBatch.h"
static void printBatchFrame(const Frame& f){replies.push_back(f);}

static void reset(){
 ibClear();ibSeed(100);fakeTime=0;effects=xferCount=delayCount=0;nextXfer=0;memset(values,0,sizeof(values));replies.clear();queueCount=0;
}
static Frame request(uint8_t kind,uint32_t ticket,uint8_t seq=1,uint16_t owner=1){
 Frame f={};write16(f.b,owner);f.b[2]=2;f.b[3]=kind;write16(f.b+4,config.id);f.b[6]=seq;write32(f.b+7,ticket);return f;
}
static void receive(Frame f,bool local=true){
 replies.clear();queueCount=0;write16(f.b+15,crc16(f.b,15));ibDispatch(f,local);
 for(auto &r:replies)assert(read16(r.b+15)==crc16(r.b,15));
}
static uint8_t status(){assert(!replies.empty());assert(replies[0].b[3]==IB_RESULT);return replies[0].b[11];}
static void open(uint32_t ticket,uint8_t n,uint8_t op=1,uint8_t a=0,uint8_t b=0,uint16_t owner=1){
 Frame f=request(IB_OPEN,ticket,1,owner);f.b[11]=n;f.b[12]=op;f.b[13]=a;f.b[14]=b;receive(f);
}
static void data(uint32_t ticket,uint8_t slot,const uint8_t* bytes,uint8_t n,uint16_t owner=1){
 Frame f=request(IB_DATA,ticket,slot,owner);memcpy(f.b+11,bytes,n);receive(f);assert(replies.empty());
}
static uint16_t digest(uint8_t n,uint8_t op,uint8_t a,uint8_t b,const uint8_t* bytes){
 uint8_t p[36]={n,op,a,b};if(n)memcpy(p+4,bytes,n);return crc16(p,n+4);
}
static void commit(uint32_t ticket,uint16_t crc,uint16_t owner=1,bool local=true){
 Frame f=request(IB_COMMIT,ticket,10,owner);write16(f.b+11,crc);receive(f,local);
}
static void checks(){
 // Missing/out-of-order and duplicate data. Two compact writes, pulse, read.
 reset();const uint8_t seq[]={0x23,0x24,0x71,5,2,0x45};
 uint16_t crc=digest(sizeof(seq),1,0,0,seq);
 open(100,sizeof(seq));assert(status()==IB_OPENED&&ibNext==101);
 data(100,1,seq+4,2);commit(100,crc);assert(status()==IB_MISSING&&replies[0].b[13]==2&&effects==0);
 data(100,0,seq,4);data(100,0,seq,4);commit(100,crc);
 assert(status()==IB_DONE&&effects==4&&delayCount==1&&values[5]==0&&ioLen==1);
 assert(replies.size()==2&&replies[1].b[3]==IB_BYTES&&replies[1].b[11]==0);
 commit(100,crc);assert(status()==IB_DONE&&effects==4); // lost ACK -> duplicate never executes
 commit(100,crc^1);assert(status()==IB_INVALID&&effects==4);
 open(101,1);assert(status()==IB_OPENED);open(100,sizeof(seq));assert(status()==IB_BUSY);
 data(100,0,seq,4);commit(100,crc);assert(status()==IB_UNKNOWN&&effects==4);
 // Invalid pin/malformed step must reject all, even if preceding write valid.
 reset();const uint8_t invalid[]={0x23,0x28};
 open(100,2);data(100,0,invalid,2);commit(100,digest(2,1,0,0,invalid));assert(status()==IB_INVALID&&effects==0);
 reset();const uint8_t malformed[]={0x23,0x60,0x04};
 open(100,3);data(100,0,malformed,3);commit(100,digest(3,1,0,0,malformed));assert(status()==IB_INVALID&&effects==0);
 // Bad CRC with complete fragments.
 reset();open(100,2);data(100,0,invalid,2);commit(100,0);assert(status()==IB_INVALID&&effects==0);
 // Conflicting duplicate bytes poison transaction; no operation.
 reset();open(100,2);const uint8_t good[]={0x23,0x24};data(100,0,good,2);data(100,0,invalid,2);commit(100,digest(2,1,0,0,good));assert(status()==IB_INVALID&&effects==0);
 // Other owner cannot steal transaction or change staged bytes; legacy writes blocked.
 reset();open(100,2);assert(ibBlockOld());open(101,2,1,0,0,2);assert(status()==IB_BUSY);
 data(100,0,good,2,2);commit(100,digest(2,1,0,0,good),2);assert(status()==IB_UNKNOWN&&effects==0);
 commit(100,digest(2,1,0,0,good));assert(status()==IB_MISSING);
 data(100,0,good,2);commit(100,digest(2,1,0,0,good));assert(status()==IB_DONE&&effects==2);
 assert(!ibBlockOld());commit(100,digest(2,1,0,0,good));assert(status()==IB_UNKNOWN&&effects==2);
 // Expiry consumes ticket and prevents delayed OPEN/COMMIT from redoing effects.
 reset();open(100,2);fakeTime=15001;commit(100,0);assert(status()==IB_UNKNOWN&&effects==0);
 open(100,2);assert(status()==IB_STALE);open(101,2);assert(status()==IB_OPENED);
 // Legacy stage ownership remains respected.
 reset();ioOwner=22;ioUntil=15000;open(100,2);assert(status()==IB_BUSY);fakeTime=15001;open(100,2);assert(status()==IB_OPENED);
 // Oversized input rejected before copying; full 32B buffer and eight fragments accepted.
 reset();open(100,33);assert(status()==IB_INVALID&&ibPhase==0);
 uint8_t full[32];memset(full,0x23,sizeof(full));open(100,32);
 for(uint8_t i=0;i<8;i++)data(100,i,full+4*i,4);
 commit(100,digest(32,1,0,0,full));assert(status()==IB_DONE&&effects==32&&ioLen==0);
 // Aggregate timing bound catches fifth 2ms delay before any effect.
 reset();const uint8_t delays[]={0x23,0x70,7,208,0x70,7,208,0x70,7,208,0x70,7,208,0x70,7,208};
 open(100,sizeof(delays));for(uint8_t i=0;i<4;i++)data(100,i,delays+4*i,4);
 commit(100,digest(sizeof(delays),1,0,0,delays));assert(status()==IB_INVALID&&effects==0&&delayCount==0);
 // Transfer error cached, no repeated peripheral side effect even after duplicate COMMIT.
 reset();nextXfer=-6;open(100,0,2,0x27,0);commit(100,digest(0,2,0x27,0,nullptr));
 assert(status()==IB_IO_ERROR&&xferCount==1&&replies[0].b[14]==250);
 commit(100,digest(0,2,0x27,0,nullptr));assert(status()==IB_IO_ERROR&&xferCount==1);
 // Result burst is capped at queue occupancy 6. Host can request missing slot after.
 reset();nextXfer=32;open(100,0,2,0x27,32);commit(100,digest(0,2,0x27,32,nullptr),1,false);
 assert(status()==IB_DONE&&replies.size()==6&&xferCount==1);
 Frame r=request(IB_READ,100,7);receive(r);assert(replies.size()==1&&replies[0].b[3]==IB_BYTES&&replies[0].b[11]==0x55);
 r=request(IB_READ,100,8);receive(r);assert(status()==IB_INVALID&&xferCount==1);
 // Read-only resource snapshot packs all 20 modes into 10 bytes.
 reset();ioMode[2]=3;ioMode[3]=4;open(100,0,8);commit(100,digest(0,8,0,0,nullptr));
 assert(status()==IB_DONE&&ioLen==18&&read32(ioBuffer)==IO_PINS&&ioBuffer[9]==0x43&&effects==0);
 // Query new tickets and target/address guards.
 reset();receive(request(IB_QUERY,0));assert(status()==IB_READY&&read32(replies[0].b+7)==100);
 Frame wrong=request(IB_OPEN,100);write16(wrong.b+4,10);receive(wrong);assert(replies.empty()&&ibPhase==0);
}
int main(){checks();puts("Native firmware batch state machine: ALL MOCKED CHECKS PASSED");}
