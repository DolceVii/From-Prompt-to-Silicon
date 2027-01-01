#ifndef FAKE_AVR_ATOMIC
#define FAKE_AVR_ATOMIC
#define ATOMIC_RESTORESTATE 0
#define ATOMIC_BLOCK(x) for(int fake_atomic_once=1;fake_atomic_once;fake_atomic_once=0)
#endif
