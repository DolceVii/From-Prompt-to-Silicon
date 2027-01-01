#include <avr/io.h>
#include <avr/pgmspace.h>
#include <util/delay.h>
#include <util/atomic.h>
#include <string.h>
#include "lcd.h"
#include "lcd_rtc.h"
/* 1: parallel HD44780, 2: PCF8574 I2C backpack. No pins activated until configured. */
#ifdef __AVR_ATmega328PB__
#define REG_BR TWBR0
#define REG_SR TWSR0
#define REG_DR TWDR0
#define REG_CR TWCR0
#else
#define REG_BR TWBR
#define REG_SR TWSR
#define REG_DR TWDR
#define REG_CR TWCR
#endif
#define TW_INT 0x80
#define TW_START 0x20
#define TW_STOP 0x10
#define TW_ENABLE 0x04
static uint8_t kind,address,stage,ready,error,scan_index,dirty,pos,cursor_set,clock_on,last_twi,retries;
static uint8_t display[32],date[6],rtc_screen,rtc_quality_display,rtc_temp_valid,rtc_dst;
static int16_t rtc_temp_q;
static uint16_t due_at,clock_at,updates;
static uint8_t due(uint16_t now,uint16_t t){return (int16_t)(now-t)>=0;}
/* Timer1 shares the AVR temporary high-byte latch with capture/compare ISRs. */
static uint16_t timer1_read(void){uint16_t t;ATOMIC_BLOCK(ATOMIC_RESTORESTATE){t=TCNT1;}return t;}
static uint8_t wait_twi(void){uint16_t t=timer1_read();while(!(REG_CR&TW_INT)){if((uint16_t)(timer1_read()-t)>32000)return 0;}return 1;}
static uint8_t twi_stop(void){REG_CR=TW_INT|TW_STOP|TW_ENABLE;uint16_t t=timer1_read();while(REG_CR&TW_STOP){if((uint16_t)(timer1_read()-t)>32000){REG_CR=0;return 0;}}return 1;}
/* Release only: never drive SDA/SCL high. Clear a stuck slave, when SCL is free. */
static void twi_recover(void){
 const uint8_t sda=_BV(PC4),scl=_BV(PC5);
 REG_CR=0;PORTC&=~(sda|scl);DDRC&=~(sda|scl);_delay_us(5);
 if((PINC&scl)&&!(PINC&sda)){
  for(uint8_t i=0;i<9&&!(PINC&sda);i++){
   DDRC|=scl;_delay_us(5);DDRC&=~scl;_delay_us(5);if(!(PINC&scl))break;
  }
  if(PINC&scl){DDRC|=sda;_delay_us(5);DDRC&=~sda;_delay_us(5);}
 }
 REG_SR=0;REG_BR=152;REG_CR=TW_ENABLE;
}
static uint8_t twi_send(uint8_t a,const uint8_t*b,uint8_t n){
 REG_CR=TW_INT|TW_START|TW_ENABLE;if(!wait_twi()||((REG_SR&0xf8)!=0x08&&(REG_SR&0xf8)!=0x10)){last_twi=REG_SR&0xf8;(void)twi_stop();return 0;}
 REG_DR=a<<1;REG_CR=TW_INT|TW_ENABLE;if(!wait_twi()||(REG_SR&0xf8)!=0x18){last_twi=REG_SR&0xf8;(void)twi_stop();return 0;}
 while(n--){REG_DR=*b++;REG_CR=TW_INT|TW_ENABLE;if(!wait_twi()||(REG_SR&0xf8)!=0x28){last_twi=REG_SR&0xf8;(void)twi_stop();return 0;}}
 if(!twi_stop()){last_twi=0xf8;return 0;}return 1;
}
static void parallel_nibble(uint8_t n,uint8_t rs){
 if(rs)PORTB|=_BV(PB4);else PORTB&=~_BV(PB4);
 uint8_t p=PORTD&~(_BV(PD7)|_BV(PD6)|_BV(PD5)|_BV(PD3));
 if(n&1){p|=_BV(PD7);}
 if(n&2){p|=_BV(PD6);}
 if(n&4){p|=_BV(PD5);}
 if(n&8){p|=_BV(PD3);}
 PORTD=p;
 PORTB|=_BV(PB3);_delay_us(1);PORTB&=~_BV(PB3);_delay_us(1);
}
static uint8_t nibble(uint8_t n,uint8_t rs){
 if(kind==1){parallel_nibble(n,rs);return 1;}
 uint8_t a=(n<<4)|8|(rs?1:0),b[3]={a,a|4,a};return twi_send(address,b,3);
}
static uint8_t send_byte(uint8_t v,uint8_t rs){
 if(kind==1){parallel_nibble(v>>4,rs);parallel_nibble(v&15,rs);return 1;}
 uint8_t a=(v&0xf0)|8|(rs?1:0),c=(v<<4)|8|(rs?1:0),b[6]={a,a|4,a,c,c|4,c};return twi_send(address,b,6);
}
static uint8_t valid_addr(uint8_t a){return (a>=0x20&&a<=0x27)||(a>=0x38&&a<=0x3f);}
uint8_t lcd_configure(uint8_t k,uint8_t a,uint16_t now){
 if(k!=1&&k!=2)return 1;
 if(k==2&&a&&!valid_addr(a))return 2;
 kind=k;address=a;stage=1;ready=0;error=0;scan_index=0;dirty=1;pos=0;cursor_set=0;clock_on=0;rtc_screen=0;updates=0;retries=0;last_twi=0;due_at=now+20;memset(display,' ',32);
 if(k==1){PORTB&=~(_BV(PB3)|_BV(PB4));DDRB|=_BV(DDB3)|_BV(DDB4);PORTD&=~(_BV(PD2)|_BV(PD3)|_BV(PD5)|_BV(PD6)|_BV(PD7));DDRD|=_BV(DDD2)|_BV(DDD3)|_BV(DDD5)|_BV(DDD6)|_BV(DDD7);}
 else{twi_recover();}return 0;
}
static uint8_t monthdays(uint8_t y,uint8_t m){if(m==2)return (y%4==0)?29:28;return (m==4||m==6||m==9||m==11)?30:31;}
static void digits(uint8_t*p,uint8_t n){p[0]='0'+n/10;p[1]='0'+n%10;}
static void clock_format(void){memset(display,' ',32);digits(display,date[0]);display[2]='/';digits(display+3,date[1]);display[5]='/';display[6]='2';display[7]='0';digits(display+8,date[2]);digits(display+16,date[3]);display[18]=':';digits(display+19,date[4]);display[21]=':';digits(display+22,date[5]);dirty=1;pos=0;cursor_set=0;}
uint8_t lcd_set_clock(const uint8_t*f,uint16_t now){
 if(!kind)return 1;
 if(f[1]<1||f[1]>12||f[2]>99||f[0]<1||f[0]>monthdays(f[2],f[1])||f[3]>23||f[4]>59||f[5]>59)return 2;
 memcpy(date,f,6);clock_on=1;rtc_screen=0;clock_at=now+1000;clock_format();return 0;
}
uint8_t lcd_set_text(const uint8_t*t){if(!kind)return 1;clock_on=0;rtc_screen=0;for(uint8_t i=0;i<32;i++)display[i]=(t[i]>=32&&t[i]<=126)?t[i]:'?';dirty=1;pos=0;cursor_set=0;return 0;}
uint8_t lcd_set_rtc_header(const uint8_t*t){
 if(!kind)return 1;
 for(uint8_t i=0;i<16;i++)if(t[i]<32||t[i]>126)return 2;
 if(clock_on==2&&!memcmp(display,t,16))return 0;
 memcpy(display,t,16);
 if(clock_on!=2){clock_on=2;rtc_screen=0;rtc_quality_display=0;rtc_temp_valid=0;rtc_temp_q=0;rtc_dst=0;memset(date,0,6);memcpy_P(display+16,PSTR("--:--:-- --/-- !"),16);}
 dirty=1;pos=0;cursor_set=0;return 0;
}
void lcd_status(uint8_t*out){out[0]=kind;out[1]=ready;out[2]=address;out[3]=error;out[4]=clock_on!=0;out[5]=(uint8_t)updates;out[6]=updates>>8;memcpy(out+7,date,6);out[13]=last_twi;out[14]=retries;}
static void clock_increment(void){if(++date[5]==60){date[5]=0;if(++date[4]==60){date[4]=0;if(++date[3]==24){date[3]=0;if(++date[0]>monthdays(date[2],date[1])){date[0]=1;if(++date[1]==13){date[1]=1;date[2]=(date[2]+1)%100;}}}}}}
static void lcd_fail(uint8_t code,uint16_t now){
 ready=0;error=code;
 if(kind==2){if(retries<255)retries++;stage=1;dirty=1;pos=0;cursor_set=0;
 uint8_t shift=retries>5?5:retries;due_at=now+(uint16_t)(50u<<shift);twi_recover();}
}
void lcd_tick(uint16_t now){
 if(!kind)return;
 if(clock_on==1&&!rtc_screen&&due(now,clock_at)){clock_at+=1000;clock_increment();clock_format();}
 if(!due(now,due_at))return;
 due_at=now+1;
 if(!ready){
  uint8_t ok=1;
  if(stage==1){if(kind==2){if(!address){uint8_t i=scan_index++;uint8_t a=i==0?0x27:i==1?0x3f:i<9?0x20+i-2:0x38+i-9;if(i>=16){scan_index=0;lcd_fail(1,now);return;}if(!twi_send(a,0,0))return;address=a;}else if(!twi_send(address,0,0)){lcd_fail(1,now);return;}}stage++;return;}
  if(stage==2||stage==3||stage==4){ok=nibble(3,0);if(stage==2)due_at=now+5;}
  else if(stage==5)ok=nibble(2,0);else if(stage==6)ok=send_byte(0x28,0);else if(stage==7)ok=send_byte(0x0c,0);else if(stage==8)ok=send_byte(0x06,0);else if(stage==9){ok=send_byte(1,0);due_at=now+3;}else{ready=1;error=0;return;}
  if(!ok){lcd_fail(2,now);return;}stage++;return;
 }
 if(!dirty)return;
 if((pos==0||pos==16)&&!cursor_set){if(!send_byte(pos==0?0x80:0xc0,0)){lcd_fail(3,now);return;}cursor_set=1;return;}
 if(!send_byte(display[pos],1)){lcd_fail(3,now);return;}pos++;cursor_set=0;if(pos==32){dirty=0;updates++;retries=0;error=0;last_twi=0;}
}

uint8_t lcd_rtc_enabled(void){return kind&&clock_on;}
void lcd_rtc_display(const uint8_t*f,uint8_t q,int16_t t,uint8_t valid,uint8_t dst){
 if(!kind||!clock_on)return;
 if(rtc_screen&&rtc_quality_display==q&&rtc_temp_valid==valid&&rtc_temp_q==t&&rtc_dst==dst&&!memcmp(date,f,6))return;
 rtc_screen=1;rtc_quality_display=q;rtc_temp_valid=valid;rtc_temp_q=t;rtc_dst=dst;memcpy(date,f,6);
 if(clock_on==2){
  uint8_t*p=display+16;
  if(q){digits(p,date[3]);p[2]=':';digits(p+3,date[4]);p[5]=':';digits(p+6,date[5]);p[8]=' ';digits(p+9,date[0]);p[11]='/';digits(p+12,date[1]);p[14]=' ';p[15]=q==3?'H':q==4?'R':' ';}
  else memcpy_P(p,PSTR("--:--:-- --/-- !"),16);
  if(!dirty||pos>=16){dirty=1;pos=16;cursor_set=0;}
  return;
 }
 memset(display,' ',32);
 if(q){digits(display,date[0]);display[2]='/';digits(display+3,date[1]);display[5]='/';display[6]='2';display[7]='0';digits(display+8,date[2]);digits(display+16,date[3]);display[18]=':';digits(display+19,date[4]);display[21]=':';digits(display+22,date[5]);}
 else{memcpy_P(display,PSTR("--/--/----"),10);memcpy_P(display+16,PSTR("--:--:--"),8);}
 if(!q){memcpy_P(display+11,PSTR("LT"),2);}else if(dst){memcpy_P(display+11,PSTR("EEST"),4);}else{memcpy_P(display+11,PSTR("EET"),3);}display[15]=q==3?'H':q==4?'R':q==0?'!':' ';
 uint8_t i=26;if(!valid){memcpy_P(display+i,PSTR("--.-C"),5);}else{
  if(t<0){display[i++]='-';t=-t;}uint8_t whole=(uint8_t)(t/4),fraction=(uint8_t)((t%4*10+2)/4);
  if(whole>=10){display[i++]='0'+whole/10;}display[i++]='0'+whole%10;display[i++]='.';display[i++]='0'+fraction;display[i]='C';
 }
 dirty=1;pos=0;cursor_set=0;
}
void lcd_rtc_buffer(uint8_t*p){p[0]=rtc_screen;p[1]=rtc_quality_display;p[2]=rtc_temp_valid;p[3]=(uint8_t)rtc_temp_q;p[4]=rtc_temp_q>>8;p[5]=rtc_dst;memcpy(p+6,display,32);}
