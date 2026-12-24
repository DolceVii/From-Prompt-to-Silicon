#include <avr/io.h>
/* Ο Stage 0 εκτελείται μόνο με polling και απενεργοποιημένα interrupts.
   Μοναδικό reset vector, αρχικοποίηση SP, WDT και .bss. .data πρέπει να είναι 0. */
.section .vectors,"ax",@progbits
.global __vectors
__vectors:
    cli
    clr r1
    wdr
    out _SFR_IO_ADDR(MCUSR), r1
    ldi r16, (1<<WDCE)|(1<<WDE)
    sts _SFR_MEM_ADDR(WDTCSR), r16
    sts _SFR_MEM_ADDR(WDTCSR), r1
    ldi r16, hi8(RAMEND)
    out _SFR_IO_ADDR(SPH), r16
    ldi r16, lo8(RAMEND)
    out _SFR_IO_ADDR(SPL), r16
    ldi r30, lo8(__bss_start)
    ldi r31, hi8(__bss_start)
    ldi r24, lo8(__bss_end)
    ldi r25, hi8(__bss_end)
1:  cp r30,r24
    cpc r31,r25
    breq 2f
    st Z+,r1
    rjmp 1b
2:  jmp main
