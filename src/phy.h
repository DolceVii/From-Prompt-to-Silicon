#ifndef NLP_PHY_H
#define NLP_PHY_H
#include <stdint.h>
#include "protocol.h"
#define PHY_MAX_FRAME 162
void phy_init(void);
uint8_t phy_set_ticks(uint16_t ticks);
uint16_t phy_get_ticks(void);
uint16_t phy_ms(void);
uint8_t phy_receive(uint8_t *byte);
uint8_t phy_send(const nlp_frame *frame,uint16_t idle_ms);
uint8_t phy_send_bytes(const uint8_t *bytes,uint8_t length,uint16_t idle_ms);
uint8_t phy_result(void); /* 0: none/busy, 1: done, 2: collision */
uint16_t phy_collisions(void);
#endif
