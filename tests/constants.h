#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <assert.h>
#include <stdio.h>
#define __attribute__(x)
#define _BV(n) (1<<(n))
#define TWINT 7
#define TWEA 6
#define TWSTA 5
#define TWWC 3
#define TWEN 2
#define TWIE 0
#define TW_READ 1
#define TW_WRITE 0
#define TW_MT_SLA_NACK 0x20
#define TW_MT_DATA_NACK 0x30
#define TWI_READY 0
#define TWI_MRX 1
#define TWI_MTX 2
#define TWI_BUFFER_LENGTH 32
