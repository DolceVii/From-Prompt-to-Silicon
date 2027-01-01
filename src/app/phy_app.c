#include <avr/io.h>
#include <avr/interrupt.h>
#include <util/atomic.h>
#include "../phy.h"
#ifndef NLP_BAUD
#define NLP_BAUD 12000UL
#endif
#define DEFAULT_TICKS ((F_CPU+NLP_BAUD/2)/NLP_BAUD)
static volatile uint16_t bit_ticks=DEFAULT_TICKS, half_ticks=DEFAULT_TICKS/2, other_half_ticks=DEFAULT_TICKS-DEFAULT_TICKS/2;
#define BIT_TICKS bit_ticks
#define HALF half_ticks
#define RING_MASK 63
enum { IDLE, RX, TX
#ifdef NLP_TRACE
, TRACE
#endif
};
#ifdef NLP_TRACE
/* One bounded passive capture: Timer1 hardware timestamps, 16 MHz.
   First falling edge is t=0; following edges alternate.
   Delta values are modulo 65536; stop after 2 ms silence (< 4.096 ms wrap). */
static volatile uint16_t trace_deltas[PHY_TRACE_MAX],trace_last,trace_seen,trace_started;
static volatile uint8_t trace_n,trace_state;
#endif
static volatile uint8_t mode, rx_head,rx_tail,rx_ring[64],rx_byte,rx_bit;
/* Application-only borrowed frame: main keeps q immutable until phy_result.
 * This module is NOT linked into Stage0/Stage1 or other callers. */
static const uint8_t * volatile tx_data;
static volatile uint8_t tx_len,tx_index,tx_bit,tx_center,tx_high,tx_result,tx_shift;
static volatile uint16_t ms,last_activity,collisions,diag_stop,diag_overflow,diag_tx_late;
static inline uint8_t high(void) { return (PINB & _BV(PB0))!=0; }
/* D8/PB0 is driven LOW or released as a high-impedance input. Never drive HIGH. */
static inline __attribute__((always_inline)) void drive(uint8_t h) { if(h) DDRB &= ~_BV(DDB0); else DDRB |= _BV(DDB0); }
static inline __attribute__((always_inline)) void listen(void) {
    last_activity=ms;
    drive(1);
    mode=IDLE;
    TIMSK1 &= ~_BV(OCIE1A);
    TIFR1=_BV(ICF1)|_BV(OCF1A);
    TIMSK1 |= _BV(ICIE1);
}
/* Program the next compare BEFORE advancing the TX byte state. If execution
 * missed the deadline, release D8 and let the existing retry queue recover.
 * No 16-bit wrap wait; distinguish deadline miss from wire collision. */
static inline __attribute__((always_inline)) uint8_t tx_schedule(uint16_t dt){
    uint16_t next=OCR1A+dt;
    OCR1A=next;
    if((int16_t)(next-TCNT1)<8){
        ++diag_tx_late;tx_result=2;listen();return 0;
    }
    return 1;
}
uint16_t phy_tx_late(void){uint16_t t;ATOMIC_BLOCK(ATOMIC_RESTORESTATE){t=diag_tx_late;}return t;}
ISR(TIMER0_COMPA_vect) { ++ms; }
ISR(TIMER1_CAPT_vect) {
    uint16_t t=ICR1;
#ifdef NLP_TRACE
    if(mode==TRACE){
        uint8_t n=trace_n;
        if(n<PHY_TRACE_MAX){
            trace_deltas[n]=n?(uint16_t)(t-trace_last):0;
            trace_last=t;trace_seen=ms;trace_n=n+1;
            TCCR1B^=_BV(ICES1);TIFR1=_BV(ICF1);
        }
        if(trace_n==PHY_TRACE_MAX){
            trace_state=3;TIMSK1&=~_BV(ICIE1);
        }
        return;
    }
#endif
    last_activity=ms;
    if(mode!=IDLE) return;
    mode=RX; rx_byte=0; rx_bit=0;
    TIMSK1 &= ~_BV(ICIE1);
    OCR1A=t+BIT_TICKS+HALF;
    TIFR1=_BV(OCF1A);
    TIMSK1 |= _BV(OCIE1A);
}
ISR(TIMER1_COMPA_vect) {
    if(mode==RX) {
        if(rx_bit<8) {
            rx_byte=(rx_byte>>1) | (high()?0x80:0);
            ++rx_bit; OCR1A += BIT_TICKS;
        } else {
            if(high()) {
                uint8_t n=(rx_head+1)&RING_MASK;
                if(n!=rx_tail) { rx_ring[rx_head]=rx_byte; rx_head=n; } else ++diag_overflow;
            } else ++diag_stop;
            listen();
        }
    } else if(mode==TX) {
        if(tx_center) {
            if(!tx_schedule(other_half_ticks))return;
            if(tx_high && !high()) {
                ++collisions; tx_result=2; listen(); return;
            }
            tx_center=0;
        } else {
            if(!tx_schedule(HALF))return;
            uint8_t bit=tx_bit+1,h;
            if(bit==10){
                bit=0;
                uint8_t index=tx_index+1;tx_index=index;
                if(index==tx_len){tx_result=1;listen();return;}
                tx_shift=tx_data[index];h=0;
            }else if(bit==9)h=1;
            else{uint8_t shift=tx_shift;h=shift&1;tx_shift=shift>>1;}
            tx_bit=bit;tx_high=h;drive(h);
            tx_center=1;
        }
    }
}
void phy_init(void) {
    DDRB &= ~_BV(DDB0); PORTB &= ~_BV(PORTB0);
    /* Timer1: 16 MHz, capture the falling edge on D8. */
    TCCR1A=0; TCCR1B=_BV(CS10); TCNT1=0;
    TIFR1=_BV(ICF1)|_BV(OCF1A); TIMSK1=_BV(ICIE1);
    /* Timer0: 1 ms tick independent of the PHY. */
    TCCR0A=_BV(WGM01); TCCR0B=_BV(CS01)|_BV(CS00);
    OCR0A=(F_CPU/64UL/1000UL)-1; TIMSK0=_BV(OCIE0A);
}
uint16_t phy_ms(void) { uint16_t t; ATOMIC_BLOCK(ATOMIC_RESTORESTATE){t=ms;} return t; }
uint16_t phy_collisions(void) { uint16_t t; ATOMIC_BLOCK(ATOMIC_RESTORESTATE){t=collisions;} return t; }
void phy_diag_read(uint16_t *stop_errors,uint16_t *overflows){ATOMIC_BLOCK(ATOMIC_RESTORESTATE){*stop_errors=diag_stop;*overflows=diag_overflow;}}
uint8_t phy_receive(uint8_t *b) {
    if(rx_head==rx_tail) return 0;
    *b=rx_ring[rx_tail]; rx_tail=(rx_tail+1)&RING_MASK; return 1;
}
uint8_t phy_send_bytes(const uint8_t *bytes,uint8_t length,uint16_t idle_ms) {
    if(!length||length>PHY_MAX_FRAME||mode==TX)return 0;
    uint8_t ok=0;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE) {
        if(mode==IDLE && high() && !(TIFR1&_BV(ICF1)) &&
           (uint16_t)(ms-last_activity)>=idle_ms) {
            tx_data=bytes;tx_len=length;
            tx_index=tx_bit=tx_high=0; tx_shift=tx_data[0]; tx_center=1; tx_result=0;
            mode=TX; TIMSK1 &= ~_BV(ICIE1);
            drive(0); OCR1A=TCNT1+HALF;
            TIFR1=_BV(OCF1A); TIMSK1|=_BV(OCIE1A);
            ok=1;
        }
    }
    return ok;
}
uint8_t phy_send(const nlp_frame *f,uint16_t idle_ms){return phy_send_bytes(f->bytes,NLP_FRAME_SIZE,idle_ms);}
uint8_t phy_result(void) {
    uint8_t r; ATOMIC_BLOCK(ATOMIC_RESTORESTATE){r=tx_result;tx_result=0;} return r;
}

uint8_t phy_set_ticks(uint16_t ticks){
    uint8_t ok=0;
    if(ticks<160||ticks>4000)return 0;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE){
        if(mode==IDLE&&high()){bit_ticks=ticks;half_ticks=ticks/2;other_half_ticks=ticks-half_ticks;rx_head=rx_tail=0;ok=1;}
    }
    return ok;
}

/* Application recovery only: force a receive-side rate change without
 * waiting for an idle HIGH line. Never abort a borrowed TX buffer or drive HIGH. */
uint8_t phy_recover_ticks(uint16_t ticks){
 uint8_t ok=0;
 if(ticks<160||ticks>4000)return 0;
 ATOMIC_BLOCK(ATOMIC_RESTORESTATE){
  if(mode!=TX){
#ifdef NLP_TRACE
   if(mode==TRACE){trace_state=4;TCCR1B=_BV(CS10);}
#endif
   bit_ticks=ticks;half_ticks=ticks/2;other_half_ticks=ticks-half_ticks;rx_head=rx_tail=0;tx_result=0;listen();ok=1;
  }
 }
 return ok;
}

uint16_t phy_get_ticks(void){uint16_t t; ATOMIC_BLOCK(ATOMIC_RESTORESTATE){t=bit_ticks;} return t;}

#ifdef NLP_TRACE
uint8_t phy_trace_start(void){
    uint8_t ok=0;
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE){
        if(mode==IDLE&&high()&&!(TIFR1&_BV(ICF1))){
            mode=TRACE;trace_n=0;trace_state=1;trace_started=ms;trace_seen=ms;
            drive(1);TCCR1B=_BV(CS10);TIFR1=_BV(ICF1)|_BV(OCF1A);
            TIMSK1=_BV(ICIE1);ok=1;
        }
    }
    return ok;
}
void phy_trace_tick(void){
    ATOMIC_BLOCK(ATOMIC_RESTORESTATE){
        if(mode==TRACE){
            uint16_t now=ms;
            if(trace_state==3||(trace_n&&(uint16_t)(now-trace_seen)>=2)||
                (uint16_t)(now-trace_started)>=100){
                if(trace_state!=3)trace_state=trace_n?2:4;
                TCCR1B=_BV(CS10);rx_head=rx_tail=0;listen();
            }
        }
    }
}
/* Sharing is exclusive: caller never arms edge and decoded capture together. */
volatile uint8_t *phy_trace_packet_buffer(void){return (volatile uint8_t *)trace_deltas;}
uint8_t phy_trace_busy(void){return mode==TRACE;}
/* A full interrupt capture sets state=3 before main relinquishes TRACE.
 * Only the owner (mode) determines whether the shared buffer can be reused. */
uint8_t phy_trace_packet_reset(void){
 uint8_t ok=0;
 ATOMIC_BLOCK(ATOMIC_RESTORESTATE){if(mode!=TRACE){trace_state=trace_n=0;ok=1;}}
 return ok;
}
uint8_t phy_trace_state(void){return trace_state;}
uint8_t phy_trace_count(void){return trace_n;}
uint16_t phy_trace_delta(uint8_t index){
    uint16_t v=0;ATOMIC_BLOCK(ATOMIC_RESTORESTATE){if(index<trace_n)v=trace_deltas[index];}
    return v;
}
#endif
