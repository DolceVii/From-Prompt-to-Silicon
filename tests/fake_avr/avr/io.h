#ifndef FAKE_AVR_IO
#define FAKE_AVR_IO
#include <stdint.h>
extern uint8_t TWBR,TWSR,TWDR,TWCR,PORTC,DDRC;
uint8_t fake_pinc(void);
#define PINC fake_pinc()
#define PC4 4
#define PC5 5
#define _BV(n) (1u<<(n))
#endif
