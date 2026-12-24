#include "protocol.h"
uint16_t nlp_crc(const uint8_t *p, uint8_t n) {
    uint16_t crc=0xffff;
    while(n--) {
        crc ^= (uint16_t)*p++ << 8;
        for(uint8_t i=0;i<8;i++)
            crc = (crc & 0x8000) ? (uint16_t)((crc<<1)^0x1021) : (uint16_t)(crc<<1);
    }
    return crc;
}
void nlp_make(nlp_frame *f,uint8_t type,uint8_t src,uint8_t dst,uint8_t seq) {
    f->bytes[0]=0xa5; f->bytes[1]=0x5a;
    f->bytes[2]=type; f->bytes[3]=src; f->bytes[4]=dst; f->bytes[5]=seq;
    uint16_t c=nlp_crc(f->bytes,6);
    f->bytes[6]=(uint8_t)c; f->bytes[7]=(uint8_t)(c>>8);
}
uint8_t nlp_valid(const nlp_frame *f) {
    const uint8_t *b=f->bytes;
    if(b[0]!=0xa5 || b[1]!=0x5a || b[2]<1 || b[2]>3 ||
       !b[3] || b[3]==255 || !b[4]) return 0;
    if((b[2]==NLP_HELLO)!=(b[4]==NLP_BROADCAST)) return 0;
    return nlp_crc(b,6)==((uint16_t)b[7]<<8 | b[6]);
}
