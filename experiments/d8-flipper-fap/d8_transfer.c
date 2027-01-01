#include "d8_transfer.h"
#include <string.h>
/* FIPS 180-4 SHA-256 and RFC 2104 HMAC; bounded to the proof-of-concept file size. */
static const uint32_t K[64]={
 0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
 0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
 0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
 0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
 0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
 0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
 0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
 0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2};
static uint32_t rr(uint32_t x,unsigned n){return (x>>n)|(x<<(32u-n));}
static uint32_t be(const uint8_t* b){return ((uint32_t)b[0]<<24)|((uint32_t)b[1]<<16)|((uint32_t)b[2]<<8)|b[3];}
static uint32_t le(const uint8_t* b){return (uint32_t)b[0]|((uint32_t)b[1]<<8)|((uint32_t)b[2]<<16)|((uint32_t)b[3]<<24);}
static void block(D8Sha* s){
 uint32_t w[64];for(unsigned i=0;i<16;i++)w[i]=be(s->block+4*i);
 for(unsigned i=16;i<64;i++){uint32_t a=w[i-15],b=w[i-2];w[i]=w[i-16]+(rr(a,7)^rr(a,18)^(a>>3))+w[i-7]+(rr(b,17)^rr(b,19)^(b>>10));}
 uint32_t a=s->h[0],b=s->h[1],c=s->h[2],d=s->h[3],e=s->h[4],f=s->h[5],g=s->h[6],h=s->h[7];
 for(unsigned i=0;i<64;i++){uint32_t t=h+(rr(e,6)^rr(e,11)^rr(e,25))+((e&f)^(~e&g))+K[i]+w[i];uint32_t u=(rr(a,2)^rr(a,13)^rr(a,22))+((a&b)^(a&c)^(b&c));h=g;g=f;f=e;e=d+t;d=c;c=b;b=a;a=t+u;}
 s->h[0]+=a;s->h[1]+=b;s->h[2]+=c;s->h[3]+=d;s->h[4]+=e;s->h[5]+=f;s->h[6]+=g;s->h[7]+=h;
 d8_wipe(w,sizeof(w));
}
void d8_sha_init(D8Sha* s){static const uint32_t iv[8]={0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19};memset(s,0,sizeof(*s));memcpy(s->h,iv,sizeof(iv));}
void d8_sha_update(D8Sha* s,const uint8_t* b,size_t n){s->length+=(uint32_t)n;while(n){size_t k=64-s->used;if(k>n)k=n;memcpy(s->block+s->used,b,k);s->used+=k;b+=k;n-=k;if(s->used==64){block(s);s->used=0;}}}
void d8_sha_final(D8Sha* s,uint8_t out[32]){
 uint64_t bits=(uint64_t)s->length*8;uint8_t pad[64]={0x80};size_t n=s->used<56?56-s->used:120-s->used;
 d8_sha_update(s,pad,n);uint8_t len[8];for(unsigned i=0;i<8;i++)len[7-i]=(uint8_t)(bits>>(8*i));d8_sha_update(s,len,8);
 for(unsigned i=0;i<8;i++){out[4*i]=(uint8_t)(s->h[i]>>24);out[4*i+1]=(uint8_t)(s->h[i]>>16);out[4*i+2]=(uint8_t)(s->h[i]>>8);out[4*i+3]=(uint8_t)s->h[i];}d8_wipe(s,sizeof(*s));
}
void d8_wipe(void* p,size_t n){volatile uint8_t* b=p;while(n--)*b++=0;}
bool d8_equal(const uint8_t* a,const uint8_t* b,size_t n){uint8_t v=0;while(n--)v|=*a++^*b++;return !v;}
void d8_hmac(const uint8_t key[32],const uint8_t* b,size_t n,uint8_t out[32]){
 uint8_t pad[64],inner[32];D8Sha s;for(unsigned i=0;i<64;i++)pad[i]=(i<32?key[i]:0)^0x36;d8_sha_init(&s);d8_sha_update(&s,pad,64);d8_sha_update(&s,(const uint8_t*)"D8FAP1",6);d8_sha_update(&s,b,n);d8_sha_final(&s,inner);
 for(unsigned i=0;i<64;i++){pad[i]=(i<32?key[i]:0)^0x5c;}
 d8_sha_init(&s);d8_sha_update(&s,pad,64);d8_sha_update(&s,inner,32);d8_sha_final(&s,out);d8_wipe(pad,sizeof(pad));d8_wipe(inner,sizeof(inner));
}
void d8_receiver_init(D8Receiver* r,const uint8_t pair[D8_RX_PAIR],D8Storage storage){memset(r,0,sizeof(*r));memcpy(r->key,pair,32);memcpy(r->nonce,pair+32,16);r->storage=storage;r->status=D8_READY;}
void d8_receiver_feed(D8Receiver* r,const uint8_t* p,size_t n){
 if(r->status==D8_VERIFIED||r->status==D8_FAILED)return;
 if(n<49||n>146||!d8_equal(p+1,r->nonce,16)){r->rejected++;return;}
 uint8_t tag[32];d8_hmac(r->key,p,n-32,tag);bool authentic=d8_equal(tag,p+n-32,32);d8_wipe(tag,sizeof(tag));if(!authentic){r->rejected++;return;}
 if(p[0]==1&&n==85){uint32_t len=le(p+17);if(len<4||len>D8_RX_MAX){r->rejected++;return;}
  if(r->status==D8_RECEIVING){if(len!=r->length||!d8_equal(p+21,r->digest,32))r->rejected++;return;}
  if(!r->storage.begin(r->storage.ctx,len)){r->status=D8_FAILED;return;}
  r->length=len;memcpy(r->digest,p+21,32);r->status=D8_RECEIVING;return;
 }
 if(r->status!=D8_RECEIVING){r->rejected++;return;}
 if(p[0]==2&&n>=55){uint32_t off=le(p+17);uint8_t len=p[21];
  if(!len||len>D8_RX_CHUNK||n!=(size_t)54+len||off>r->length||len>r->length-off){r->rejected++;return;}
  if(off<r->done){if(len>r->done-off)r->rejected++;return;} // Already committed prefix; never rewrite.
  if(off!=r->done){r->rejected++;return;} // Retry later from the missing offset.
  if(!r->storage.write(r->storage.ctx,p+22,len)){r->status=D8_FAILED;return;}r->done+=len;return;
 }
 if(p[0]==3&&n==49){if(r->done!=r->length){r->rejected++;return;}r->status=r->storage.verify_commit(r->storage.ctx,r->length,r->digest)?D8_VERIFIED:D8_FAILED;return;}
 r->rejected++;
}
