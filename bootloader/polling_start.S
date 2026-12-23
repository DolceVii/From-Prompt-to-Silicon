#include <avr/io.h>
/* Test-only minimal polling boot startup. Hardware RESET clears I; force CLI.
 * IVSEL remains reset default (application interrupt vectors), no ISR in root.
 * Preserve MCUSR for C main; watchdog reset first to maximize startup budget.
 * Reuse libgcc .init4 copy-data/clear-bss routines, forced by linker. */
.section .vectors,"ax",@progbits
.global __vectors
__vectors:
  rjmp root_init
.section .init2,"ax",@progbits
.global root_init
root_init:
  cli
  wdr
  clr r1
  out _SFR_IO_ADDR(SREG),r1
  ldi r28,lo8(RAMEND)
  ldi r29,hi8(RAMEND)
  out _SFR_IO_ADDR(SPH),r29
  out _SFR_IO_ADDR(SPL),r28
.section .init9,"ax",@progbits
  call main
  cli
1: rjmp 1b
