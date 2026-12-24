/* Πειραματική σύγκριση μεγέθους Chaskey-12 (ISO/IEC 29192-6).
   Ίδιο streaming API για benchmark, όχι wire-compatible με AES-CMAC. */
#include "cmac.h"
#include <string.h>
#define R(x,n) ((uint32_t)((x)<<(n))|((x)>>(32-(n))))
static void perm(uint8_t *s){
 uint32_t v[4];memcpy(v,s,16);
 for(uint8_t i=0;i<12;i++){
  v[0]+=v[1];v[1]=R(v[1],5)^v[0];v[0]=R(v[0],16);
  v[2]+=v[3];v[3]=R(v[3],8)^v[2];
  v[0]+=v[3];v[3]=R(v[3],13)^v[0];
  v[2]+=v[1];v[1]=R(v[1],7)^v[2];v[2]=R(v[2],16);
 }
 memcpy(s,v,16);
}
static void dbl(uint8_t*k){uint8_t carry=0;for(uint8_t i=0;i<16;i++){
 uint8_t next=k[i]>>7;k[i]=(uint8_t)((k[i]<<1)|carry);carry=next;
 }if(carry)k[0]^=0x87;}
static void consume(nlp_cmac*c){for(uint8_t i=0;i<16;i++)c->state[i]^=c->block[i];perm(c->state);c->used=0;}
void nlp_cmac_init(nlp_cmac*c,const uint8_t*k){memcpy(c->key,k,16);memcpy(c->state,k,16);c->used=0;}
void nlp_cmac_add(nlp_cmac*c,const uint8_t*p,uint16_t n){while(n--){if(c->used==16)consume(c);c->block[c->used++]=*p++;}}
void nlp_cmac_final(nlp_cmac*c,uint8_t*tag){
 dbl(c->key);if(c->used!=16){dbl(c->key);c->block[c->used++]=1;while(c->used<16)c->block[c->used++]=0;}
 for(uint8_t i=0;i<16;i++)c->block[i]^=c->key[i];
 consume(c);for(uint8_t i=0;i<16;i++)tag[i]=c->state[i]^c->key[i];memset(c,0,sizeof(*c));
}
uint8_t nlp_tag_equal(const uint8_t*a,const uint8_t*b){uint8_t d=0;for(uint8_t i=0;i<16;i++)d|=a[i]^b[i];return d==0;}
