#include "../d8_transfer.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static uint8_t bytes[D8_RX_MAX];static uint32_t used=0;static bool fail_write=false;
static bool begin(void* ctx,uint32_t len){(void)ctx;used=0;return len<=sizeof(bytes);}
static bool write_bytes(void* ctx,const uint8_t* b,size_t n){(void)ctx;if(fail_write||n>sizeof(bytes)-used)return false;memcpy(bytes+used,b,n);used+=(uint32_t)n;return true;}
static bool finish(void* ctx,uint32_t len,const uint8_t digest[32]){(void)ctx;uint8_t actual[32];D8Sha s;d8_sha_init(&s);d8_sha_update(&s,bytes,used);d8_sha_final(&s,actual);return used==len&&!memcmp(bytes,"\x7f" "ELF",4)&&d8_equal(actual,digest,32);}
static uint16_t crc(const uint8_t* b,size_t n){uint16_t c=0xffff;while(n--){c^=(uint16_t)*b++<<8;for(int i=0;i<8;i++)c=(uint16_t)(c&0x8000?(c<<1)^0x1021:c<<1);}return c;}
int main(int argc,char** argv){
 if(argc==2&&strcmp(argv[1],"sha-vector")==0){D8Sha s;uint8_t out[32];d8_sha_init(&s);d8_sha_update(&s,(const uint8_t*)"abc",3);d8_sha_final(&s,out);for(int i=0;i<32;i++)printf("%02x",out[i]);puts("");return 0;}
 if(argc<4||argc>5)return 2;
 fail_write=argc==5;FILE* f=fopen(argv[1],"rb");assert(f);uint8_t pair[48];assert(fread(pair,1,48,f)==48&&fgetc(f)==EOF);fclose(f);
 D8Receiver r;d8_receiver_init(&r,pair,(D8Storage){begin,write_bytes,finish,NULL});d8_wipe(pair,sizeof(pair));
 f=fopen(argv[2],"rb");assert(f);int c;uint8_t b[161];
 while((c=fgetc(f))!=EOF){assert(c==0xd5);int n=fgetc(f);assert(n>=12&&n<=158);b[0]=(uint8_t)n;assert(fread(b+1,1,(size_t)n+2,f)==(size_t)n+2);if(crc(b,(size_t)n+1)!=((uint16_t)b[n+2]<<8|b[n+1]))continue;if(b[1]!=D8_RX_OP||memcmp(b+2,D8_RX_UID,11))continue;d8_receiver_feed(&r,b+13,(size_t)n-12);}
 fclose(f);printf("%u %lu %lu\n",(unsigned)r.status,(unsigned long)r.done,(unsigned long)r.rejected);
 if(r.status==D8_VERIFIED){f=fopen(argv[3],"wb");assert(f);assert(fwrite(bytes,1,used,f)==used);fclose(f);}
 d8_wipe(&r,sizeof(r));return 0;
}
