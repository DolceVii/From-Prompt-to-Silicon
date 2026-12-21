// Software SPI mode 0, clock D6 rather than reserved D13.
const uint8_t cs=5,clk=6,mosi=7,miso=9;
uint8_t spiTransfer(uint8_t value){
 uint8_t r=0;for(uint8_t i=0;i<8;i++){digitalWrite(mosi,value&128);value<<=1;digitalWrite(clk,HIGH);r=(r<<1)|digitalRead(miso);digitalWrite(clk,LOW);}return r;
}
void setup(){pinMode(cs,OUTPUT);digitalWrite(cs,HIGH);pinMode(clk,OUTPUT);pinMode(mosi,OUTPUT);pinMode(miso,INPUT);}
void loop(){} // Call spiTransfer only for short transactions, with CS managed by application.
