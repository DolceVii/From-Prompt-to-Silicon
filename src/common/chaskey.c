/* Chaskey-12 (ISO/IEC 29192-6), για αυθεντικοποίηση firmware.
   128-bit tag. Δεν είναι wire-compatible με AES-CMAC. */
#include "mac.h"
#include <string.h>
#define R(x,n) ((uint32_t)((x)<<(n))|((x)>>(32-(n))))
static void perm(uint8_t *s){
 uint32_t a,b,c,d;memcpy(&a,s,4);memcpy(&b,s+4,4);memcpy(&c,s+8,4);memcpy(&d,s+12,4);
 for(uint8_t i=0;i<12;i++){
  a+=b;b=R(b,5)^a;a=R(a,16);
  c+=d;d=R(d,8)^c;
  a+=d;d=R(d,13)^a;
  c+=b;b=R(b,7)^c;c=R(c,16);
 }
 memcpy(s,&a,4);memcpy(s+4,&b,4);memcpy(s+8,&c,4);memcpy(s+12,&d,4);
}
static void dbl(uint8_t*k){uint8_t carry=0;for(uint8_t i=0;i<16;i++){
 uint8_t next=k[i]>>7;k[i]=(uint8_t)((k[i]<<1)|carry);carry=next;
 }if(carry)k[0]^=0x87;}
static void consume(nlp_mac*c){for(uint8_t i=0;i<16;i++)c->state[i]^=c->block[i];perm(c->state);c->used=0;}
void nlp_mac_init(nlp_mac*c,const uint8_t*k){memcpy(c->key,k,16);memcpy(c->state,k,16);c->used=0;}
void nlp_mac_add(nlp_mac*c,const uint8_t*p,uint16_t n){while(n--){if(c->used==16)consume(c);c->block[c->used++]=*p++;}}
void nlp_mac_final(nlp_mac*c,uint8_t*tag){
 dbl(c->key);if(c->used!=16){dbl(c->key);c->block[c->used++]=1;while(c->used<16)c->block[c->used++]=0;}
 for(uint8_t i=0;i<16;i++)c->block[i]^=c->key[i];
 consume(c);for(uint8_t i=0;i<16;i++)tag[i]=c->state[i]^c->key[i];memset(c,0,sizeof(*c));
}
uint8_t nlp_tag_equal(const uint8_t*a,const uint8_t*b){uint8_t d=0;for(uint8_t i=0;i<16;i++)d|=a[i]^b[i];return d==0;}
