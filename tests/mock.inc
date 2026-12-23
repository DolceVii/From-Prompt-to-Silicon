static uint8_t TWCR,TWDR,twi_state,twi_error,twi_slarw,twi_sendStop,twi_inRepStart,twi_masterBufferIndex,twi_masterBufferLength;
static uint8_t twi_masterBuffer[32];static uint32_t twi_timeout_us,now;
static bool twi_do_reset_on_timeout,timeoutFlag;
static unsigned readyCount,collisionCount,completeCount,timeoutCalls;static unsigned readyDelay,collisionDelay,completeDelay;static uint8_t errorCase;
static uint32_t micros(){now++;
 if(TWCR&_BV(TWWC)){if(++collisionCount>=collisionDelay)TWCR&=~_BV(TWWC);}
 else if(!(TWCR&_BV(TWINT))&&twi_state!=TWI_READY){if(++readyCount>=readyDelay)twi_state=TWI_READY;}
 else if((TWCR&_BV(TWINT))&&(twi_state==TWI_MRX||twi_state==TWI_MTX)){
  if(++completeCount>=completeDelay){
   if(twi_state==TWI_MRX){unsigned count=twi_masterBufferLength+1;if(errorCase==TW_MT_SLA_NACK)count=0;else if(errorCase==TW_MT_DATA_NACK)count/=2;for(unsigned i=0;i<count&&i<32;i++)twi_masterBuffer[i]=uint8_t(0x20+i);twi_masterBufferIndex=count;}
   twi_error=errorCase;twi_state=TWI_READY;
  }
 }
 return now;
}
static void twi_handleTimeout(bool reset){timeoutCalls++;timeoutFlag=true;if(reset){twi_state=TWI_READY;TWCR=0;twi_inRepStart=0;}}
static void setup(unsigned initial,unsigned collision,unsigned completion,bool repeat,bool reset,uint8_t err){
 TWCR=repeat?_BV(TWWC):0;TWDR=0;twi_state=initial?TWI_MTX:TWI_READY;twi_error=255;twi_slarw=twi_sendStop=twi_masterBufferIndex=twi_masterBufferLength=0;twi_inRepStart=repeat;
 memset(twi_masterBuffer,0,32);twi_timeout_us=8;now=0;twi_do_reset_on_timeout=reset;timeoutFlag=false;readyCount=collisionCount=completeCount=timeoutCalls=0;readyDelay=initial;collisionDelay=collision;completeDelay=completion;errorCase=err;
}
