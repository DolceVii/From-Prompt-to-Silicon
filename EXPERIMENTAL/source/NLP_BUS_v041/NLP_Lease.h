#pragma once
// The six identical lease refresh sites share one implementation; no TTL change.
static __attribute__((noinline,section(".text.nlp.lease"))) void ioRenewLease(){ioUntil=millis()+15000;}
