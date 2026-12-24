/* Πρώτο αναβαθμίσιμο Stage 1: ο Stage 0 ελέγχει αυθεντικότητα και των δύο images. */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/wdt.h>
int main(void){cli();wdt_disable();asm volatile("jmp 0");for(;;){}}
