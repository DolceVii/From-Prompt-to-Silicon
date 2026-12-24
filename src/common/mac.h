#ifndef NLP_MAC_H
#define NLP_MAC_H
#include <stdint.h>
typedef struct { uint8_t key[16], state[16], block[16], used; } nlp_mac;
void nlp_mac_init(nlp_mac *c,const uint8_t *key);
void nlp_mac_add(nlp_mac *c,const uint8_t *p,uint16_t n);
void nlp_mac_final(nlp_mac *c,uint8_t *tag);
uint8_t nlp_tag_equal(const uint8_t *a,const uint8_t *b);
#endif
