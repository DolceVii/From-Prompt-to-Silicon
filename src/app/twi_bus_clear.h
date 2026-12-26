#ifndef NLP_TWI_BUS_CLEAR_H
#define NLP_TWI_BUS_CLEAR_H
#include <stdint.h>
/* TWI_CLEAR_LINES reports bit 0 SDA, bit 1 SCL (1 = released high).
 * All pin operations are open drain: LOW drives, RELEASE never drives high.
 * TWI_CLEAR_WAIT provides at least 5 us per half period. */
#define TWI_CLEAR_OK 1
#define TWI_CLEAR_SCL_LOW 2
#define TWI_CLEAR_SDA_LOW 3
#define TWI_CLEAR_STOP_LOW 4
static inline uint8_t twi_bus_clear(uint8_t *pulses){
 *pulses=0;
 TWI_CLEAR_RELEASE(3);TWI_CLEAR_WAIT();
 uint8_t lines=TWI_CLEAR_LINES();
 if(!(lines&2))return TWI_CLEAR_SCL_LOW;
 if(lines&1)return TWI_CLEAR_OK;
 for(uint8_t i=0;i<9;i++){
  TWI_CLEAR_LOW(2);TWI_CLEAR_WAIT();TWI_CLEAR_RELEASE(2);TWI_CLEAR_WAIT();
  ++*pulses;lines=TWI_CLEAR_LINES();
  if(!(lines&2))return TWI_CLEAR_SCL_LOW;
  if(lines&1)break;
 }
 if(!(lines&1))return TWI_CLEAR_SDA_LOW;
 /* STOP without a spurious START: hold SCL low, drive SDA low,
  * release SCL, and only then release SDA. */
 TWI_CLEAR_LOW(2);TWI_CLEAR_WAIT();TWI_CLEAR_LOW(1);TWI_CLEAR_WAIT();
 TWI_CLEAR_RELEASE(2);TWI_CLEAR_WAIT();
 if(!(TWI_CLEAR_LINES()&2)){TWI_CLEAR_RELEASE(3);return TWI_CLEAR_SCL_LOW;}
 TWI_CLEAR_RELEASE(1);TWI_CLEAR_WAIT();
 return TWI_CLEAR_LINES()==3?TWI_CLEAR_OK:TWI_CLEAR_STOP_LOW;
}
#endif
