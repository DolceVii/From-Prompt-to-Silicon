/* Durable relay journal. Separate from node config/bootloader EEPROM. Host test
 * uses byte-array callbacks; AVR implementation uses reserved helper-only area.
 * CRC detects tears; arm MAC is re-checked by caller on each reboot. */
#include <stdint.h>
#include <string.h>
#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif
#define JLEN 28
#define VALID 0xa7
typedef uint8_t (*rd_cb)(uint16_t,void*);
typedef int (*wr_cb)(uint16_t,uint8_t,void*);
static uint8_t check(const uint8_t*p){uint16_t c=0xffff;for(uint8_t j=1;j<26;j++){c^=(uint16_t)p[j]<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(uint16_t)((c<<1)^0x1021):(uint16_t)(c<<1);}return p[0]==VALID&&p[3]>=1&&p[3]<=6&&p[1]+p[2]&&((uint16_t)p[26]<<8|p[27])==c;}
static void seal(uint8_t*p){uint16_t c=0xffff;for(uint8_t j=1;j<26;j++){c^=(uint16_t)p[j]<<8;for(uint8_t i=0;i<8;i++)c=c&0x8000?(uint16_t)((c<<1)^0x1021):(uint16_t)(c<<1);}p[0]=VALID;p[26]=(uint8_t)(c>>8);p[27]=(uint8_t)c;}
static uint16_t generation(const uint8_t*p){return (uint16_t)p[1]<<8|p[2];}
EXPORT int journal_load(rd_cb rd,void*ctx,const uint8_t*plan,uint8_t*out){uint8_t a[JLEN],b[JLEN];for(uint8_t i=0;i<JLEN;i++){a[i]=rd(i,ctx);b[i]=rd(JLEN+i,ctx);}uint8_t va=check(a)&&!memcmp(a+4,plan,8),vb=check(b)&&!memcmp(b+4,plan,8);if(!va&&!vb)return -1;if(va&&vb&&generation(a)==generation(b)&&memcmp(a,b,JLEN))return -2;int n=(!vb||(va&&generation(a)>=generation(b)))?0:1;memcpy(out,n?b:a,JLEN);return n;}
/* Payload layout: generation[1:3], phase[3], plan[4:12], nonce[12:16],
 * signed host arm MAC[16:24], attempt count[24], outcome flags[25]. */
EXPORT int journal_save(rd_cb rd,wr_cb wr,void*ctx,uint8_t*state){uint8_t last[JLEN],checkbuf[JLEN];int n=journal_load(rd,ctx,state+4,last);if(n==-2)return 0;uint16_t g=n<0?1:generation(last)+1;if(!g||g==0xffff)return 0;state[1]=(uint8_t)(g>>8);state[2]=(uint8_t)g;seal(state);uint16_t off=n==0?JLEN:0;if(!wr(off,0,ctx))return 0;for(uint8_t i=1;i<JLEN;i++)if(!wr(off+i,state[i],ctx))return 0;if(!wr(off,VALID,ctx))return 0;return journal_load(rd,ctx,state+4,checkbuf)>=0&&!memcmp(state,checkbuf,JLEN);}
