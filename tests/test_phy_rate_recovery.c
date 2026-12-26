#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#define __attribute__(x)
#define F_CPU 16000000UL
#define NLP_TRACE 1
uint8_t DDRB,PORTB,PINB,TCCR0A,TCCR0B,TCCR1A,TCCR1B,TIMSK0,TIMSK1,TIFR1,OCR0A;
uint16_t TCNT1,ICR1,OCR1A;
#include "../src/app/phy_app.c"
int main(void){
 phy_init();PINB=0;assert(!phy_set_ticks(333));mode=RX;rx_head=3;rx_tail=1;DDRB=1;
 assert(phy_recover_ticks(1333));assert(phy_get_ticks()==1333&&mode==IDLE&&rx_head==0&&rx_tail==0);
 assert(!(DDRB&1)&&!(PORTB&1)&&(TIMSK1&_BV(ICIE1))&&!(TIMSK1&_BV(OCIE1A)));
 mode=TX;DDRB=1;assert(!phy_recover_ticks(333));assert(mode==TX&&DDRB==1&&phy_get_ticks()==1333);
 mode=TRACE;trace_state=1;TCCR1B|=_BV(ICES1);assert(phy_recover_ticks(333));assert(trace_state==4&&mode==IDLE&&!(TCCR1B&_BV(ICES1))&&!(DDRB&1));
 /* ISR reaches cap before main trace_tick releases ownership. */
 mode=TRACE;trace_state=3;trace_n=PHY_TRACE_MAX;trace_deltas[0]=123;
 assert(phy_trace_busy()&&!phy_trace_packet_reset()&&trace_state==3&&trace_n==PHY_TRACE_MAX&&trace_deltas[0]==123);
 phy_trace_tick();assert(!phy_trace_busy()&&mode==IDLE&&trace_state==3);
 assert(phy_trace_packet_reset()&&trace_state==0&&trace_n==0);
 assert(!phy_recover_ticks(0));assert(phy_get_ticks()==333);
 puts("Application PHY model: LOW receive recovery, TX borrowed buffer protected, trace abort, open drain PASS");return 0;
}
