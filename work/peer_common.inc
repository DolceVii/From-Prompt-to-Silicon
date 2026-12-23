struct Frame {uint8_t b[17];};
static unsigned nowMs=0;
static uint16_t read16(const uint8_t*p){return (uint16_t(p[0])<<8)|p[1];}
static uint32_t read32(const uint8_t*p){return (uint32_t(p[0])<<24)|(uint32_t(p[1])<<16)|(uint32_t(p[2])<<8)|p[3];}
static void write16(uint8_t*p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void write32(uint8_t*p,uint32_t v){p[0]=v>>24;p[1]=v>>16;p[2]=v>>8;p[3]=v;}
static uint16_t crc16(const uint8_t*p,uint8_t n){uint16_t c=0xffff;while(n--){uint8_t x=(c>>8)^*p++;x^=x>>4;c=(c<<8)^((uint16_t)x<<12)^((uint16_t)x<<5)^x;}return c;}
static void seal(Frame&f){write16(f.b+15,crc16(f.b,15));}
static bool valid(const Frame&f){return f.b[2]==2&&read16(f.b+15)==crc16(f.b,15);}
static bool due(uint32_t n,uint32_t t){return int32_t(n-t)>=0;}
static uint32_t millis(){return nowMs;}
static Frame req(uint16_t source,uint16_t dest,uint8_t seq,uint32_t t,uint8_t op,uint8_t pin,uint16_t field,uint8_t kind=77){
 Frame f={};write16(f.b,source);write16(f.b+4,dest);f.b[2]=2;f.b[3]=kind;f.b[6]=seq;write32(f.b+7,t);f.b[11]=op;f.b[12]=pin;write16(f.b+13,field);seal(f);return f;
}
