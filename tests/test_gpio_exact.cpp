#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
enum {FREE=0,IN=1,PULLUP=2,OUT=3,OD=4,IO_WRITE=3,IO_READ=4,IO_PORT=5,INPUT=0,OUTPUT=1};
uint8_t ioMode[20],values[20];unsigned reads,writes,readsExpected,writesExpected;uint8_t sampleOrder[8];
static bool ioPin(uint8_t p){return p>=2&&p<20&&p!=8&&p!=13;}
static uint8_t digitalRead(uint8_t p){assert(ioPin(p));sampleOrder[reads++]=p;return values[p];}
static void digitalWrite(uint8_t p,uint8_t v){assert(ioPin(p));writes++;values[p]=v;}
static void pinMode(uint8_t p,uint8_t v){assert(ioPin(p));writes++;values[p]=v;}
#include "../work/io_gpio_actual.inc"
int main(){
 unsigned total=0;
 for(unsigned a=0;a<256;a++)for(unsigned b=0;b<256;b++)for(unsigned mode=0;mode<=7;mode++){
   memset(ioMode,mode,sizeof(ioMode));for(unsigned p=0;p<20;p++)values[p]=p&1;
   reads=writes=0;bool rd=a&128;unsigned group=a&127;bool valid=group<=2;uint8_t expected=0;
   unsigned n=0;if(valid)for(unsigned i=0;i<8;i++)if(b&(1<<i)){unsigned p=group*8+i;valid&=ioPin(p)&&(rd?(mode>=1&&mode<=4):mode==OUT);n++;if(rd&&(p&1))expected|=1<<i;}
   if(!rd)expected=0x5a&b;
   uint8_t v=0x11;assert(ioGPIO(IO_PORT,a,b,0x5a,v,true)==valid);assert(reads==0&&writes==0&&v==0x11);
   assert(ioGPIO(IO_PORT,a,b,0x5a,v,false)==valid);
   if(valid){assert(v==expected&&reads==(rd?n:0)&&writes==(rd?0:n));for(unsigned i=1;i<reads;i++)assert(sampleOrder[i-1]<sampleOrder[i]);}
   else assert(reads==0&&writes==0&&v==0x11);
   total++;
 }
 printf("Exact source ioGPIO: %u exhaustive group/mask/mode cases passed\n",total);
}
