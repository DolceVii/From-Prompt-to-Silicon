#pragma once
// v0.18 isolated provisioned read-only peer semantic service.
// Source ID allowlist and visible session tags on a trusted bus are not crypto authentication.
enum PeerKind:uint8_t { PEER_REQUEST=77,PEER_RESULT=78 };
enum PeerState:uint8_t { PEER_NEVER=0,PEER_PENDING=1,PEER_SAMPLE=2,PEER_UNAVAILABLE=3,PEER_TIMEOUT=4,PEER_CAPABLE=5,PEER_DISARMED=6,PEER_IDENTITY_CHANGED=7,PEER_META_ONLINE=8 };
#if NLP_COMPACT_USB
#define PEER_LOCAL_ID (config.id)
#else
#define PEER_LOCAL_ID NLP_PEER_ID
static_assert(NLP_PEER_ID>=1&&NLP_PEER_ID<=3,"Unsupported local role");
static_assert(NLP_PEER_MASK && !(NLP_PEER_MASK&~0x0E) && !(NLP_PEER_MASK&(1<<NLP_PEER_ID)),"Invalid allowed peers");
#endif
static_assert(NLP_PEER_INTERVAL_MS>=250&&NLP_PEER_INTERVAL_MS<=5000,"Provisioned interval limit");
static_assert(NLP_PEER_PIN>=2&&NLP_PEER_PIN<20&&NLP_PEER_PIN!=8&&NLP_PEER_PIN!=13,"Reserved sample pin");
struct PeerInbound {uint32_t ticket;uint16_t tag;uint8_t seq,op,result;};
static PeerInbound peerIn[4]={};
static uint16_t peerOut[4]={},peerGeneration=0;
static uint32_t peerTicket=0,peerNextAt=0;
static uint8_t peerArmed=0; // 0 disarmed, 1 legacy verified sample, 2 metadata-only
static uint8_t peerAwait=0,peerRound=0,peerSeq=0,peerOp=0;
static uint16_t peerFingerprint[4]={};

static uint8_t peerMetaCount[4]={}; // saturating matched metadata status results per armed session
static uint8_t peerRecord[4]={}; // high nibble state; low bit sample only if state SAMPLE
static bool peerAllowed(uint16_t id){
#if NLP_COMPACT_USB
 return id>=1&&id<=3&&id!=config.id;
#else
 return false
#if NLP_PEER_MASK&2
 ||id==1
#endif
#if NLP_PEER_MASK&4
 ||id==2
#endif
#if NLP_PEER_MASK&8
 ||id==3
#endif
 ;
#endif
}
static bool peerRole(){
#if NLP_COMPACT_USB
 return joined&&config.id>=1&&config.id<=3;
#else
 return config.id==NLP_PEER_ID&&joined;
#endif
}
static bool peerEnabled(){return peerArmed&&peerRole();}
#if NLP_HELPER
static bool peerSampleEnabled(){return peerArmed==1&&peerRole();}
#endif
static uint8_t peerMarker(){return peerArmed==2?255:NLP_PEER_PIN;}
static bool peerBlocked(uint32_t now){return rebootAfterAck||(challengeSource&&!due(now,challengeDeadline))||((ibPhase==1||(!ibPhase&&ioOwner))&&!due(now,ioUntil));}
// Only direct, valid JOIN_CLAIM reports. UID is an identity claim, not cryptographic proof.
#if NLP_HELPER
static void helperReset();
static void helperIdentity(uint16_t);
static void helperSession(uint16_t);
#endif
static void peerObserveIdentity(uint16_t id,const uint8_t* uid){
 if(!peerEnabled()||!peerAllowed(id))return;
 uint16_t fingerprint=crc16(uid,8);if(!fingerprint)fingerprint=1;
 uint16_t old=peerFingerprint[id];
 if(old&&old!=fingerprint){
#if NLP_HELPER
 helperIdentity(id);
#endif
  peerIn[id].tag=0;peerOut[id]=0;peerMetaCount[id]=0;peerRecord[id]=PEER_IDENTITY_CHANGED<<4;
  if(peerAwait==id)peerAwait=0;
 }
 peerFingerprint[id]=fingerprint;
}
static bool peerMap(uint8_t id,int32_t&v,bool directory){
 if(!peerRole()||!peerAllowed(id))return false;
 if(directory){if(!peerFingerprint[id])return false;v=peerFingerprint[id];if(peerOut[id])v|=0x10000UL;return true;}
 v=((uint16_t)peerMarker()<<8)|(peerArmed?peerRecord[id]:(PEER_DISARMED<<4));if(peerArmed==2)v|=(uint32_t)peerMetaCount[id]<<16;return true;
}
static void peerReset(){
#if NLP_HELPER
 helperReset();
#endif
memset(peerFingerprint,0,sizeof(peerFingerprint));memset(peerMetaCount,0,sizeof(peerMetaCount));peerArmed=false;peerAwait=0;peerRound=0;memset(peerRecord,0,sizeof(peerRecord));memset(peerIn,0,sizeof(peerIn));memset(peerOut,0,sizeof(peerOut));peerNextAt=millis()+2000+137*PEER_LOCAL_ID;}
static bool peerPolicy(uint16_t owner,uint8_t a,uint8_t b,uint8_t c,int32_t&v){
 if(!peerRole()||(owner!=PEER_LOCAL_ID&&!peerAllowed(owner))||a||b||c>2)return false;
 if(peerArmed!=c){peerReset();peerArmed=c;}v=peerArmed;return true;
}
static void peerSeed(uint32_t seed){peerTicket=seed?seed:1;peerGeneration=(uint16_t)seed;peerReset();}
static void peerTick(uint32_t now){
 if(!peerEnabled())return;
 if(peerAwait){
  if(!due(now,peerNextAt))return;
  peerRecord[peerAwait]=PEER_TIMEOUT<<4;peerOut[peerAwait]=0;peerFingerprint[peerAwait]=0;if(peerArmed==2)peerIn[peerAwait].tag=0;peerAwait=0;
  peerNextAt=now+NLP_PEER_INTERVAL_MS+37*PEER_LOCAL_ID;return; // do not retry an uncertain read
 }
 if(queueCount||pending||peerBlocked(now)||!due(now,peerNextAt))return;
 do {if(++peerRound>3)peerRound=1;} while(!peerAllowed(peerRound));
 uint8_t op=peerOut[peerRound]?(peerArmed==2?2:1):0; // verify actual peer feature/session first
 if(++peerTicket==0)++peerTicket;
 Frame f=frameHeader(PEER_REQUEST,peerRound,++nextSeq);
 write32(f.b+7,peerTicket);f.b[11]=op;f.b[12]=peerMarker();write16(f.b+13,peerOut[peerRound]);seal(f);
 if(queueFrame(f)){peerAwait=peerRound;peerSeq=f.b[6];peerOp=op;peerRecord[peerAwait]=PEER_PENDING<<4;peerNextAt=now+3000;}
}
static bool peerDiscard(const Frame& f,uint32_t now){
 if(f.b[3]!=PEER_REQUEST&&f.b[3]!=PEER_RESULT)return false;
 if(!peerEnabled()||peerBlocked(now)||f.b[12]!=peerMarker())return true;
 if(f.b[3]==PEER_REQUEST)return !peerAwait||read32(f.b+7)!=peerTicket||due(now,peerNextAt);
 if(peerArmed==2){uint16_t dst=read16(f.b+4);if(!peerAllowed(dst))return true;PeerInbound&r=peerIn[dst];return !r.tag||r.ticket!=read32(f.b+7)||r.seq!=f.b[6]||r.op!=f.b[11];}
 return false;
}
static void peerDispatch(const Frame& f){
 if(!peerEnabled()||read16(f.b+4)!=PEER_LOCAL_ID)return;
 uint16_t src=read16(f.b);uint32_t t=read32(f.b+7);uint8_t op=f.b[11],pin=f.b[12],status=f.b[13],value=f.b[14];
 if(!peerAllowed(src)||!t||pin!=peerMarker()||(op&&op!=(peerArmed==2?2:1)))return;
 uint16_t tag=read16(f.b+13);
 if(f.b[3]==PEER_REQUEST){
  if(peerBlocked(millis())||queueCount>=QUEUE_SIZE-2)return;
  PeerInbound&r=peerIn[src];bool repeat=r.tag&&r.ticket==t;
  if(repeat&&(r.seq!=f.b[6]||r.op!=op))return;
  if(!op){
   if(tag)return;
   if(!repeat){
    if(peerArmed==2&&r.tag&&(int32_t)(t-r.ticket)<=0)return;
#if NLP_HELPER
 helperSession(src);
#endif
 if(++peerGeneration==0)++peerGeneration;r.tag=peerGeneration;}
   tag=r.tag; // new HELLO creates a fresh visible session tag; not a secret
  }else{
   if(!r.tag||tag!=r.tag)return;
   if(!repeat){
    if((int32_t)(t-r.ticket)<=0)return; // old ticket never samples
    if(op==2){r.result=1;} // metadata availability, never a GPIO sample
    else{r.result=2;if(ioMode[pin]==IN||ioMode[pin]==PULLUP)r.result=digitalRead(pin)?1:0;}
   }
   tag=r.result==2?256:r.result; // wire status/value: 01 00 unavailable; 00 0/1 sample
  }
  r.ticket=t;r.op=op;r.seq=f.b[6];
  Frame reply=frameHeader(PEER_RESULT,src,f.b[6]);
  write32(reply.b+7,t);reply.b[11]=op;reply.b[12]=pin;write16(reply.b+13,tag);seal(reply);queueFrame(reply);
  return;
 }
 if(src!=peerAwait||t!=peerTicket||f.b[6]!=peerSeq||op!=peerOp||due(millis(),peerNextAt))return;
 if((!op&&!tag)||(op==1&&(status>1||value>1||(status&&value)))||(op==2&&tag!=1))return;
 if(op){if(op==2&&peerMetaCount[src]!=255)++peerMetaCount[src];peerRecord[src]=op==2?(PEER_META_ONLINE<<4):((status?PEER_UNAVAILABLE:PEER_SAMPLE)<<4|value);peerNextAt=millis()+NLP_PEER_INTERVAL_MS+37*PEER_LOCAL_ID;}
 else {peerOut[src]=tag;peerRecord[src]=PEER_CAPABLE<<4;--peerRound;peerNextAt=millis()+8;} // finish cold handshake on same peer before round robin
 peerAwait=0;
}

