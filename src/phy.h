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
#ifdef NLP_TRACE
#define PHY_TRACE_MAX 104
uint8_t phy_trace_start(void);
void phy_trace_tick(void);
uint8_t phy_trace_state(void);
uint8_t phy_trace_count(void);
uint16_t phy_trace_delta(uint8_t index);
volatile uint8_t *phy_trace_packet_buffer(void);
uint8_t phy_trace_busy(void);
uint8_t phy_trace_packet_reset(void);
#endif
#endif

