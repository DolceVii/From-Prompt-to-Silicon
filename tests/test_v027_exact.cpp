#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#ifdef _MSC_VER
#define __attribute__(x)
#endif
#include "../NLP_BUS_v041/NLP_MAC.h"
#include "../work/v027_exact.inc"
static uint32_t rng=0x9e3779b9;static uint32_t random32(){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
static uint16_t oldCRC(const uint8_t* d,uint8_t n){uint16_t c=0xffff;while(n--){c^=(uint16_t)*d++<<8;for(int i=0;i<8;i++)c=(uint16_t)((c<<1)^((c&0x8000)?0x1021:0));}return c;}
int main(){
 for(uint32_t n=0;n<50000;n++){
  uint8_t synthetic[16],msg[18],expected[8];for(auto& x:synthetic)x=(uint8_t)random32();for(unsigned i=0;i<14;i++)msg[i]=(uint8_t)random32();memcpy(msg+14,"ENTR",4);
  uint64_t uid=((uint64_t)macRd32(msg)<<32)|macRd32(msg+4);uint32_t nonce=macRd32(msg+8);uint16_t from=(msg[12]<<8)|msg[13];
  nlp_mac(synthetic,msg,18,expected);assert(nlp_enter_verify(synthetic,uid,nonce,from,expected));
  if(n<1000)for(uint8_t bit=0;bit<64;bit++){expected[bit>>3]^=1<<(bit&7);assert(!nlp_enter_verify(synthetic,uid,nonce,from,expected));expected[bit>>3]^=1<<(bit&7);}
  uint8_t buf[36];for(auto& x:buf)x=(uint8_t)random32();uint8_t len=random32()%33;assert(crc16Update(crc16(buf,4),buf+4,len)==oldCRC(buf,len+4));
 }
 for(unsigned n=0;n<256;n++){uint32_t baud[]={1200,2400,4800,9600,19200},spi[]={125000,250000,500000,1000000,2000000};assert(ioBaud(n)==(n<5?baud[n]:0));assert(ioSpiRate(n)==(n<5?spi[n]:0));}
 puts("50,000 exact ENTR MAC vectors; 64,000 corrupted tags rejected; 50,000 CRC split vs bitwise vectors; all 256 UART/SPI selectors PASS");
}
