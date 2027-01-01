#ifndef NLP_LCD_H
#define NLP_LCD_H
#include <stdint.h>
uint8_t lcd_configure(uint8_t kind,uint8_t address,uint16_t now);
uint8_t lcd_set_text(const uint8_t*text);
uint8_t lcd_set_rtc_header(const uint8_t*text);
uint8_t lcd_set_clock(const uint8_t*fields,uint16_t now);
void lcd_tick(uint16_t now);
void lcd_status(uint8_t*out);
#endif
