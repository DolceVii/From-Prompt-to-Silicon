#ifndef RTC_SYNC_H
#define RTC_SYNC_H
#include <stdint.h>
void rtc_tick(uint16_t now);
uint8_t rtc_busy(void);
void rtc_read(uint16_t token);
uint8_t rtc_set(uint16_t token,const uint8_t *bcd);
void rtc_diag_status(uint8_t *p);
void rtc_recovery_diag(uint8_t *p);
void rtc_source(uint8_t mode);
void rtc_state(uint8_t *p);
uint8_t rtc_tx_frame(uint8_t *payload,const uint8_t *uid,uint8_t *n);
void rtc_tx_done(uint8_t op,uint8_t ok,uint16_t now,const uint8_t *payload);
void rtc_rx(uint8_t op,const uint8_t *p,uint8_t n,uint16_t now);
void rtc_event_request(uint16_t token);
void rtc_event_status(uint8_t *p);
uint8_t rtc_quality(void);
uint8_t rtc_detected(void);
void rtc_trace_stamp(uint16_t token,uint16_t now);
uint8_t rtc_display_data(uint8_t *fields,int16_t *temp_q,uint8_t *temp_valid,uint8_t *dst);
#endif
