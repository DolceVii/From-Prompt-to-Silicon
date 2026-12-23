struct {uint16_t id=NLP_PEER_ID;} config;
bool joined=true,pending=false,rebootAfterAck=false;
uint16_t challengeSource=0,ioOwner=0;
uint32_t challengeDeadline=0,ioUntil=0;
uint8_t ibPhase=0,ioMode[20]={},nextSeq=0,queueCount=0;
enum {FREE,IN,PULLUP,OUT};
const uint8_t QUEUE_SIZE=8;unsigned samples=0;uint8_t level=0;
std::vector<Frame> frames;
static bool queueFrame(const Frame&f){if(queueCount>=QUEUE_SIZE)return false;frames.push_back(f);queueCount++;if(f.b[3]==77)trackRequest(f);return true;}
static Frame makeFrame(uint8_t kind,uint16_t dst,uint8_t seq,uint8_t,uint8_t,uint8_t,uint8_t,uint32_t){return req(config.id,dst,seq,0,0,0,0,kind);}
static Frame frameHeader(uint8_t kind,uint16_t dst,uint8_t seq){return makeFrame(kind,dst,seq,0,0,0,0,0);}
static bool peerMap(uint8_t id,int32_t&v,bool directory=false);
static uint8_t digitalRead(uint8_t p){assert(p==NLP_PEER_PIN);samples++;return level;}
#include "peer_body.inc"
static void receive(const Frame&f){if(valid(f))peerDispatch(f);}
static void reset(uint32_t seed){joined=true;config.id=NLP_PEER_ID;pending=false;rebootAfterAck=false;challengeSource=ioOwner=0;challengeDeadline=ioUntil=0;ibPhase=0;nextSeq=0;memset(ioMode,0,sizeof(ioMode));ioMode[NLP_PEER_PIN]=IN;samples=0;frames.clear();queueCount=0;peerSeed(seed);assert(!peerArmed);int32_t v=-1;assert(peerPolicy(armGateway,0,0,1,v)&&v==1&&peerArmed);}
static Frame pop(){assert(queueCount&&frames.size());Frame f=frames.front();frames.erase(frames.begin());queueCount--;return f;}


