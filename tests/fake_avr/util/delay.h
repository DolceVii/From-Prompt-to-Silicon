#ifndef FAKE_DELAY
#define FAKE_DELAY
void fake_delay(double us);
#define _delay_us(us) fake_delay(us)
#endif
