#include "../src/boot/update.h"
#include <avr/eeprom.h>
#include <stdint.h>
#include <string.h>
volatile uint8_t test_result;
__attribute__((noinline)) void tests_done(void){asm volatile("nop");}
#define CHECK(x,n) do{if(!(x)){test_result=(n);tests_done();while(1){}}}while(0)
int main(void){
 uint8_t page[128];for(uint8_t i=0;i<128;i++)page[i]=i^0x5a;
 CHECK(!nlp_flash_write(0x7000,page),1);
 CHECK(!nlp_flash_write(0x6801,page),2);
 CHECK(nlp_flash_write(0x6800,page),3);
 for(uint8_t i=0;i<128;i++)CHECK(nlp_flash_read(0x6800+i)==page[i],4);
 memset(page,0xff,128);CHECK(nlp_flash_write(0x6800,page),5);
 for(uint8_t i=0;i<128;i++)CHECK(nlp_flash_read(0x6800+i)==0xff,6);
 /* Simulate initial EEPROM version-floor records. */
 uint8_t rec[9]={0,0,0,0,255,255,255,255,0xa5};
 eeprom_update_block(rec,(void*)32,9);
 eeprom_update_block(rec,(void*)41,9);
 uint32_t v=99;CHECK(nlp_floor_get(NLP_APP,&v)&&v==0,7);
 CHECK(nlp_floor_set(NLP_APP,2),8);CHECK(nlp_floor_get(NLP_APP,&v)&&v==2,9);
 CHECK(!nlp_floor_set(NLP_APP,1),10);
 CHECK(nlp_floor_set(NLP_APP,3),11);CHECK(nlp_floor_get(NLP_APP,&v)&&v==3,12);
 test_result=0xa5;tests_done();while(1){}
}
