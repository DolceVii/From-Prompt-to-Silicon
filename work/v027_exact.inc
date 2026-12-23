static uint16_t crc16Update(uint16_t crc,const uint8_t *p,uint8_t n) {
  while(n--) {
    uint8_t x=(uint8_t)(crc>>8)^*p++;x^=x>>4;
    crc=(uint16_t)((crc<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x);
  }
  return crc;
}
static uint16_t crc16(const uint8_t *p,uint8_t n){return crc16Update(0xFFFF,p,n);}

static uint32_t ioBaud(uint8_t n){return n<=4?(1200UL<<n):0;}
static uint32_t ioSpiRate(uint8_t n){return n<=4?(125000UL<<n):0;}
