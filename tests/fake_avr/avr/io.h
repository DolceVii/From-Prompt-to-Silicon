#ifndef FAKE_AVR_IO
#define FAKE_AVR_IO
#include <stdint.h>
extern uint8_t TWBR,TWSR,TWDR,TWCR,PORTC,DDRC;
uint8_t fake_pinc(void);
#define PINC fake_pinc()
#define PC4 4
#define PC5 5
#define _BV(n) (1u<<(n))
extern uint8_t DDRB,PORTB,PINB,TCCR0A,TCCR0B,TCCR1A,TCCR1B,TIMSK0,TIMSK1,TIFR1,OCR0A;
extern uint16_t TCNT1,ICR1,OCR1A;
#define PB0 0
#define DDB0 0
#define PORTB0 0
#define OCIE1A 1
#define OCF1A 1
#define ICF1 5
#define ICIE1 5
#define ICES1 6
#define CS00 0
#define CS01 1
#define CS10 0
#define WGM01 1
#define OCIE0A 1
#endif
