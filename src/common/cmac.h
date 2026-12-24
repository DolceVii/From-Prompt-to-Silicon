#ifndef NLP_CMAC_H
#define NLP_CMAC_H
#include <stdint.h>
typedef struct { uint8_t key[16], state[16], block[16], used; } nlp_cmac;
void nlp_cmac_init(nlp_cmac *c,const uint8_t *key);
void nlp_cmac_add(nlp_cmac *c,const uint8_t *p,uint16_t n);
void nlp_cmac_final(nlp_cmac *c,uint8_t *tag);
uint8_t nlp_tag_equal(const uint8_t *a,const uint8_t *b);
#endif
