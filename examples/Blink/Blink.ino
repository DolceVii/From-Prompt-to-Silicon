void setup(){ pinMode(5,OUTPUT); }
void loop(){ static uint32_t next=0; if((int32_t)(millis()-next)>=0){next=millis()+500;digitalWrite(5,!digitalRead(5));} }
