#include <stdint.h>
#include <stdio.h>
#include <assert.h>
static uint16_t old_step(uint16_t crc,uint8_t b){crc^=uint16_t(b)<<8;for(int j=0;j<8;j++)crc=(crc&0x8000)?uint16_t((crc<<1)^0x1021):uint16_t(crc<<1);return crc;}
static uint16_t new_step(uint16_t crc,uint8_t b){uint8_t x=(uint8_t)(crc>>8)^b;x^=x>>4;return (uint16_t)((crc<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x);}
int main(){
 for(uint32_t c=0;c<=65535;c++)for(unsigned b=0;b<256;b++)assert(old_step(c,b)==new_step(c,b));
 uint16_t c=0xffff;for(char x:"123456789"){if(x)c=new_step(c,x);}assert(c==0x29b1);puts("CRC16 exhaustive transitions: 16777216/16777216 PASS");
}
