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
 for(uint8_t i=0;i<32;i++){
  v0+=(((v1<<4)^(v1>>5))+v1)^(sum+k[sum&3]);
  sum+=0x9E3779B9UL;
  v1+=(((v0<<4)^(v0>>5))+v0)^(sum+k[(sum>>11)&3]);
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
// Exact 18-byte ENTR MAC only: equivalent to nlp_mac with big-endian UID,
// nonce, source and literal ENTR. Same 64-bit tag, no shortened comparison.
static bool nlp_enter_verify(const uint8_t *auth,uint64_t uid,uint32_t nonce,uint16_t from,const uint8_t *expected){
 uint32_t k[4];for(uint8_t i=0;i<4;i++)k[i]=macRd32(auth+4*i);
 uint32_t a=0x4E4C5032UL,b=18;nlp_xtea(&a,&b,k);
 a^=(uint32_t)(uid>>32);b^=(uint32_t)uid;nlp_xtea(&a,&b,k);
 a^=nonce;b^=((uint32_t)from<<16)|0x454EUL;nlp_xtea(&a,&b,k);
 a^=0x54520000UL;nlp_xtea(&a,&b,k);
 uint32_t diff=(a^macRd32(expected))|(b^macRd32(expected+4));return diff==0;
}
#endif
