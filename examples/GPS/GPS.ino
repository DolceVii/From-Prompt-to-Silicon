#include <SoftwareSerial.h>
SoftwareSerial gps(6,7);
char nmea[83];uint8_t pos=0;volatile uint16_t sentences=0;
void setup(){gps.begin(9600);}
void loop(){if(gps.available()){char c=gps.read();if(c=='$')pos=0;if(pos<82)nmea[pos++]=c;if(c=='\n'){nmea[pos]=0;sentences++;pos=0;}}}
