#include <stdint.h>
#include <assert.h>
#include <stdio.h>
// Isolate exact decoder (the transport wrapper is unused here).
static int8_t ioI2cTransfer(uint8_t,uint8_t*,uint8_t&,uint8_t){return -1;}
namespace newer {
#include "../NLP_BUS_v041/NLP_RTC.h"
}
namespace old {
struct WireMock {void clearWireTimeoutFlag(){}void beginTransmission(uint8_t){}void write(uint8_t){}int endTransmission(bool){return 1;}bool getWireTimeoutFlag(){return false;}int requestFrom(uint8_t,uint8_t,uint8_t){return 0;}int read(){return 0;}}Wire;
#include "baseline_rtc.h"
}
static uint8_t bcd(unsigned n){return (n/10<<4)|(n%10);}
static unsigned dec(uint8_t n){return (n>>4)*10+(n&15);}
static void eq(uint8_t*r,uint8_t status){uint32_t t=0;uint8_t x[3]={};bool a=old::rtcDecode(r,status,t),b=newer::rtcDecode(r,status,x);assert(a==b);if(a)assert(t==dec(x[0])*3600UL+dec(x[1])*60UL+dec(x[2]));}
int main(){uint8_t r[]={0x59,0x59,0x23,7,0x31,0x12,0x99};for(unsigned y=0;y<100;y++)for(unsigned m=1;m<=12;m++)for(unsigned d=1;d<=31;d++){r[6]=bcd(y);r[5]=bcd(m);r[4]=bcd(d);eq(r,0);}r[4]=r[5]=1;r[6]=0;
 for(unsigned h=0;h<256;h++){r[2]=h;eq(r,0);}r[2]=0x23;
 for(unsigned i=0;i<7;i++){uint8_t prior=r[i];for(unsigned b=0;b<256;b++){r[i]=b;eq(r,0);eq(r,0x80);}r[i]=prior;}
 puts("BCD common decoder exact equivalence 37,200 dates + all 256 hour encodings + 3,584 field/OSF vectors PASS");}
