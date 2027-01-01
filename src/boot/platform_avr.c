#include <avr/io.h>
#include <avr/boot.h>
#include <avr/eeprom.h>
#include <avr/pgmspace.h>
#include "update.h"
/* EEPROM: two records per region, commit marker written last. */
#define FLOOR_BASE 32
#define REC_SIZE 9
static uint16_t rec_addr(uint8_t region,uint8_t slot){return FLOOR_BASE+(uint16_t)((region-1)*2+slot)*REC_SIZE;}
static uint8_t floor_read(uint8_t r,uint8_t s,uint32_t*v){
 uint8_t b[REC_SIZE];eeprom_read_block(b,(void*)rec_addr(r,s),REC_SIZE);
 if(b[8]!=0xa5){return 0;}
 for(uint8_t i=0;i<4;i++)if((uint8_t)(b[i]^b[i+4])!=0xff)return 0;
 *v=nlp_u32(b);return 1;
}
uint8_t nlp_floor_get(uint8_t r,uint32_t*v){
 if(r<1||r>2){return 0;}
 uint32_t a,b;uint8_t x=floor_read(r,0,&a),y=floor_read(r,1,&b);
 if(!x&&!y){return 0;}
 *v=x&&(!y||a>=b)?a:b;return 1;
}
uint8_t nlp_floor_set(uint8_t r,uint32_t v){
 uint32_t cur,a=0,b=0;if(!nlp_floor_get(r,&cur)||v<cur)return 0;if(v==cur)return 1;
 uint8_t x=floor_read(r,0,&a),y=floor_read(r,1,&b),slot=!x?0:!y?1:a<=b?0:1;
 uint8_t p[8];for(uint8_t i=0;i<4;i++){p[i]=(uint8_t)v;p[i+4]=~p[i];v>>=8;}
 uint16_t addr=rec_addr(r,slot);eeprom_update_byte((uint8_t*)(addr+8),0);
 eeprom_update_block(p,(void*)addr,8);eeprom_update_byte((uint8_t*)(addr+8),0xa5);
 uint32_t actual;return floor_read(r,slot,&actual)&&actual==nlp_u32(p);
}
uint8_t nlp_flash_read(uint16_t a){return pgm_read_byte_near(a);}
#ifdef NLP_SIM_SPM_TEST
__attribute__((section(".bootwriter"),noinline))
#endif
uint8_t nlp_flash_write(uint16_t a,const uint8_t*p){
 if(a>=NLP_ROOT||(a&(NLP_PAGE-1)))return 0;
 eeprom_busy_wait();boot_page_erase(a);boot_spm_busy_wait();
 for(uint8_t i=0;i<NLP_PAGE;i+=2)boot_page_fill(a+i,(uint16_t)p[i]|(uint16_t)p[i+1]<<8);
 boot_page_write(a);boot_spm_busy_wait();boot_rww_enable();
 for(uint8_t i=0;i<NLP_PAGE;i++){if(nlp_flash_read(a+i)!=p[i])return 0;}
 return 1;
}
