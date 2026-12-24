#include <avr/pgmspace.h>
#include "link_ml.h"
#include "link_model.h"
/* Inference only: learned Q8 coefficients, no floating point or allocation. */
uint16_t link_ml_predict(uint8_t rate_kbit){
    int16_t z=NLP_ML_A_Q8+NLP_ML_B_Q8*((int16_t)rate_kbit-NLP_ML_CENTER);
    if(z<=-2048)return pgm_read_word(nlp_ml_lut);
    if(z>=2048)return pgm_read_word(nlp_ml_lut+64);
    uint16_t u=(uint16_t)(z+2048);uint8_t i=u>>6,f=u&63;
    uint16_t a=pgm_read_word(nlp_ml_lut+i),b=pgm_read_word(nlp_ml_lut+i+1);
    return (a*(64-f)+b*f+32)>>6;
}
uint8_t link_ml_recommend(void){
    /* Conservative policy: only previously qualified operational rates. */
    if(link_ml_predict(48)>=995)return 48;
    if(link_ml_predict(36)>=995)return 36;
    if(link_ml_predict(24)>=995)return 24;
    return 12;
}
