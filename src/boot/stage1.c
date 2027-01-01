/* Updateable Stage 1. Stage 0 authenticates both images. */
#include <avr/io.h>
#include <avr/interrupt.h>
#include <avr/wdt.h>
int main(void){cli();wdt_disable();asm volatile("jmp 0");for(;;){}}
