#pragma once
// v0.9 experimental bounded batch channel. Included only in Agent profiles.
// Outer frame remains 17 bytes/version 2. A target-issued ticket is consumed
// at OPEN, so old OPEN/COMMIT cannot recreate a completed transaction.
enum IoBatchKind:uint8_t {
 IB_OPEN=69, IB_DATA=70, IB_COMMIT=71, IB_QUERY=72, IB_RESULT=73, IB_READ=74, IB_BYTES=75
};
enum IoBatchStatus:uint8_t {
 IB_READY=0, IB_OPENED=1, IB_MISSING=2, IB_DONE=3, IB_INVALID=4,
 IB_BUSY=5, IB_STALE=6, IB_IO_ERROR=7, IB_UNKNOWN=8
};
static uint32_t ibNext=0, ibTicket=0;
static uint16_t ibCRC=0;
static uint8_t ibPhase=0, ibSize=0, ibOp=0, ibA=0, ibB=0, ibBitmap=0, ibStatus=0;
static int8_t ibError=0;

static void ibSeed(uint32_t seed){ibNext=seed?seed:1;}
static void ibClear(){ibPhase=0;ioOwner=0;ioLen=0;}
static void ibExpire(){
 if(ibPhase&&due(millis(),ioUntil))ibClear();
}
// A legacy non-map operation can safely discard a COMPLETED result, never an active batch.
static bool ibBlockOld(){
 ibExpire();
 if(ibPhase==1)return true;
 if(ibPhase==2)ibClear();
 return false;
}
static bool ibRequest(uint8_t kind){return kind==IB_OPEN||kind==IB_DATA||kind==IB_COMMIT||kind==IB_QUERY||kind==IB_READ;}
static uint8_t ibMask(){return (uint8_t)((1U<<((ibSize+3)/4))-1);}
static uint16_t ibDigest(){
 uint8_t buf[36]={ibSize,ibOp,ibA,ibB};
 memcpy(buf+4,ioBuffer,ibSize);
 return crc16(buf,(uint8_t)(ibSize+4));
}
static bool ibHeaderValid(uint8_t n,uint8_t op,uint8_t a,uint8_t b){
 if(n>32)return false;
 switch(op){
 case 1:return n>0&&!a&&!b; // compact sequence
 case 2:return ioI2c&&a>=8&&a<=119&&b<=32;
 case 3:return ioSpi&&!a&&!b;
 case 4:return ioOw!=255&&a<=1&&b<=16&&n<=16;
 case 5:return ioUart&&!a&&n<=16&&b<=32;
 case 6:return ioI2c&&!n&&!a&&!b;
 case 7:return ioOw!=255&&(n==0||n==9)&&!a&&!b;
 case 8:return !n&&!a&&!b; // compact resource snapshot
 default:return false;
 }
}
// Compact sequence: pin in low 5 bits, PORT group in opcode, 16-bit delay.
// Pass one validates every byte, pin/mode, length and total delay before effects.
static bool ibCompact(bool validate,int32_t& result){
 uint8_t pos=0, out=0;uint16_t delays=0;
 while(pos<ioLen){
  uint8_t cmd=ioBuffer[pos++],op=0,a=0,b=0,c=0;int32_t v=0;
  if(cmd<0x40){op=IO_WRITE;a=cmd&31;c=(cmd>>5)&1;}
  else if(cmd<0x60){op=IO_READ;a=cmd&31;}
  else if(cmd<=0x62){
   if(ioLen-pos<2)return false;op=IO_PORT;a=cmd-0x60;b=ioBuffer[pos++];c=ioBuffer[pos++];
  }else if(cmd<=0x65){
   if(ioLen-pos<1)return false;op=IO_PORT;a=128|(cmd-0x63);b=ioBuffer[pos++];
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
 Frame f=makeFrame(IB_RESULT,read16(request.b),request.b[6],0,0,0,0,0);
 write32(f.b+7,ticket);f.b[11]=status;f.b[12]=n;f.b[13]=bitmap;f.b[14]=(uint8_t)error;ibSend(f,local);
}
static void ibResult(const Frame& request,bool local){
 ibReply(request,ibTicket,ibStatus,ioLen,ibBitmap,ibError,local);
}
static void ibBytes(const Frame& request,uint8_t slot,bool local){
 uint8_t offset=slot*4;
 Frame f=makeFrame(IB_BYTES,read16(request.b),slot,0,0,0,0,0);
 write32(f.b+7,ibTicket);
 uint8_t n=ioLen-offset;if(n>4)n=4;
 memcpy(f.b+11,ioBuffer+offset,n);
 ibSend(f,local);
}
static void ibDispatch(const Frame& f,bool local){
 uint16_t owner=read16(f.b);uint8_t kind=f.b[3];uint32_t ticket=read32(f.b+7);
 if(read16(f.b+4)!=config.id||!permanentId(owner))return;
 ibExpire();
 // Release a legacy stage after its usual timeout; never steal an active one.
 if(!ibPhase&&ioOwner&&due(millis(),ioUntil)){ioOwner=0;ioLen=0;}
 if(kind==IB_QUERY&&!ticket){
  if(ibPhase==1||(!ibPhase&&ioOwner))ibReply(f,0,IB_BUSY,0,0,0,local);
  else ibReply(f,ibNext,IB_READY,0,0,0,local);
  return;
 }
 if(kind==IB_OPEN){
  uint8_t n=f.b[11],op=f.b[12],a=f.b[13],b=f.b[14];
  if(ibPhase&&ticket==ibTicket&&owner==ioOwner){
   if(n!=ibSize||op!=ibOp||a!=ibA||b!=ibB)ibReply(f,ticket,IB_INVALID,0,0,0,local);
   else ibResult(f,local);
   return;
  }
  if(ibPhase==1||(!ibPhase&&ioOwner)){ibReply(f,ticket,IB_BUSY,0,0,0,local);return;}
  if(!ticket||ticket!=ibNext){ibReply(f,ticket,IB_STALE,0,0,0,local);return;}
  if(!ibHeaderValid(n,op,a,b)){ibReply(f,ticket,IB_INVALID,0,0,0,local);return;}
  if(++ibNext==0)++ibNext;
  ibTicket=ticket;ibPhase=1;ioOwner=owner;ioUntil=millis()+15000;
  ibSize=n;ibOp=op;ibA=a;ibB=b;ibBitmap=0;ibCRC=0;ibError=0;ioLen=0;ibStatus=IB_OPENED;
  ibResult(f,local);return;
 }
 if(!ibPhase||owner!=ioOwner||ticket!=ibTicket){
  if(kind!=IB_DATA)ibReply(f,ticket,IB_UNKNOWN,0,0,0,local);return;
 }
 ioUntil=millis()+15000;
 if(kind==IB_DATA){
  if(ibPhase!=1)return;
  uint8_t slot=f.b[6];if(slot>=8||slot*4>=ibSize)return;
  uint8_t off=slot*4,n=ibSize-off;if(n>4)n=4;
  if(ibBitmap&(1<<slot)){
   if(memcmp(ioBuffer+off,f.b+11,n)){ibPhase=2;ibStatus=IB_INVALID;ioLen=0;}
  }else{memcpy(ioBuffer+off,f.b+11,n);ibBitmap|=1<<slot;}
  return; // target does not ACK individual fragments
 }
 if(kind==IB_QUERY){ibResult(f,local);return;}
 if(kind==IB_READ){
  if(ibPhase==2&&ibStatus==IB_DONE&&f.b[6]<8&&f.b[6]*4<ioLen)ibBytes(f,f.b[6],local);
  else ibReply(f,ticket,IB_INVALID,0,0,0,local);return;
 }
 if(kind!=IB_COMMIT)return;
 uint16_t digest=read16(f.b+11);
 if(ibPhase==2){
  if(ibStatus==IB_DONE||ibStatus==IB_IO_ERROR){
   if(digest!=ibCRC){ibReply(f,ticket,IB_INVALID,0,0,0,local);return;}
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
 else if(ibOp==8){
  write32(ioBuffer,IO_PINS);write32(ioBuffer+4,ioNamedMask());
  for(uint8_t p=0;p<20;p+=2)ioBuffer[8+p/2]=(ioMode[p]&15)|(ioMode[p+1]<<4);
  result=18;ok=true;
 }else ok=ioScan(ibOp-5,result);
 if(!ok){ioLen=0;ibStatus=IB_INVALID;}
 else if(result<0){ioLen=0;ibStatus=IB_IO_ERROR;ibError=(int8_t)result;}
 else{ioLen=(uint8_t)result;ibStatus=IB_DONE;}
 ibResult(f,local);
 // Piggyback returned data as a bounded burst. Reserve queue room: host
 // requests missing fragments individually if contention or queue space prevented sending.
 if(ibStatus==IB_DONE)for(uint8_t slot=0;slot<(ioLen+3)/4;slot++){
  if(!local&&queueCount>=QUEUE_SIZE-2)break;ibBytes(f,slot,local);
 }
}
