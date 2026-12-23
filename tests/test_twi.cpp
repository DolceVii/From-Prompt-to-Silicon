#include "constants.h"
namespace old {
#include "mock.inc"
#include "old_twi.inc"
}
namespace newer {
#include "mock.inc"
#include "new_twi.inc"
}
int main(){unsigned checks=0;const uint8_t err[]={0xff,TW_MT_SLA_NACK,TW_MT_DATA_NACK,0x38};const unsigned delays[]={0,1,7,9,99};
 for(auto init:delays)for(auto collision:delays)for(auto done:delays)for(unsigned repeat=0;repeat<2;repeat++)for(unsigned reset=0;reset<2;reset++)for(auto e:err)for(unsigned stop=0;stop<2;stop++)for(unsigned read=0;read<2;read++)for(unsigned n=1;n<=32;n+=5){
  old::setup(init,collision,done,repeat,reset,e);newer::setup(init,collision,done,repeat,reset,e);uint8_t d1[32],d2[32];for(unsigned i=0;i<32;i++)d1[i]=d2[i]=i+3;
  uint8_t a=read?old::twi_readFrom(0x27,d1,n,stop):old::twi_writeTo(0x27,d1,n,1,stop);uint8_t b=read?newer::twi_readFrom(0x27,d2,n,stop):newer::twi_writeTo(0x27,d2,n,1,stop);
  assert(a==b&&!memcmp(d1,d2,32)&&!memcmp(old::twi_masterBuffer,newer::twi_masterBuffer,32));assert(old::twi_state==newer::twi_state&&old::twi_error==newer::twi_error&&old::timeoutFlag==newer::timeoutFlag&&old::timeoutCalls==newer::timeoutCalls&&old::TWCR==newer::TWCR&&old::TWDR==newer::TWDR&&old::twi_inRepStart==newer::twi_inRepStart&&old::twi_masterBufferIndex==newer::twi_masterBufferIndex);checks++;
 }
 printf("Shared TWI start/wait exact %u mocked combinations PASS (master reads/writes, repeated start, timeout, NACK, arbitration state)\n",checks);}
