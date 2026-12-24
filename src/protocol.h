#ifndef NLP_PROTOCOL_H
#define NLP_PROTOCOL_H
#include <stdint.h>
#define NLP_FRAME_SIZE 8
#define NLP_BROADCAST 255
enum { NLP_HELLO=1, NLP_PING=2, NLP_PONG=3 };
typedef struct { uint8_t bytes[NLP_FRAME_SIZE]; } nlp_frame;
uint16_t nlp_crc(const uint8_t *p, uint8_t n);
void nlp_make(nlp_frame *f, uint8_t type, uint8_t src, uint8_t dst, uint8_t seq);
uint8_t nlp_valid(const nlp_frame *f);
#endif
