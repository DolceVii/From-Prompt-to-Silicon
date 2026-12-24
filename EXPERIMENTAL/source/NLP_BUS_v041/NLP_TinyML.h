#pragma once
#include <stdint.h>
// Same learned quantized classifier as standalone training output.
// Signed int8 inputs, exact int16 bound 12550; output advisory 0 or 1.
// No IO, allocation, arbitrary memory access, or persistent mutation.
static inline uint8_t tinymlPredict(int8_t x0,int8_t x1,int8_t x2,int8_t x3){
    int16_t s=-6;
    s+=(int16_t)x0*32;
    s+=(int16_t)x1*27;
    s+=(int16_t)x2*22;
    s+=(int16_t)x3*17;
    return (uint8_t)(s>=0);
}

