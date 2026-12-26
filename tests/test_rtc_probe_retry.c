#include <assert.h>
#include <stdint.h>
#include <stdio.h>
uint8_t TWBR,TWSR,TWDR,TWCR,PORTC,DDRC;
static uint8_t slave=2;
uint8_t fake_pinc(void){return (uint8_t)(0x30&~(DDRC|(slave<<4)));}
void fake_delay(double us){(void)us;}
#include "../src/app/rtc_sync.c"
int main(void){
 /* Failed first probe, then temporary SCL fault clears. */
 rtc_tick(200);assert(!probe_done&&!source_on&&!phase&&probe_attempts==1&&rtc_fail_reads==1);
 slave=0;rtc_tick(1199);assert(!phase&&probe_attempts==1);
 rtc_tick(1200);assert(phase==WAIT_START&&probe_attempts==2);
 /* Model the real driver finishing a successful read (valid DS3231 calendar). */
 data[0]=0;data[1]=0;data[2]=0;data[3]=1;data[4]=1;data[5]=1;data[6]=0x26;data[15]=0;data[18]=0;
 rtc_read_local=local;finish(2);assert(probe_done&&rtc_present&&source_on&&quality_at(local)==0);
 /* A valid time needs an observed second transition, no false lock. */
 local+=100;rtc_read_local=local;data[0]=1;observe();assert(quality_at(local)==1);
 /* Simulate a separate cold start with no RTC / permanent stuck line. */
 phase=source_on=bcast_on=source_valid=have_sample=probe_done=probe_attempts=probe_in_progress=rtc_present=0;
 local=last16=next_read=0;slave=2;rtc_tick(200);rtc_tick(1200);rtc_tick(6200);rtc_tick(26200);
 assert(probe_done&&probe_attempts==4&&!source_on&&!phase);
 uint16_t attempts=rtc_recover_attempts;rtc_tick(30000);rtc_tick(40000);
 assert(rtc_recover_attempts==attempts&&quality_at(local)==0);
 puts("RTC retry: transient recovery, no false UTC lock, bounded absence PASS");
 return 0;
}
