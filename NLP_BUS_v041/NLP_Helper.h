#pragma once
// Isolated volatile arena. No arbitrary memory access, I/O or secret bytes.
enum HelperKind:uint8_t {HELP_REQUEST=79,HELP_RESULT=80};
static uint8_t helperArena[64],helperOwner=0,helperActive=0,helperLastSeq=0,helperLastOp=0,helperLastArg=0;
static uint16_t helperTag=0,helperLastValue=0;
static uint32_t helperLastTicket=0,helperDeadline=0;
static bool helperCached=false;
static void helperErase(){for(volatile uint8_t& b:helperArena)b=0;helperActive=0;helperCached=false;}
static void helperReset(){helperErase();helperOwner=0;helperTag=0;helperLastTicket=0;}
static void helperTick(uint32_t now){if((helperActive||helperCached)&&(due(now,helperDeadline)||!peerSampleEnabled()||peerBlocked(now)||identifying||pending))helperErase();}
static bool helperGrant(uint16_t owner){
 if(!peerRole()|| (owner&&!peerAllowed(owner)))return false;
 helperReset();helperOwner=(uint8_t)owner;
 if(owner)peerIn[owner].tag=0; // new grant requires fresh peer HELLO; old lease cannot revive
 return true;
}
static void helperIdentity(uint16_t owner){if(owner==helperOwner)helperReset();}
static void helperSession(uint16_t owner){if(owner==helperOwner){helperErase();helperTag=0;helperLastTicket=0;}}
static void helperDispatch(const Frame& f){
 uint32_t now=millis();helperTick(now);
 const uint16_t src=read16(f.b),tag=read16(f.b+13);const uint32_t t=read32(f.b+7);const uint8_t op=f.b[11],arg=f.b[12],seq=f.b[6];
 if(!helperOwner||src!=helperOwner||!peerSampleEnabled()||read16(f.b+4)!=config.id||!t||!tag||tag!=peerIn[src].tag||peerBlocked(now)||pending||identifying||queueCount>=QUEUE_SIZE-2)return;
 if(helperTag!=tag){helperErase();helperTag=tag;helperLastTicket=0;}
 // 0..63: one-byte WRITE at exact offset, 64 BEGIN, 65 SUM, 66 RELEASE.
 if(op>66||(op>=64&&arg))return;
 uint16_t val=0;
 if(t==helperLastTicket){if(!helperCached||seq!=helperLastSeq||op!=helperLastOp||arg!=helperLastArg)return;val=helperLastValue;}
 else{
  if((helperLastTicket&&(int32_t)(t-helperLastTicket)<=0)||(!helperActive&&op!=64)||(helperActive&&op==64))return;
  if(op==64){helperErase();helperActive=1;helperDeadline=now+10000;}
  else if(op<64)helperArena[op]=arg;
  else if(op==65){for(uint8_t b:helperArena)val+=b;}
  else helperErase();
  helperLastTicket=t;helperLastSeq=seq;helperLastOp=op;helperLastArg=arg;helperLastValue=val;helperCached=true;
 }
 Frame r=frameHeader(HELP_RESULT,src,seq);write32(r.b+7,t);r.b[11]=op;r.b[12]=arg;write16(r.b+13,val);seal(r);queueFrame(r);
}
// Caller is a local, explicitly authorized USB operator. Tag is inserted here,
// never accepted from the host. Peer result remains correlated by host ticket/seq.
static bool helperDiscard(const Frame& f,uint32_t now){
 if(f.b[3]==HELP_RESULT)return !helperCached||helperOwner!=read16(f.b+4)||helperLastTicket!=read32(f.b+7)||peerBlocked(now);
 if(f.b[3]!=HELP_REQUEST)return false;
 uint16_t dst=read16(f.b+4);return !peerSampleEnabled()||!peerAllowed(dst)||peerBlocked(now)||peerOut[dst]!=read16(f.b+13);
}
static bool helperForward(Frame f){uint16_t dst=read16(f.b+4);uint8_t op=f.b[11];
 if(!peerSampleEnabled()||!peerAllowed(dst)||!peerOut[dst]||!read32(f.b+7)||read16(f.b+13)||op>66||(op>=64&&f.b[12]))return false;
 write16(f.b+13,peerOut[dst]);seal(f);return queueFrame(f);
}
