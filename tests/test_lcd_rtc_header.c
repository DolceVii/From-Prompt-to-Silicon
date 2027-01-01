#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
uint8_t TWBR,TWSR,TWDR,TWCR,PORTC,DDRC,PORTB,DDRB,PORTD,DDRD,PINC;
uint16_t TCNT1;
#include "../src/app/lcd.c"
static void check(const char *a,const char *b){
 uint8_t buf[38];lcd_rtc_buffer(buf);
 assert(!memcmp(buf+6,a,16));assert(!memcmp(buf+22,b,16));
}
int main(void){
 uint8_t f[6]={1,1,27,23,59,58},s[15];
 const uint8_t title[]="NLP-BUS v31     ",other[]="BUS OK 123      ";
 assert(lcd_set_rtc_header(title)==1);
 assert(lcd_configure(1,0,0)==0);
 assert(lcd_set_rtc_header(title)==0);
 check((const char*)title,"--:--:-- --/-- !");
 lcd_tick(1);check((const char*)title,"--:--:-- --/-- !");
 lcd_status(s);assert(s[4]==1);
 lcd_rtc_display(f,2,100,1,0);check((const char*)title,"23:59:58 01/01  ");
 pos=8;cursor_set=1;dirty=1;
 f[5]=59;lcd_rtc_display(f,2,100,1,0);check((const char*)title,"23:59:59 01/01  ");
 assert(pos==8&&cursor_set==1&&dirty==1);
 pos=25;cursor_set=1;dirty=1;f[5]=58;lcd_rtc_display(f,2,100,1,0);assert(pos==16&&cursor_set==0&&dirty==1);
 dirty=0;pos=32;f[5]=59;lcd_rtc_display(f,2,100,1,0);assert(pos==16&&cursor_set==0&&dirty==1);
 f[0]=2;f[3]=0;f[4]=0;f[5]=0;lcd_rtc_display(f,2,100,1,0);check((const char*)title,"00:00:00 02/01  ");
 lcd_rtc_display(f,3,100,1,0);check((const char*)title,"00:00:00 02/01 H");
 lcd_rtc_display(f,4,100,1,0);check((const char*)title,"00:00:00 02/01 R");
 lcd_rtc_display(f,0,0,0,0);check((const char*)title,"--:--:-- --/-- !");
 lcd_rtc_display(f,2,100,1,0);assert(lcd_set_rtc_header(other)==0);
 check((const char*)other,"00:00:00 02/01  ");
 pos=17;dirty=1;assert(lcd_set_rtc_header(other)==0);assert(pos==17);
 uint8_t invalid[16];memset(invalid,' ',16);invalid[0]=0;assert(lcd_set_rtc_header(invalid)==2);assert(pos==17);
 assert(lcd_set_text((const uint8_t*)"STATIC          CONTENT         ")==0);lcd_status(s);assert(s[4]==0);
 lcd_rtc_display(f,2,100,1,0);check("STATIC          ","CONTENT         ");
 assert(lcd_set_clock(f,100)==0);lcd_tick(1100);assert(date[5]==1);lcd_rtc_display(f,2,100,1,0);assert(rtc_screen==1);
 assert(lcd_set_rtc_header(title)==0);check((const char*)title,"--:--:-- --/-- !");
 puts("LCD native mode scenarios passed");
 return 0;
}
