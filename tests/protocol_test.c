#include "../src/protocol.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    assert(nlp_crc((const uint8_t*)"123456789",9)==0x29b1);
    nlp_frame f;
    for(unsigned s=1;s<=3;s++) for(unsigned d=1;d<=3;d++) {
        nlp_make(&f,NLP_PING,s,d,17); assert(nlp_valid(&f));
        for(unsigned b=0;b<8;b++)for(unsigned k=0;k<8;k++){
            f.bytes[b]^=1u<<k; assert(!nlp_valid(&f)); f.bytes[b]^=1u<<k;
        }
    }
    nlp_make(&f,NLP_HELLO,1,255,1); assert(nlp_valid(&f));
    nlp_make(&f,NLP_HELLO,1,2,1); assert(!nlp_valid(&f));
    puts("CRC, frames, 576 single-bit mutations: PASS");return 0;
}
