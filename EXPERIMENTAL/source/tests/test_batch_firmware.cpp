#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <assert.h>
#include <vector>

// Native harness around the exact AVR batch state machine; peripherals are mocked.
// No Arduino, Windows COM or hardware calls.
struct Frame {uint8_t b[17];};
struct {uint16_t id=9;} config;
enum {IO_WRITE=3,IO_READ=4,IO_PORT=5,OUT=3,OD=4,ADC_MODE=6};
const uint8_t QUEUE_SIZE=8;
uint8_t queueCount=0;
uint16_t ioOwner=0;
uint32_t ioUntil=0, fakeTime=0;
struct GuardedBuffer {uint32_t pre;uint8_t bytes[32];uint32_t post;} guarded={0x13579bdf,{0},0x2468ace0};
#define ioBuffer (guarded.bytes)
uint8_t ioLen=0;
static void canary(){assert(guarded.pre==0x13579bdf&&guarded.post==0x2468ace0&&ioLen<=32);}
uint8_t ioOw=4;
bool ioI2c=true,ioSpi=true,ioUart=true;
uint8_t values[20]={};
uint16_t analogValues[20]={};unsigned scalarReads=0;
static uint8_t digitalRead(uint8_t p){scalarReads++;return values[p];}
static int analogRead(uint8_t p){scalarReads++;return analogValues[p];}
const uint32_t IO_PINS=0xFDEFC;uint8_t ioMode[20]={};
static uint32_t namedMask=0;
static uint32_t ioNamedMask(){return namedMask;}
static uint32_t ioMask(){uint32_t m=0;for(uint8_t p=2;p<20;p++)if(ioMode[p])m|=1UL<<p;return m;}
unsigned effects=0,xferCount=0,delayCount=0,scanCount=0;
int32_t nextXfer=0,nextScan=14;uint8_t scanBits[14];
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
static Frame frameHeader(uint8_t kind,uint16_t target,uint8_t seq){return makeFrame(kind,target,seq,0,0,0,0,0);}
static bool queueFrame(const Frame& f){if(queueCount>=QUEUE_SIZE)return false;queueCount++;replies.push_back(f);return true;}
static void delayMicroseconds(uint16_t){delayCount++;}
static bool validPin(uint8_t p){return p>=2&&p<20&&p!=8&&p!=13;}
static bool ioPin(uint8_t p){return validPin(p);}
static bool strictPort=false;
static bool ioGPIO(uint8_t op,uint8_t a,uint8_t b,uint8_t c,uint8_t& v,bool validate=false){
 if(op==IO_WRITE||op==IO_READ){
  if(!validPin(a)||c>1)return false;
  if(!validate){if(op==IO_WRITE){values[a]=c;effects++;}else v=values[a];}
  return true;
 }
 if(op!=IO_PORT||(a&127)>2)return false;
 uint8_t start=(a&127)*8;
 for(uint8_t i=0;i<8;i++)if(b&(1<<i)){if(!validPin(start+i))return false;if(strictPort&&(!ioMode[start+i]||ioMode[start+i]>OD))return false;}
 if(!validate)for(uint8_t i=0;i<8;i++)if(b&(1<<i)){
  if(a&128){v|=values[start+i]<<i;if(strictPort)scalarReads++;}else{values[start+i]=(c>>i)&1;effects++;}
 }
 return true;
}
static bool ioXfer(uint8_t,uint8_t,uint8_t,int32_t& v){xferCount++;v=nextXfer;if(v>0)memset(ioBuffer,0x55,(unsigned)v);return true;}
static bool ioScan(uint8_t,int32_t& v){scanCount++;v=nextScan;memcpy(ioBuffer,scanBits,14);return true;}

#ifdef _MSC_VER
#define __attribute__(x)
#endif
#include "../NLP_BUS_v041/NLP_Lease.h"
static uint16_t crc16Update(uint16_t crc,const uint8_t*p,uint8_t n){while(n--){crc^=uint16_t(*p++)<<8;for(int j=0;j<8;j++)crc=(crc&0x8000)?uint16_t((crc<<1)^0x1021):uint16_t(crc<<1);}return crc;}
static unsigned periodicStarts=0;
static bool periodicCommand(uint8_t op,uint16_t owner,int32_t& result){assert(owner>=1&&owner<=3);assert(op<=3);periodicStarts++;result=0;return true;}
#ifndef BATCH_HEADER
#define BATCH_HEADER "../NLP_BUS_v041/NLP_IOBatch.h"
#endif
#include BATCH_HEADER
static void printBatchFrame(const Frame& f){replies.push_back(f);}

static void reset(){
 ibClear();ibSeed(100);strictPort=false;scalarReads=0;memset(analogValues,0,sizeof(analogValues));namedMask=0;memset(ioMode,0,sizeof(ioMode));fakeTime=0;effects=xferCount=delayCount=scanCount=0;ioI2c=true;nextXfer=0;nextScan=14;memset(scanBits,0x22,14);memset(values,0,sizeof(values));replies.clear();queueCount=0;
}
static Frame request(uint8_t kind,uint32_t ticket,uint8_t seq=1,uint16_t owner=1){
 Frame f={};write16(f.b,owner);f.b[2]=2;f.b[3]=kind;write16(f.b+4,config.id);f.b[6]=seq;write32(f.b+7,ticket);return f;
}
static void receive(Frame f,bool local=true){
 replies.clear();queueCount=0;write16(f.b+15,crc16(f.b,15));ibDispatch(f,local);
 for(auto &r:replies)assert(read16(r.b+15)==crc16(r.b,15));canary();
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
static void semanticChecks(){
 reset();Frame f=request(IB_SEMANTIC,100);f.b[12]=6;receive(f);
 assert(status()==IB_DONE&&scanCount==1&&ioLen==14&&replies.size()==5&&ibNext==101);
 receive(f);assert(status()==IB_DONE&&scanCount==1&&replies.size()==1);
 Frame r=request(IB_READ,100,2);receive(r);assert(replies.size()==1&&replies[0].b[3]==IB_BYTES&&replies[0].b[11]==0x22);
 f.b[12]=8;receive(f);assert(status()==IB_INVALID&&scanCount==1);
 f=request(IB_SEMANTIC,101);f.b[12]=8;receive(f);assert(status()==IB_DONE&&ioLen==18&&read32(ioBuffer)==IO_PINS);
 reset();f=request(IB_SEMANTIC,100);f.b[12]=2;receive(f);assert(status()==IB_INVALID&&xferCount==0&&ibNext==100);
 f.b[12]=6;f.b[11]=33;receive(f);assert(status()==IB_INVALID&&scanCount==0);
 f.b[11]=0;f.b[13]=1;receive(f);assert(status()==IB_INVALID&&scanCount==0);
 f.b[13]=0;ioI2c=false;receive(f);assert(status()==IB_INVALID&&scanCount==0);
 ioI2c=true;open(100,2);f=request(IB_SEMANTIC,101,1,2);f.b[12]=6;receive(f);assert(status()==IB_BUSY&&scanCount==0);
 reset();f=request(IB_SEMANTIC,100);f.b[12]=6;write16(f.b+4,10);receive(f);assert(replies.empty()&&scanCount==0);
 f=request(IB_SEMANTIC,100);f.b[12]=6;receive(f);fakeTime=15001;receive(f);assert(status()==IB_STALE&&scanCount==1);
 reset();ibSeed(900);receive(f);assert(status()==IB_STALE&&scanCount==0);
 reset();ioOwner=22;ioUntil=15000;receive(f);assert(status()==IB_BUSY&&scanCount==0);
}
static void sparseChecks(){
 reset();memset(scanBits,0,14);Frame f=request(IB_SEMANTIC,100);f.b[12]=9;receive(f);
 assert(status()==IB_SPARSE&&scanCount==1&&replies.size()==1&&replies[0].b[12]==0&&replies[0].b[13]==0&&replies[0].b[14]==0);
 receive(f);assert(status()==IB_SPARSE&&scanCount==1&&replies.size()==1);
 f=request(IB_QUERY,100);receive(f);assert(status()==IB_SPARSE&&scanCount==1);
 f=request(IB_READ,100);receive(f);assert(status()==IB_INVALID&&scanCount==1);
 reset();memset(scanBits,0,14);scanBits[0]=1;scanBits[3]=0x80;scanBits[13]=0x80;
 f=request(IB_SEMANTIC,100);f.b[12]=9;receive(f);
 assert(status()==IB_SPARSE&&replies[0].b[12]==8&&replies[0].b[13]==39&&replies[0].b[14]==119);
 reset();memset(scanBits,0,14);scanBits[0]=15;receive(f);assert(status()==IB_DONE&&replies.size()==5&&ioLen==14);
 reset();memset(scanBits,0xFF,14);receive(f);assert(status()==IB_DONE&&ioLen==14&&replies.size()==5);
 reset();nextScan=-8;receive(f);assert(status()==IB_IO_ERROR&&replies[0].b[14]==248&&scanCount==1);
 receive(f);assert(status()==IB_IO_ERROR&&scanCount==1);
 reset();open(100,0,9);assert(status()==IB_INVALID&&scanCount==0);
 reset();ioI2c=false;receive(f);assert(status()==IB_INVALID&&scanCount==0);
}
static void strobeChecks(){
 reset();ioMode[11]=OUT;uint8_t seq[]={0x72,0,0x68,11,2,50,2,0x20,0x48};
 open(100,sizeof(seq));for(uint8_t i=0;i<3;i++)data(100,i,seq+4*i,i==2?1:4);
 uint16_t crc=digest(sizeof(seq),1,0,0,seq);commit(100,crc);assert(status()==IB_DONE&&effects==10&&delayCount==4&&values[11]==0&&values[3]==1&&values[6]==1);
 commit(100,crc);assert(status()==IB_DONE&&effects==10);
 // No side effects when a later sample is malformed: validate all before executing.
 reset();ioMode[11]=OUT;seq[8]=0x80;open(100,sizeof(seq));for(uint8_t i=0;i<3;i++)data(100,i,seq+4*i,i==2?1:4);
 commit(100,digest(sizeof(seq),1,0,0,seq));assert(status()==IB_INVALID&&effects==0&&delayCount==0);
 seq[8]=0x48;
 // Mask overlap / reserved strobe / missing output mode and malformed count.
 for(uint8_t i=0;i<4;i++){reset();ioMode[11]=OUT;uint8_t q[9];memcpy(q,seq,9);
  if(i==0){q[3]=3;ioMode[3]=OUT;}if(i==1){q[3]=8;ioMode[8]=OUT;}if(i==2){ioMode[11]=0;}if(i==3)q[6]=3;
  open(100,9);for(uint8_t j=0;j<3;j++)data(100,j,q+4*j,j==2?1:4);
  commit(100,digest(9,1,0,0,q));assert(status()==IB_INVALID&&effects==0&&delayCount==0);
 }
 // Aggregate bound (additional conventional delay then large stream).
 reset();ioMode[11]=OUT;uint8_t large[28]={0x70,7,208,0x72,0,0x68,11,255,255,18};
 open(100,28);for(uint8_t j=0;j<7;j++)data(100,j,large+4*j,4);
 commit(100,digest(28,1,0,0,large));assert(status()==IB_INVALID&&effects==0&&delayCount==0);
}
static Frame querySemantic(uint32_t ticket,uint8_t op,uint16_t owner=1){
 Frame f=request(IB_QUERY,ticket,4,owner);f.b[11]=1;f.b[12]=op;return f;
}
static void legacyGatewayChecks(){
 // Ordinary QUERY all-zero suffix remains a ticket-read, not a semantic operation.
 reset();receive(request(IB_QUERY,0));assert(status()==IB_READY&&scanCount==0&&ibNext==100);
 reset();Frame f=querySemantic(100,9);memset(scanBits,0,14);scanBits[3]=0x80;
 receive(f);assert(status()==IB_SPARSE&&scanCount==1&&ibNext==101&&replies[0].b[12]==39);
 Frame cached=replies[0];receive(f);assert(scanCount==1&&replies.size()==1&&!memcmp(cached.b,replies[0].b,17));
 // Native kind76 and encoded kind72 are equivalent for the same owner, ticket and header.
 Frame old=request(IB_SEMANTIC,100,4);old.b[12]=9;receive(old);
 assert(scanCount==1&&replies.size()==1&&!memcmp(cached.b,replies[0].b,17));
 reset();memset(scanBits,0,14);scanBits[3]=0x80;receive(old);
 assert(!memcmp(cached.b,replies[0].b,17));receive(f);assert(scanCount==1);
 // Ordinary zero-suffix query is a cached outcome read, not execute.
 receive(request(IB_QUERY,100));assert(status()==IB_SPARSE&&scanCount==1);
 // Reject malformed extension before consuming ticket or doing anything.
 reset();f=querySemantic(100,2);receive(f);assert(status()==IB_INVALID&&ibNext==100&&xferCount==0);
 f=querySemantic(100,9);f.b[13]=1;receive(f);assert(status()==IB_INVALID&&ibNext==100&&scanCount==0);
 f=querySemantic(100,9);f.b[14]=1;receive(f);assert(status()==IB_INVALID&&ibNext==100&&scanCount==0);
 f=querySemantic(100,9);f.b[11]=0;receive(f);assert(status()==IB_INVALID&&ibNext==100);
 f.b[11]=2;receive(f);assert(status()==IB_INVALID&&ibNext==100);
 f=querySemantic(0,9);receive(f);assert(status()==IB_STALE&&ibNext==100&&scanCount==0);
 // Malformed query does not refresh an in-progress transaction or leak/replay cached result.
 reset();open(100,2);uint32_t t=ioUntil;fakeTime=100;
 f=request(IB_QUERY,100);f.b[14]=1;receive(f);assert(status()==IB_INVALID&&ioUntil==t&&ibPhase==1);
 f=querySemantic(101,6,2);receive(f);assert(status()==IB_BUSY&&ibNext==101&&scanCount==0);
 f=querySemantic(100,6);receive(f);assert(status()==IB_INVALID&&scanCount==0&&ibPhase==1);
 reset();f=querySemantic(100,8);receive(f);assert(status()==IB_DONE&&ioLen==18&&ibNext==101);
 f.b[13]=1;receive(f);assert(status()==IB_INVALID&&ibNext==101);
 f.b[13]=0;f.b[12]=6;receive(f);assert(status()==IB_INVALID&&scanCount==0);
 f=querySemantic(100,8,2);receive(f);assert(status()==IB_STALE&&ibNext==101);
 f=querySemantic(100,8);fakeTime=15001;receive(f);assert(status()==IB_STALE&&ibNext==101);
 // Wrong destination/owner must not consume ticket.
 reset();f=querySemantic(100,9);write16(f.b+4,10);receive(f);assert(replies.empty()&&ibNext==100);
 f=querySemantic(100,9,0);receive(f);assert(replies.empty()&&ibNext==100);
}
static void compactResourceChecks(){
 reset();Frame f=querySemantic(100,10);receive(f);
 assert(status()==IB_SPARSE&&ioLen==3&&replies.size()==1&&replies[0].b[12]==0&&replies[0].b[13]==0&&replies[0].b[14]==0);
 Frame cached=replies[0];ioMode[6]=3;receive(f);assert(!memcmp(cached.b,replies[0].b,17));
 reset();ioMode[18]=7;ioMode[19]=7;receive(f);assert(status()==IB_SPARSE&&replies[0].b[14]==0x7C);
 reset();for(uint8_t p: {3,5,6,7,11,12})ioMode[p]=3;receive(f);assert(status()==IB_SPARSE&&replies[0].b[12]==0xE8&&replies[0].b[13]==0x18&&replies[0].b[14]==0x30);
 reset();ioMode[2]=1;ioMode[3]=3;receive(f);assert(status()==IB_DONE&&ioLen==10&&ioBuffer[1]==0x31&&replies.size()==4);
 reset();namedMask=4;receive(f);assert(status()==IB_DONE&&ioLen==18&&read32(ioBuffer+4)==4);
 reset();open(100,0,10);assert(status()==IB_INVALID&&ibNext==100);
 for(unsigned i=1;i<256;i++)for(unsigned j=0;j<2;j++){reset();f=querySemantic(100,10);f.b[13+j]=i;receive(f);assert(status()==IB_INVALID&&ibNext==100&&effects==0);}
 reset();f=querySemantic(100,10);receive(f);f.b[13]=1;receive(f);assert(status()==IB_INVALID&&ibNext==101&&effects==0);
}
static Frame scalar(uint32_t ticket,uint8_t pin,uint8_t type,uint16_t owner=1){Frame f=querySemantic(ticket,11,owner);f.b[13]=pin;f.b[14]=type;return f;}
static void scalarChecks(){
 reset();ioMode[4]=1;values[4]=1;Frame f=scalar(100,4,0);receive(f);
 assert(status()==IB_SPARSE&&scalarReads==1&&ioLen==3&&ibNext==101&&replies.size()==1&&replies[0].b[12]==4&&replies[0].b[13]==0&&replies[0].b[14]==1&&effects==0);
 Frame cached=replies[0];values[4]=0;ioMode[4]=0;receive(f);assert(!memcmp(cached.b,replies[0].b,17)&&scalarReads==1);
 Frame native=request(IB_SEMANTIC,100,4);native.b[12]=11;native.b[13]=4;receive(native);assert(!memcmp(cached.b,replies[0].b,17)&&scalarReads==1);
 receive(request(IB_QUERY,100));assert(status()==IB_SPARSE&&scalarReads==1);
 f.b[13]=5;receive(f);assert(status()==IB_INVALID&&scalarReads==1);f.b[13]=4;f.b[14]=255;receive(f);assert(status()==IB_INVALID&&scalarReads==1);
 f=scalar(100,4,0,2);receive(f);assert(status()==IB_STALE&&scalarReads==1);
 fakeTime=15001;receive(scalar(100,4,0));assert(status()==IB_STALE&&scalarReads==1);
 reset();ioMode[18]=ADC_MODE;analogValues[18]=1023;f=scalar(100,18,1);receive(f);
 assert(status()==IB_SPARSE&&scalarReads==1&&replies[0].b[12]==(18|32)&&replies[0].b[13]==3&&replies[0].b[14]==255&&effects==0);
 analogValues[18]=18;receive(f);assert(scalarReads==1&&replies[0].b[14]==255);receive(scalar(101,18,1));assert(scalarReads==2&&replies[0].b[14]==18);
 // Validate all pin IDs and all type tags. No pin claims or side effects.
 for(unsigned p=0;p<256;p++){reset();if(p<20)ioMode[p]=1;receive(scalar(100,p,0));if(p<20&&validPin(p))assert(status()==IB_SPARSE&&scalarReads==1);else assert(status()==IB_INVALID&&scalarReads==0&&ibNext==100);}
 for(unsigned type=0;type<256;type++){reset();ioMode[14]=ADC_MODE;receive(scalar(100,14,type));if(type==1)assert(status()==IB_SPARSE&&scalarReads==1);else assert(status()==IB_INVALID&&scalarReads==0&&ibNext==100);}
 for(unsigned mode=0;mode<=10;mode++){reset();ioMode[5]=mode;receive(scalar(100,5,0));if(mode>=1&&mode<=4)assert(status()==IB_SPARSE&&scalarReads==1);else assert(status()==IB_INVALID&&scalarReads==0);}
 reset();ioMode[4]=ADC_MODE;receive(scalar(100,4,1));assert(status()==IB_INVALID&&scalarReads==0&&ibNext==100);
 reset();ioMode[4]=OUT;open(100,0,11,4,0);assert(status()==IB_INVALID&&scalarReads==0&&ibNext==100);
 reset();ioMode[4]=OUT;open(100,2);receive(scalar(101,4,0,2));assert(status()==IB_BUSY&&scalarReads==0);
 reset();f=scalar(100,4,0);write16(f.b+4,10);receive(f);assert(replies.empty()&&scalarReads==0&&ibNext==100);
}

static Frame groupSample(uint32_t ticket,uint8_t group,uint8_t mask,uint16_t owner=1){Frame f=querySemantic(ticket,12,owner);f.b[13]=group;f.b[14]=mask;return f;}
static void groupChecks(){
 reset();strictPort=true;ioMode[2]=1;ioMode[7]=3;values[2]=1;values[7]=1;
 Frame f=groupSample(100,0,0x84);receive(f);
 assert(status()==IB_SPARSE&&scalarReads==2&&ibNext==101&&effects==0&&replies.size()==1);
 assert(replies[0].b[12]==0&&replies[0].b[13]==0x84&&replies[0].b[14]==0x84);
 Frame cached=replies[0];values[2]=0;ioMode[7]=0;receive(f);assert(!memcmp(cached.b,replies[0].b,17)&&scalarReads==2);
 Frame native=request(IB_SEMANTIC,100,4);native.b[12]=12;native.b[14]=0x84;receive(native);assert(!memcmp(cached.b,replies[0].b,17)&&scalarReads==2);
 receive(groupSample(100,0,4));assert(status()==IB_INVALID&&scalarReads==2);
 receive(groupSample(100,0,0x84,2));assert(status()==IB_STALE&&scalarReads==2);
 fakeTime=15001;receive(f);assert(status()==IB_STALE&&scalarReads==2);
 for(unsigned g=0;g<256;g++)for(unsigned m=0;m<256;m++){
  reset();strictPort=true;for(unsigned p=0;p<20;p++)ioMode[p]=1;
  receive(groupSample(100,g,m));
  bool valid=g<=2&&m&&((uint32_t(m)<<(g*8))&~IO_PINS)==0;
  if(valid){assert(status()==IB_SPARSE&&ibNext==101&&effects==0);unsigned n=0;for(unsigned x=m;x;x>>=1)n+=x&1;assert(scalarReads==n);}
  else assert(status()==IB_INVALID&&ibNext==100&&scalarReads==0&&effects==0);
 }
 for(unsigned mode=0;mode<=10;mode++){reset();strictPort=true;ioMode[2]=1;ioMode[3]=mode;receive(groupSample(100,0,12));
  if(mode>=1&&mode<=4)assert(status()==IB_SPARSE&&scalarReads==2);
  else assert(status()==IB_INVALID&&scalarReads==0&&ibNext==100);
 }
 reset();strictPort=true;ioMode[2]=1;open(100,0,12,0,4);assert(status()==IB_INVALID&&ibNext==100&&scalarReads==0);
 f=groupSample(100,0,4);write16(f.b+4,10);receive(f);assert(replies.empty()&&ibNext==100&&scalarReads==0);
}
static void strictEnvelopeChecks(){
 const uint8_t seq[]={0x23};uint16_t crc=digest(1,1,0,0,seq);
 // Exhaust all nonzero reserved 16-bit values: never commit a side effect.
 for(unsigned v=1;v<65536;v++){
  reset();open(100,1);data(100,0,seq,1);uint32_t t=ioUntil;fakeTime=100;
  Frame f=request(IB_COMMIT,100,10);write16(f.b+11,crc);write16(f.b+13,v);receive(f);
  assert(status()==IB_INVALID&&effects==0&&ioUntil==t&&ibPhase==1);
  commit(100,crc);assert(status()==IB_DONE&&effects==1);
 }
 // CRC-valid malformed READ cannot refresh cached output or retrieve data.
 reset();nextXfer=4;open(100,0,2,0x27,4);commit(100,digest(0,2,0x27,4,nullptr));uint32_t t=ioUntil;fakeTime=100;
 for(unsigned i=0;i<32;i++){
  Frame f=request(IB_READ,100,0);write32(f.b+11,uint32_t(1)<<i);receive(f);
  assert(status()==IB_INVALID&&replies.size()==1&&ioUntil==t&&xferCount==1);
 }
 for(unsigned slot=1;slot<256;slot++){receive(request(IB_READ,100,slot));assert(status()==IB_INVALID&&ioUntil==t&&xferCount==1);}
 receive(request(IB_READ,100,0));assert(replies[0].b[3]==IB_BYTES&&xferCount==1&&ioUntil==15100);
 // Bad DATA slot and final padding never stage valid data or renew active deadline.
 for(unsigned v=1;v<256;v++){
  reset();open(100,1);t=ioUntil;fakeTime=100;
  Frame f=request(IB_DATA,100,v);f.b[11]=seq[0];receive(f);assert(replies.empty()&&ioUntil==t&&!ibBitmap);
  for(unsigned i=12;i<=14;i++){f=request(IB_DATA,100,0);f.b[11]=seq[0];f.b[i]=v;receive(f);assert(replies.empty()&&ioUntil==t&&!ibBitmap);}
  data(100,0,seq,1);assert(ibBitmap==1&&ioUntil==15100);commit(100,crc);assert(status()==IB_DONE&&effects==1);
 }
 reset();open(100,1);fakeTime=14999;Frame f=request(IB_DATA,100,7);receive(f);assert(ioUntil==15000);fakeTime=15001;commit(100,crc);assert(status()==IB_UNKNOWN&&effects==0);
 puts("Strict envelope: 65535 malformed COMMIT suffixes, 32 READ bits, 255 invalid READ slots, 1020 invalid DATA cases rejected; canonical replay and lease preserved");
}
static void periodicBatchChecks(){
 reset();periodicStarts=0;const uint8_t spec[]={4,0,50,0,2};open(100,5,13,1);assert(status()==IB_OPENED);data(100,0,spec,4);data(100,1,spec+4,1);uint16_t crc=digest(5,13,1,0,spec);commit(100,crc);assert(status()==IB_DONE&&periodicStarts==1);commit(100,crc);assert(status()==IB_DONE&&periodicStarts==1);
 open(101,6,13,2);assert(status()==IB_OPENED);reset();const uint8_t rtc[]={0x27,0x68,0,60};open(100,4,13,3);assert(status()==IB_OPENED);data(100,0,rtc,4);commit(100,digest(4,13,3,0,rtc));assert(status()==IB_DONE&&periodicStarts==2);reset();open(100,3,13,3);assert(status()==IB_INVALID);open(100,4,13,3,1);assert(status()==IB_INVALID);reset();open(100,4,13,1);assert(status()==IB_INVALID);open(100,5,13,1,1);assert(status()==IB_INVALID);Frame f=request(IB_SEMANTIC,100);f.b[12]=13;receive(f);assert(status()==IB_INVALID&&periodicStarts==2);
}
static uint32_t randomState=0xb3a54c61UL;
static uint32_t rng(){randomState^=randomState<<13;randomState^=randomState>>17;randomState^=randomState<<5;return randomState;}
static void fuzzCanary(){
 for(unsigned trial=0;trial<50000;trial++){
  reset();uint8_t n=1+rng()%32;uint8_t dataBytes[32];for(unsigned i=0;i<n;i++)dataBytes[i]=rng();
  open(100,n);for(unsigned i=0;i<(n+3)/4;i++)data(100,i,dataBytes+i*4,n-i*4<4?n-i*4:4);
  commit(100,digest(n,1,0,0,dataBytes));assert(status()==IB_DONE||status()==IB_INVALID);if(status()==IB_INVALID)assert(!effects&&!delayCount);canary();
  for(unsigned j=0;j<4;j++){
   Frame f=request(uint8_t(69+rng()%8),rng(),rng(),1+rng()%3);for(unsigned k=11;k<=14;k++)f.b[k]=rng();receive(f);canary();
  }
 }
 puts("50,000 arbitrary compact command streams and 200,000 malformed frames; guard canaries intact");
}
static void leaseWrapChecks(){
 for(uint32_t n=0;n<100000;n++){fakeTime=0xffff0000u+n;ioRenewLease();assert(ioUntil==uint32_t(fakeTime+15000u));assert(!due(fakeTime,ioUntil));assert(!due(fakeTime+14999u,ioUntil));assert(due(fakeTime+15000u,ioUntil));}
 reset();fakeTime=0xffffff00u;open(100,1);assert(status()==IB_OPENED&&ioUntil==uint32_t(fakeTime+15000u));
 fakeTime+=14999u;const uint8_t seq[]={4};data(100,0,seq,1);assert(ibBitmap==1&&ioUntil==uint32_t(fakeTime+15000u));
 fakeTime+=15000u;commit(100,digest(1,1,0,0,seq));assert(status()==IB_UNKNOWN&&!ioOwner&&!ioLen&&!ibPhase&&!effects);
 puts("Exact shared lease: 100,000 wrap-adjacent deadlines, refresh and exact expiry PASS");
}
#include "tinyml_checks.inc"
int main(){leaseWrapChecks();tinymlTests();fuzzCanary();periodicBatchChecks();strictEnvelopeChecks();groupChecks();scalarChecks();compactResourceChecks();checks();semanticChecks();sparseChecks();strobeChecks();legacyGatewayChecks();puts("Native firmware batch state machine: ALL MOCKED CHECKS PASSED");}

