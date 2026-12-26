#include <assert.h>
#include <stdint.h>
#include <stdio.h>
uint8_t TWBR,TWSR,TWDR,TWCR,PORTC,DDRC;
static uint8_t prev,slave,release_at,rises;
uint8_t fake_pinc(void){return (uint8_t)(0x30&~(DDRC|(slave<<4)));}
void fake_delay(double us){assert(us>=5);if((prev&0x20)&&!(DDRC&0x20)){rises++;if(release_at&&rises>=release_at)slave&=(uint8_t)~1;}prev=DDRC;assert(!(DDRC&PORTC&0x30));}
#include "../src/app/rtc_sync.c"
static void fault(uint8_t l,uint8_t release){slave=l;release_at=release;rises=0;prev=DDRC;}
int main(void){
 uint8_t p[10];fault(1,6);
 rtc_tick(200);assert(phase==WAIT_START&&result==1&&rtc_recover_attempts==1&&rtc_recover_idle==1&&rtc_recover_pulses==6&&rtc_recover_before==2&&rtc_recover_after==3);
 /* STOP timeout while a read is in flight: clock clear works, but the
  * transaction remains failed and is not reported as a successful read. */
 source_on=1;probe_in_progress=0;fault(1,2);stop(2);rtc_tick(206);assert(!phase&&result==6&&rtc_fail_reads==1&&rtc_recover_pulses==2&&rtc_recover_idle==2);
 /* Persistent low SCL: no pulses, no START, five-second backoff after
  * consecutive failures. Other main-loop work can still run. */
 fault(2,0);next_read=local;rtc_tick(207);assert(!phase&&result==5&&rtc_recover_result==TWI_CLEAR_SCL_LOW&&rtc_recover_pulses==0);next_read=local;rtc_tick(208);assert(consecutive_read_fail>=3);next_read=local;rtc_tick(209);assert(next_read-local==5000);uint16_t attempts=rtc_recover_attempts;rtc_tick(210);assert(rtc_recover_attempts==attempts);
 /* Once SCL released, fresh read can begin; no false valid time. */
 fault(0,0);rtc_tick(5210);assert(phase==WAIT_START&&result==1&&quality_at(local)==0);
 /* A failed calendar transaction must never be replayed automatically. */
 phase=0;source_on=0;op=CAL_WRITE;stage=ST_SET_CAL;fault(1,3);stop(2);rtc_tick(5216);assert(!phase&&result==6&&stage==ST_NORMAL&&op==CAL_WRITE);rtc_tick(5217);assert(!phase);
 rtc_recovery_diag(p);assert(p[6]==TWI_CLEAR_OK&&p[8]==3&&p[9]==3);assert((uint16_t)(get16(p+2)+get16(p+4))==get16(p));
 puts("RTC integration: preflight, STOP timeout, low SCL, backoff, no replay, diagnostic passed");return 0;
}
