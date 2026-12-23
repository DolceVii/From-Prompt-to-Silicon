#ifndef NLP_MAC_H
#define NLP_MAC_H
#include <stdint.h>
#include <stddef.h>
// XTEA-CBC-MAC, 64-bit tag. Length-prefixed domain separates messages.
// Experimental lab authentication, not a production security certification.
static inline uint32_t macRd32(const uint8_t*p){
 return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
}
static inline void macWr32(uint8_t*p,uint32_t v){
 p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;
}
static __attribute__((noinline)) void nlp_xtea(uint32_t *a,uint32_t *b,const uint32_t k[4]){
  uint32_t v0=*a,v1=*b,sum=0;
  for(uint8_t i=0;i<64;i++){
    uint8_t idx=(i&1)?(sum>>11)&3:sum&3;
    v0+=(((v1<<4)^(v1>>5))+v1)^(sum+k[idx]);
    uint32_t t=v0;v0=v1;v1=t;
    if(!(i&1))sum+=0x9E3779B9UL;
  }
  *a=v0;*b=v1;
}
static void nlp_mac(const uint8_t *key,const uint8_t *data,uint16_t len,uint8_t tag[8]){
 uint32_t k[4];for(uint8_t i=0;i<4;i++)k[i]=macRd32(key+4*i);
 uint32_t a=0x4E4C5032UL,b=len;nlp_xtea(&a,&b,k);
 while(len>=8){a^=macRd32(data);b^=macRd32(data+4);nlp_xtea(&a,&b,k);data+=8;len-=8;}
 if(len){uint8_t tail[8]={0};for(uint8_t i=0;i<len;i++)tail[i]=data[i];a^=macRd32(tail);b^=macRd32(tail+4);nlp_xtea(&a,&b,k);}
 macWr32(tag,a);macWr32(tag+4,b);
}
#endif
