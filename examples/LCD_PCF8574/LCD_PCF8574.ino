#include <Wire.h>
// PCF8574: P0=RS, P1=RW, P2=E, P3=BL, P4..P7=D4..D7.
const uint8_t lcdAddress=0x27;
void lcdNibble(uint8_t n,uint8_t rs){
  uint8_t b=(n&0xF0)|0x08|rs;
  Wire.beginTransmission(lcdAddress);Wire.write(b|4);Wire.write(b);Wire.endTransmission();
}
void lcdByte(uint8_t v,uint8_t rs){lcdNibble(v,rs);lcdNibble(v<<4,rs);}
void setup(){
  Wire.begin();Wire.setClock(100000);Wire.setWireTimeout(2500,true);
  digitalWrite(A4,LOW);digitalWrite(A5,LOW);
  delay(50);lcdNibble(0x30,0);delay(5);lcdNibble(0x30,0);delay(1);lcdNibble(0x30,0);lcdNibble(0x20,0);
  lcdByte(0x28,0);lcdByte(0x0C,0);lcdByte(1,0);delay(2);lcdByte(6,0);
  const char *s="NLP-BUS";while(*s)lcdByte(*s++,1);
}
void loop(){}
