#include <avr/io.h>
#include <avr/interrupt.h>
#include <stdint.h>
#include <string.h>
#include "phy.h"
#ifndef NODE_ID
#error NODE_ID required
#endif
#if NODE_ID<1 || NODE_ID>254
#error Invalid NODE_ID
#endif
#ifndef NLP_UART_BAUD
#define NLP_UART_BAUD 57600UL
#endif
#define MAX_PEERS 8
typedef struct {uint8_t id; uint16_t seen;} peer;
static peer peers[MAX_PEERS];
static nlp_frame pending;
static uint8_t queued, sending, retries, seq, cursor, count;
static uint16_t rng=0x9e37u*NODE_ID, earliest, idle_guard;
static uint16_t last_hello,last_ping;
static nlp_frame window;
static uint8_t used;
static uint8_t random8(void) {
    rng ^= rng<<7; rng ^= rng>>9; rng ^= rng<<8; return (uint8_t)rng;
}
static void uart_init(void) {
    UCSR0A=_BV(U2X0); UBRR0=(F_CPU+4UL*NLP_UART_BAUD)/(8UL*NLP_UART_BAUD)-1UL; UCSR0B=_BV(TXEN0);
    UCSR0C=_BV(UCSZ01)|_BV(UCSZ00);
}
static void putc0(char c) { while(!(UCSR0A&_BV(UDRE0))){} UDR0=c; }
static void puts0(const char *s) {while(*s)putc0(*s++);}
static void num(uint16_t n) {
    char b[5]; uint8_t i=0;
    do { b[i++]=(char)('0'+n%10); n/=10; }while(n);
    while(i)putc0(b[--i]);
}
static void announce(const char *prefix,const nlp_frame *f) {
    puts0(prefix); num(f->bytes[2]); putc0(' '); num(f->bytes[3]);
    putc0(' '); num(f->bytes[4]); putc0(' '); num(f->bytes[5]); puts0("\r\n");
}
static void learn(uint8_t id,uint16_t now) {
    for(uint8_t i=0;i<count;i++) if(peers[i].id==id){peers[i].seen=now;return;}
    if(count<MAX_PEERS){peers[count].id=id;peers[count++].seen=now;}
}
static uint8_t queue(uint8_t type,uint8_t dst,uint8_t s) {
    if(queued) return 0;
    nlp_make(&pending,type,NODE_ID,dst,s); queued=1; retries=0;
    /* Κάθε κόμβος επιλέγει ανεξάρτητο τυχαίο χρόνο πρόσβασης. */
    earliest=phy_ms(); idle_guard=3+(random8()%8); return 1;
}
static void handle(const nlp_frame *f,uint16_t now) {
    uint8_t type=f->bytes[2], src=f->bytes[3], dst=f->bytes[4];
    if(src==NODE_ID) return;
    learn(src,now); announce("RX ",f);
    if(type==NLP_PING && dst==NODE_ID) queue(NLP_PONG,src,f->bytes[5]);
}
static void receive(uint16_t now) {
    uint8_t b;
    while(phy_receive(&b)) {
        window.bytes[used++]=b;
        if(used==NLP_FRAME_SIZE) {
            if(nlp_valid(&window)){handle(&window,now);used=0;}
            else {memmove(window.bytes,window.bytes+1,NLP_FRAME_SIZE-1);used--;}
        }
    }
}
int main(void) {
    uart_init(); phy_init(); sei();
    puts0("NLP-BUS PHY TEST node "); num(NODE_ID); puts0("\r\n");
    last_hello=phy_ms()-1000+NODE_ID*73;
    last_ping=phy_ms();
    for(;;) {
        uint16_t now=phy_ms();
        receive(now);
        uint8_t r=phy_result();
        if(sending && r) {
            sending=0;
            if(r==1){queued=0; announce("TX ",&pending);}
            else {
                puts0("COLLISION ");num(phy_collisions());puts0("\r\n");
                if(++retries>=5)queued=0;
                else {earliest=now;idle_guard=4+(random8()%24);}
            }
        }
        if(!queued) {
            if((uint16_t)(now-last_hello)>=1000) {
                queue(NLP_HELLO,NLP_BROADCAST,seq++);last_hello=now;
            } else if(count && (uint16_t)(now-last_ping)>=600) {
                uint8_t k=cursor++%count;
                if((uint16_t)(now-peers[k].seen)<5000)
                    queue(NLP_PING,peers[k].id,seq++);
                last_ping=now;
            }
        }
        if(queued && !sending && (uint16_t)(now-earliest)>=idle_guard)
            sending=phy_send(&pending,idle_guard);
    }
}
