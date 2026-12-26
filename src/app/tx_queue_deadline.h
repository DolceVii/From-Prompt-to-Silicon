#ifndef NLP_TX_QUEUE_DEADLINE_H
#define NLP_TX_QUEUE_DEADLINE_H
#include <stdint.h>
/* Lifetime before a transmission starts/restarts. A running PHY transmission
 * finishes normally and may outlive this. 16-bit subtraction handles wrap. */
#define NLP_TX_MAX_WAIT_MS 600U
typedef struct {uint16_t active,pending,pending2;} nlp_tx_age;
static inline uint8_t nlp_tx_expired(uint16_t now,uint16_t birth){
 return (uint16_t)(now-birth)>=NLP_TX_MAX_WAIT_MS;
}
static inline void nlp_tx_promote_age(nlp_tx_age *a){
 a->active=a->pending;a->pending=a->pending2;
}
#endif
