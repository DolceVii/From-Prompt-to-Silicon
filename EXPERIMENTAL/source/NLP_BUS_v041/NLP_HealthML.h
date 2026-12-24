#pragma once
#include <stdint.h>
// Provisional learned telemetry advisory; no control actions.
static inline uint8_t tinymlHealthPredict(int8_t x0,int8_t x1,int8_t x2,int8_t x3){
    int16_t s=287;
    s+=(int16_t)x0*20;
    s+=(int16_t)x1*24;
    s+=(int16_t)x2*6;
    s+=(int16_t)x3*0;
    return (uint8_t)(s>=0);
}
