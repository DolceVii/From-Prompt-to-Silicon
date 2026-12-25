#ifndef LCD_RTC_20261225_H
#define LCD_RTC_20261225_H
#include <stdint.h>
uint8_t lcd_rtc_enabled(void);
void lcd_rtc_display(const uint8_t*fields,uint8_t quality,int16_t temp_q,uint8_t temp_valid,uint8_t dst);
void lcd_rtc_buffer(uint8_t *p);
#endif
