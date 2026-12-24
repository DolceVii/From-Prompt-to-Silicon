#pragma once
#include "NLP_TinyML.h"
#include "NLP_HealthML.h"
// v0.9 experimental bounded batch channel. Included only in Agent profiles.
// Outer frame remains 17 bytes/version 2. A target-issued ticket is consumed
// at OPEN, so old OPEN/COMMIT cannot recreate a completed transaction.
enum IoBatchKind:uint8_t {
 IB_OPEN=69, IB_DATA=70, IB_COMMIT=71, IB_QUERY=72, IB_RESULT=73, IB_READ=74, IB_BYTES=75, IB_SEMANTIC=76
};
enum IoBatchStatus:uint8_t {
 IB_READY=0, IB_OPENED=1, IB_MISSING=2, IB_DONE=3, IB_INVALID=4,
 IB_BUSY=5, IB_STALE=6, IB_IO_ERROR=7, IB_UNKNOWN=8, IB_SPARSE=9
};
static uint32_t ibNext=0, ibTicket=0;
static uint16_t ibCRC=0;
static uint8_t ibPhase=0, ibSize=0, ibOp=0, ibA=0, ibB=0, ibBitmap=0, ibStatus=0;
static int8_t ibError=0;

static void ibSeed(uint32_t seed){ibNext=seed?seed:1;}
static __attribute__((noinline,section(".text.nlp.clear"))) void ibClear(){ibPhase=0;ioOwner=0;ioLen=0;}
#if defined(__AVR_ATmega328PB__)
static __attribute__((noinline,section(".text.nlp.expire")))
#else
static
#endif
void ibExpire(){
 if(ibPhase&&due(millis(),ioUntil))ibClear();
}
// A legacy non-map operation can safely discard a COMPLETED result, never an active batch.
static bool ibBlockOld(){
 ibExpire();
 if(ibPhase==1)return true;
 if(ibPhase==2)ibClear();
 return false;
}
static bool ibRequest(uint8_t kind){return kind==IB_OPEN||kind==IB_DATA||kind==IB_COMMIT||kind==IB_QUERY||kind==IB_READ||kind==IB_SEMANTIC;}
static uint8_t ibMask(){return (uint8_t)((1U<<((ibSize+3)/4))-1);}
static uint16_t ibDigest(){
#if NLP_SIZE_OPT
 uint8_t head[4]={ibSize,ibOp,ibA,ibB};
 return crc16Update(crc16(head,4),ioBuffer,ibSize);
#else
 uint8_t buf[36]={ibSize,ibOp,ibA,ibB};
 memcpy(buf+4,ioBuffer,ibSize);
 return crc16(buf,(uint8_t)(ibSize+4));
#endif

}
static bool ibHeaderValid(uint8_t n,uint8_t op,uint8_t a,uint8_t b){
 if(n>32)return false;
 switch(op){
 case 1:return n>0&&!a&&!b; // compact sequence
 case 2:return ioI2c&&a>=8&&a<=119&&b<=32;
 case 3:return ioSpi&&!a&&!b;
 case 4:return ioOw!=255&&a<=1&&b<=16&&n<=16;
 case 5:return ioUart&&!a&&n<=16&&b<=32;
 case 6:case 9:return ioI2c&&!n&&!a&&!b;
 case 7:return ioOw!=255&&(n==0||n==9)&&!a&&!b;
 case 8:case 10:return !n&&!a&&!b; // compact resource snapshot
 case 11:return !n&&ioPin(a)&&(b==0?(ioMode[a]&&ioMode[a]<=OD):(a>=14&&ioMode[a]==ADC_MODE));
 case 14:return n==4&&a<=1&&!b; // learned signed int8 x4; no peripherals
 case 13:return !b&&((a==0&&!n)||(a==1&&n==5)||(a==2&&n==6)||(a==3&&n==4));
 case 12:{uint8_t dummy=0;return !n&&a<=2&&b&&ioGPIO(IO_PORT,a|128,b,0,dummy,true);} // already-claimed scalar read
 default:return false;
 }
}
// Compact sequence: pin in low 5 bits, PORT group in opcode, 16-bit delay.
// Pass one validates every byte, pin/mode, length and total delay before effects.
static bool ibCompact(bool validate,int32_t& result){
 uint8_t pos=0, out=0;uint16_t delays=0;
 while(pos<ioLen){
  uint8_t cmd=ioBuffer[pos++],op=0,a=0,b=0,c=0,v=0;
  if(cmd<0x40){op=IO_WRITE;a=cmd&31;c=(cmd>>5)&1;}
  else if(cmd<0x60){op=IO_READ;a=cmd&31;}
  else if(cmd<=0x62){
   if(ioLen-pos<2)return false;op=IO_PORT;a=cmd-0x60;b=ioBuffer[pos++];c=ioBuffer[pos++];
  }else if(cmd<=0x65){
   if(ioLen-pos<1)return false;op=IO_PORT;a=128|(cmd-0x63);b=ioBuffer[pos++];
  }else if(cmd==0x72){
   if(ioLen-pos<7)return false;
   a=ioBuffer[pos++];b=ioBuffer[pos++];uint8_t pin=ioBuffer[pos++],width=ioBuffer[pos++],gap=ioBuffer[pos++],n=ioBuffer[pos++];
   if(!b||a>2||!width||!n||n>ioLen-pos||pin>=20||ioMode[pin]!=OUT||((pin>>3)==a&&(b&(1<<(pin&7))))||!ioGPIO(IO_PORT,a,b,0,v,true)||!ioPin(pin))return false;
   uint16_t total=(uint16_t)n*((uint16_t)width+gap);if(total>8000-delays)return false;delays+=total;
   while(n--){c=ioBuffer[pos++];if(c&~b)return false;if(!validate){ioGPIO(IO_PORT,a,b,c,v,false);ioGPIO(IO_WRITE,pin,0,1,v,false);delayMicroseconds(width);ioGPIO(IO_WRITE,pin,0,0,v,false);delayMicroseconds(gap);}}
   continue;
  }else if(cmd==0x70||cmd==0x71){
   if(ioLen-pos<2)return false;
   uint16_t us;
   if(cmd==0x71){a=ioBuffer[pos++];us=ioBuffer[pos++];if(!us||!ioGPIO(IO_WRITE,a,0,1,v,true))return false;}
   else{us=read16(ioBuffer+pos);pos+=2;}
   if(us>2000||delays>8000-us)return false;delays+=us;
   if(!validate){
    if(cmd==0x71)ioGPIO(IO_WRITE,a,0,1,v,false);
    delayMicroseconds(us);
    if(cmd==0x71)ioGPIO(IO_WRITE,a,0,0,v,false);
   }
   continue;
  }else return false;
  if(!ioGPIO(op,a,b,c,v,validate))return false;
  if(!validate&&(op==IO_READ||(op==IO_PORT&&(a&128))))ioBuffer[out++]=(uint8_t)v;
 }
 if(!validate){ioLen=out;result=out;}
 return true;
}
static void ibReply(const Frame& request,uint32_t ticket,uint8_t status,uint8_t n=0,uint8_t bitmap=0,int8_t error=0,bool local=false);
static void printBatchFrame(const Frame&f);
static void ibSend(Frame& f,bool local){
 write16(f.b+15,crc16(f.b,15));
 if(local)printBatchFrame(f);else queueFrame(f);
}
static void ibReply(const Frame& request,uint32_t ticket,uint8_t status,uint8_t n,uint8_t bitmap,int8_t error,bool local){
 Frame f=frameHeader(IB_RESULT,read16(request.b),request.b[6]);
 write32(f.b+7,ticket);f.b[11]=status;f.b[12]=n;f.b[13]=bitmap;f.b[14]=(uint8_t)error;ibSend(f,local);
}
static __attribute__((noinline)) void ibPlainReply(const Frame& f,uint32_t ticket,uint8_t status,bool local){ibReply(f,ticket,status,0,0,0,local);}
static void ibResult(const Frame& request,bool local){
 if(ibStatus==IB_SPARSE)ibReply(request,ibTicket,ibStatus,ioBuffer[0],ioBuffer[1],ioBuffer[2],local); else ibReply(request,ibTicket,ibStatus,ioLen,ibBitmap,ibError,local);
}
static void ibBytes(const Frame& request,uint8_t slot,bool local){
 uint8_t offset=slot*4;
 Frame f=frameHeader(IB_BYTES,read16(request.b),slot);
 write32(f.b+7,ibTicket);
 uint8_t n=ioLen-offset;if(n>4)n=4;
 memcpy(f.b+11,ioBuffer+offset,n);
 ibSend(f,local);
}
static void ibDispatch(const Frame& f,bool local){
 uint16_t owner=read16(f.b);uint8_t kind=f.b[3];uint32_t ticket=read32(f.b+7);
 if(read16(f.b+4)!=config.id||!permanentId(owner))return;
 // v0.11: QUERY suffix 01 op 00 00 carries the same read-only semantic header
 // through the v0.9 gateway. Ordinary QUERY reserves all four suffix bytes.
 uint8_t n=f.b[11];
 if(kind==IB_QUERY){
  if(n==1){kind=IB_SEMANTIC;n=0;}
  else if(read32(f.b+11)){ibPlainReply(f,ticket,IB_INVALID,local);return;}
 }
 // COMMIT has a 16-bit digest and two reserved zero bytes. READ reserves
 // its entire suffix. A CRC-valid but non-canonical request is not activity.
 if((kind==IB_COMMIT&&read16(f.b+13))||(kind==IB_READ&&read32(f.b+11))){ibPlainReply(f,ticket,IB_INVALID,local);return;}
 ibExpire();
 // Release a legacy stage after its usual timeout; never steal an active one.
 if(!ibPhase&&ioOwner&&due(millis(),ioUntil)){ioOwner=0;ioLen=0;}
 if(kind==IB_QUERY&&!ticket){
  if(ibPhase==1||(!ibPhase&&ioOwner))ibPlainReply(f,0,IB_BUSY,local);
  else ibPlainReply(f,ibNext,IB_READY,local);
  return;
 }
 if(kind==IB_OPEN||kind==IB_SEMANTIC){
  uint8_t op=f.b[12],a=f.b[13],b=f.b[14];
  if((kind==IB_OPEN&&op>=9&&op!=13&&op!=14)||(kind==IB_SEMANTIC&&(n||(op==12?(a>2||!b):op==11?(a>=20||b>1):(a||b||(op!=6&&(op<8||op>10))))))){ibPlainReply(f,ticket,IB_INVALID,local);return;}
  if(ibPhase&&ticket==ibTicket&&owner==ioOwner){
   if(n!=ibSize||op!=ibOp||a!=ibA||b!=ibB)ibPlainReply(f,ticket,IB_INVALID,local);
   else ibResult(f,local);
   return;
  }
  if(ibPhase==1||(!ibPhase&&ioOwner)){ibPlainReply(f,ticket,IB_BUSY,local);return;}
  if(!ticket||ticket!=ibNext){ibPlainReply(f,ticket,IB_STALE,local);return;}
  if(!ibHeaderValid(n,op,a,b)){ibPlainReply(f,ticket,IB_INVALID,local);return;}
  if(++ibNext==0)++ibNext;
  ibTicket=ticket;ibPhase=1;ioOwner=owner;ioRenewLease();
  ibSize=n;ibOp=op;ibA=a;ibB=b;ibBitmap=0;ibCRC=0;ibError=0;ioLen=0;ibStatus=IB_OPENED;
  if(kind==IB_OPEN){ibResult(f,local);return;}
 }
 if(!ibPhase||owner!=ioOwner||ticket!=ibTicket){
  if(kind!=IB_DATA)ibPlainReply(f,ticket,IB_UNKNOWN,local);return;
 }
 if(kind==IB_DATA){
  if(ibPhase!=1)return;
  uint8_t slot=f.b[6];if(slot>=8||slot*4>=ibSize)return;
  uint8_t off=slot*4,n=ibSize-off;if(n>4)n=4;
  // Final fragment padding is zero; malformed slots/padding do not extend lease.
  for(uint8_t i=n;i<4;i++)if(f.b[11+i])return;
  ioRenewLease();
  if(ibBitmap&(1<<slot)){
   if(memcmp(ioBuffer+off,f.b+11,n)){ibPhase=2;ibStatus=IB_INVALID;ioLen=0;}
  }else{memcpy(ioBuffer+off,f.b+11,n);ibBitmap|=1<<slot;}
  return; // target does not ACK individual fragments
 }
 if(kind==IB_READ){
  if(ibPhase==2&&ibStatus==IB_DONE&&f.b[6]<8&&f.b[6]*4<ioLen){ioRenewLease();ibBytes(f,f.b[6],local);}
  else ibPlainReply(f,ticket,IB_INVALID,local);return;
 }
 ioRenewLease();
 if(kind==IB_QUERY){ibResult(f,local);return;}
 if(kind!=IB_COMMIT&&kind!=IB_SEMANTIC)return;
 uint16_t digest=kind==IB_COMMIT?read16(f.b+11):ibDigest();
 if(ibPhase==2){
  if(ibStatus==IB_DONE||ibStatus==IB_IO_ERROR){
   if(digest!=ibCRC){ibPlainReply(f,ticket,IB_INVALID,local);return;}
  }
  ibResult(f,local);return; // replay result, NEVER repeat the side effect
 }
 if(ibBitmap!=ibMask()){
  ibStatus=IB_MISSING;ibResult(f,local);return;
 }
 ibCRC=digest;ibPhase=2;ibStatus=IB_INVALID;ioLen=ibSize;
 // Invalid digest, stale/unclaimed mode, or invalid instruction: no output writes.
 if(ibDigest()!=digest||!ibHeaderValid(ibSize,ibOp,ibA,ibB)){ioLen=0;ibResult(f,local);return;}
 int32_t result=0;
 bool ok=false;
 if(ibOp==1){ok=ibCompact(true,result);if(ok)ok=ibCompact(false,result);}
 else if(ibOp<=5)ok=ioXfer(ibOp-1,ibA,ibB,result);
 else if(ibOp==8||ibOp==10){
  uint8_t off=8;
  if(ibOp==10&&!ioNamedMask()){
   static_assert(IO_PINS==0xFDEFCUL,"Compact snapshot pin mask changed");
   uint8_t mode=0;
   off=0;
   for(uint8_t p=0;p<20;p++)if(ioMode[p]&&mode!=ioMode[p]){if(mode){mode=255;break;}mode=ioMode[p];}
   if(mode<16){uint32_t m=ioMask();ioBuffer[0]=m;ioBuffer[1]=m>>8;ioBuffer[2]=(m>>16)|(mode<<4);result=3;}
  }
  if(!result){
   if(off){write32(ioBuffer,IO_PINS);write32(ioBuffer+4,ioNamedMask());}
   for(uint8_t p=0;p<20;p+=2)ioBuffer[off+p/2]=(ioMode[p]&15)|(ioMode[p+1]<<4);
   result=off+10;
  }
  ok=true;
 }else if(ibOp==14){ioBuffer[0]=ibA?tinymlHealthPredict((int8_t)ioBuffer[0],(int8_t)ioBuffer[1],(int8_t)ioBuffer[2],(int8_t)ioBuffer[3]):tinymlPredict((int8_t)ioBuffer[0],(int8_t)ioBuffer[1],(int8_t)ioBuffer[2],(int8_t)ioBuffer[3]);result=1;ok=true;}
 else if(ibOp==13)ok=periodicCommand(ibA,owner,result);
 else if(ibOp>=11){
  if(ibOp==12){uint8_t sample=0;if(!ioGPIO(IO_PORT,ibA|128,ibB,0,sample)){ibResult(f,local);return;}ioBuffer[0]=ibA;ioBuffer[1]=ibB;ioBuffer[2]=sample;}
  else{uint16_t sample=ibB?analogRead(ibA):digitalRead(ibA);ioBuffer[0]=ibA|(ibB<<5);write16(ioBuffer+1,sample);}
  ioLen=3;ibStatus=IB_SPARSE;ibResult(f,local);return;
 }else ok=ioScan(ibOp==9?1:ibOp-5,result);
 if(!ok){ioLen=0;ibStatus=IB_INVALID;}
 else if(result<0){ioLen=0;ibStatus=IB_IO_ERROR;ibError=(int8_t)result;}
 else{ioLen=(uint8_t)result;ibStatus=IB_DONE;}
 if(ibOp==10&&ibStatus==IB_DONE&&result==3)ibStatus=IB_SPARSE;
 if(ibOp==9&&ibStatus==IB_DONE){
  uint8_t addrs[3]={};uint8_t count=0;
  for(uint8_t i=0;i<112;i++)if(ioBuffer[i>>3]&(1<<(i&7))){if(count==3){count=4;break;}addrs[count++]=i+8;}
  if(count<=3){ibStatus=IB_SPARSE;ioLen=3;memcpy(ioBuffer,addrs,3);}
 }
 ibResult(f,local);
 // Piggyback returned data as a bounded burst. Reserve queue room: host
 // requests missing fragments individually if contention or queue space prevented sending.
 if(ibStatus==IB_DONE)for(uint8_t slot=0;slot<(ioLen+3)/4;slot++){
  if(!local&&queueCount>=QUEUE_SIZE-2)break;ibBytes(f,slot,local);
 }
}


