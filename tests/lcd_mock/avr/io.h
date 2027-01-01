#ifndef LCD_MOCK_IO_H
#define LCD_MOCK_IO_H
#include <stdint.h>
extern uint8_t TWBR,TWSR,TWDR,TWCR,PORTC,DDRC,PORTB,DDRB,PORTD,DDRD,PINC;
extern uint16_t TCNT1;
#define _BV(n) (1u<<(n))
#define PC4 4
#define PC5 5
#define PB3 3
#define PB4 4
#define DDB3 3
#define DDB4 4
#define PD2 2
#define PD3 3
#define PD5 5
#define PD6 6
#define PD7 7
#define DDD2 2
#define DDD3 3
#define DDD5 5
#define DDD6 6
#define DDD7 7
#endif
