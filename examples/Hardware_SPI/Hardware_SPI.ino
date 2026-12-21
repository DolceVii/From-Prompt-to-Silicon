#include <SPI.h>
// Requires external pull-up on each chip-select, including during reset/OTA.
void setup(){digitalWrite(10,HIGH);pinMode(10,OUTPUT);SPI.begin();}
uint8_t transferByte(uint8_t v){
 SPI.beginTransaction(SPISettings(1000000,MSBFIRST,SPI_MODE0));
 digitalWrite(10,LOW);uint8_t r=SPI.transfer(v);digitalWrite(10,HIGH);SPI.endTransaction();return r;
}
void loop(){} // Device-specific commands must be added by the application.
