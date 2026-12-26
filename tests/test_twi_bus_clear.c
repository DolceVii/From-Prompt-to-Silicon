#include <assert.h>
#include <stdint.h>
#include <stdio.h>
static uint8_t driven,slave_low,release_at,rises,scl_stuck_at,stop_stuck,waits;
static uint8_t read_lines(void){return (uint8_t)(3&~(driven|slave_low));}
static void low(uint8_t m){assert(m&&m<=3);driven|=m;}
static void release(uint8_t m){
 assert(m&&m<=3);uint8_t before=driven;driven&=(uint8_t)~m;
 if((before&2)&&(m&2)){
  rises++;if(release_at&&rises>=release_at)slave_low&=(uint8_t)~1;
  if(scl_stuck_at&&rises>=scl_stuck_at)slave_low|=2;
 }
 if(stop_stuck&&(before&1)&&(m&1))slave_low|=1;
}
static void wait_us(void){waits++;}
#define TWI_CLEAR_LINES() read_lines()
#define TWI_CLEAR_LOW(m) low(m)
#define TWI_CLEAR_RELEASE(m) release(m)
#define TWI_CLEAR_WAIT() wait_us()
#include "../src/app/twi_bus_clear.h"
static void reset(uint8_t slave,uint8_t release_after,uint8_t scl_after,uint8_t stop){driven=rises=waits=0;slave_low=slave;release_at=release_after;scl_stuck_at=scl_after;stop_stuck=stop;}
int main(void){
 uint8_t pulses,tests=0;reset(0,0,0,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_OK&&pulses==0&&rises==0);tests++;
 for(uint8_t i=1;i<=9;i++){reset(1,i,0,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_OK&&pulses==i&&rises==i+1&&read_lines()==3&&driven==0&&waits<=24);tests++;}
 reset(1,0,0,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_SDA_LOW&&pulses==9&&driven==0);tests++;
 reset(2,0,0,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_SCL_LOW&&pulses==0&&rises==0&&driven==0);tests++;
 reset(3,0,0,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_SCL_LOW&&pulses==0&&driven==0);tests++;
 for(uint8_t i=1;i<=9;i++){reset(1,0,i,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_SCL_LOW&&pulses==i&&driven==0);tests++;}
 reset(1,2,3,0);assert(twi_bus_clear(&pulses)==TWI_CLEAR_SCL_LOW&&pulses==2&&driven==0);tests++;
 reset(1,3,0,1);assert(twi_bus_clear(&pulses)==TWI_CLEAR_STOP_LOW&&pulses==3&&driven==0);tests++;
 printf("%u bus-clear scenarios passed\n",(unsigned)tests);return 0;
}

