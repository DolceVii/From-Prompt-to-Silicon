#pragma once
#ifndef NLP_ENABLE_DS18B20
#define NLP_ENABLE_DS18B20 1
#endif
#ifndef NLP_ENABLE_TMP102
#define NLP_ENABLE_TMP102 1
#endif
#if NLP_ENABLE_TMP102 && (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
#include <Wire.h>
#endif
// Drivers ανεξάρτητοι από το transport και από την ονομασία της δυνατότητας.
enum Driver : uint8_t { GPIO_OUT=1, GPIO_IN=2, PWM_OUT=3, ADC_IN=4, DS18B20=5, GPIO_PULLUP=6, TMP102=7 };
enum ValueType : uint8_t { NONE=0, BOOLEAN=1, INTEGER=2, FIXED_MILLI=3 };
struct Capability { char name[17]; char unit[5]; uint8_t driver,pin; };
struct Runtime { int32_t value; uint32_t next; uint8_t state; bool valid; };
static uint8_t typeOf(uint8_t d) { return (d==DS18B20||d==TMP102)?FIXED_MILLI:(d==PWM_OUT||d==ADC_IN?INTEGER:BOOLEAN); }
static uint8_t accessOf(uint8_t d) { return d==GPIO_OUT||d==PWM_OUT?3:1; }
static bool allowedPin(uint8_t p) { return p>=2 && p<=19 && p!=8 && p!=13; }
static bool validDriver(uint8_t d,uint8_t p) {
  if(d==TMP102)return p>=0xC8&&p<=0xCB; // 0x80 | 7-bit I2C address
  if(!allowedPin(p)||d<GPIO_OUT||d>GPIO_PULLUP)return false;
  if(d==PWM_OUT)return p==3||p==5||p==6||p==9||p==10||p==11;
  if(d==ADC_IN)return p>=14;
  return true;
}
static const char* driverName(uint8_t d) {
  switch(d){case GPIO_OUT:return "GPIO_OUT";case GPIO_IN:return "GPIO_IN";case PWM_OUT:return "PWM";case ADC_IN:return "ADC";case DS18B20:return "DS18B20";case GPIO_PULLUP:return "GPIO_PULLUP";case TMP102:return "TMP102";case 8:return "IO_RAW";default:return "?";}
}
static uint8_t driverCode(const char*s){for(uint8_t d=1;d<=TMP102;d++)if(!strcmp(s,driverName(d)))return d;return 0;}
// Μεταδεδομένα γνωστά σε όλα τα προφίλ, εκτέλεση μόνο στο κατάλληλο προφίλ.
static bool enabledDriver(uint8_t d){
  if(d==DS18B20)return NLP_ENABLE_DS18B20;
  if(d==TMP102)return NLP_ENABLE_TMP102;
  return d>=GPIO_OUT&&d<=GPIO_PULLUP;
}
#ifndef NLP_RESERVED_PINS
#define NLP_RESERVED_PINS 0UL
#endif
static bool localResourceAllowed(const Capability&c){
#if NLP_RESERVED_PINS
  if(c.driver==TMP102?(NLP_RESERVED_PINS & ((1UL<<18)|(1UL<<19))):(NLP_RESERVED_PINS & (1UL<<c.pin)))return false;
#endif
  return enabledDriver(c.driver)&&(!NLP_ENABLE_TMP102||c.driver==TMP102||(c.pin!=18&&c.pin!=19));}
static bool resourceConflict(const Capability&a,const Capability&b){
  if(a.driver==TMP102&&b.driver==TMP102)return a.pin==b.pin;
  if(a.driver==TMP102)return b.pin==18||b.pin==19;
  if(b.driver==TMP102)return a.pin==18||a.pin==19;
  return a.pin==b.pin;
}
static void stopDriver(const Capability&c){if(c.driver==TMP102)return;if(c.driver==PWM_OUT)analogWrite(c.pin,0);digitalWrite(c.pin,LOW);pinMode(c.pin,INPUT);}
static void startDriver(const Capability&c,Runtime&r){
  r={};
  if(c.driver==TMP102){
#if NLP_ENABLE_TMP102 && (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
    Wire.begin();Wire.setClock(100000);Wire.setWireTimeout(2500,true);
    // Οι AVR εσωτερικές pull-up προς 5V δεν επιτρέπονται στο 3.3V TMP102.
    digitalWrite(A4,LOW);digitalWrite(A5,LOW);
#endif
    return;
  }
  digitalWrite(c.pin,LOW);
  pinMode(c.pin,c.driver==GPIO_OUT||c.driver==PWM_OUT?OUTPUT:(c.driver==GPIO_PULLUP?INPUT_PULLUP:INPUT));
  if(c.driver==PWM_OUT)analogWrite(c.pin,0);
}
static bool writeDriver(const Capability&c,Runtime&r,int32_t v){
  if(c.driver==GPIO_OUT&&v>=0&&v<=1){digitalWrite(c.pin,v?HIGH:LOW);return true;}
  if(c.driver==PWM_OUT&&v>=0&&v<=255){analogWrite(c.pin,(uint8_t)v);r.value=v;return true;}
  return false;
}
static bool readDriver(const Capability&c,Runtime&r,int32_t&v){
  switch(c.driver){case GPIO_OUT:case GPIO_IN:case GPIO_PULLUP:v=digitalRead(c.pin);return true;
    case PWM_OUT:v=r.value;return true;
    case ADC_IN:v=analogRead(c.pin);return true;
    case DS18B20:case TMP102:if(r.valid){v=r.value;return true;}return false;
  }return false;
}
// DS18B20: ανεξάρτητη τοπική 1-Wire γραμμή, κανονική τροφοδοσία, μία συσκευή ανά pin.
static uint8_t owCRC(const uint8_t*p,uint8_t n){uint8_t c=0;while(n--){uint8_t b=*p++;for(uint8_t i=0;i<8;i++){uint8_t m=(c^b)&1;c>>=1;if(m)c^=0x8c;b>>=1;}}return c;}
static bool decodeTemperature(const uint8_t*s,int32_t&v){
  if(owCRC(s,8)!=s[8])return false;
  int16_t raw=(int16_t)((uint16_t)s[0]|((uint16_t)s[1]<<8));
  if(raw< -880||raw>2000)return false;v=(int32_t)raw*1000/16;return true;
}
#if NLP_ENABLE_DS18B20 && (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
static bool owReset(uint8_t p){
  digitalWrite(p,LOW);pinMode(p,OUTPUT);delayMicroseconds(500);pinMode(p,INPUT);delayMicroseconds(70);
  bool ok=!digitalRead(p);delayMicroseconds(410);return ok&&digitalRead(p);
}
static void owWrite(uint8_t p,uint8_t b){
  for(uint8_t i=0;i<8;i++,b>>=1){
    uint8_t s=SREG;cli();pinMode(p,OUTPUT);
    if(b&1){delayMicroseconds(5);pinMode(p,INPUT);SREG=s;delayMicroseconds(60);}
    else{delayMicroseconds(60);pinMode(p,INPUT);SREG=s;delayMicroseconds(5);}
  }
}
static uint8_t owRead(uint8_t p){
  uint8_t b=0;
  // Άμεση πρόσβαση στο port για σταθερό χρονισμό του read slot.
  volatile uint8_t *d=portModeRegister(digitalPinToPort(p)),*in=portInputRegister(digitalPinToPort(p));
  uint8_t mask=digitalPinToBitMask(p);
  for(uint8_t i=0;i<8;i++){
    uint8_t s=SREG;cli();*d|=mask;delayMicroseconds(3);*d&=~mask;delayMicroseconds(9);
    if(*in&mask)b|=1<<i;SREG=s;delayMicroseconds(52);
  }return b;
}
static void serviceDS(const Capability&c,Runtime&r,uint32_t now){
  if(c.driver!=DS18B20||(int32_t)(now-r.next)<0)return;
  if(!r.state){
    if(owReset(c.pin)){owWrite(c.pin,0xcc);owWrite(c.pin,0x44);r.state=1;r.next=now+800;}
    else{r.valid=false;r.next=now+1000;}
  }else{
    uint8_t s[9];r.valid=false;
    if(owReset(c.pin)){owWrite(c.pin,0xcc);owWrite(c.pin,0xbe);for(uint8_t i=0;i<9;i++)s[i]=owRead(c.pin);r.valid=decodeTemperature(s,r.value);}
    r.state=0;r.next=now+1000;
  }
}
#else
static void serviceDS(const Capability&,Runtime&,uint32_t){}
#endif

// TMP102: διαβάζει configuration και temperature, σε κανονικό/extended mode.
static int32_t decodeTMP102(uint16_t word,bool extended){
  uint16_t n=word>>(extended?3:4);
  int16_t signedRaw=(int16_t)n;
  if(n&(extended?0x1000:0x0800))signedRaw-=(extended?8192:4096);
  return ((int32_t)signedRaw*625)/10; // 0.0625 °C ανά LSB
}
#if NLP_ENABLE_TMP102 && (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
static bool tmpRegister(uint8_t address,uint8_t reg,uint16_t&v){
  Wire.clearWireTimeoutFlag();
  Wire.beginTransmission(address);Wire.write(reg);
  if(Wire.endTransmission(false)!=0||Wire.getWireTimeoutFlag())return false;
  if(Wire.requestFrom(address,(uint8_t)2,(uint8_t)true)!=2||Wire.getWireTimeoutFlag())return false;
  uint8_t hi=Wire.read(),lo=Wire.read();
  v=((uint16_t)hi<<8)|lo;return true;
}
#endif
static void serviceDriver(const Capability&c,Runtime&r,uint32_t now){
  if(c.driver==DS18B20){serviceDS(c,r,now);return;}
#if NLP_ENABLE_TMP102 && (defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328PB__))
  if(c.driver==TMP102&&(int32_t)(now-r.next)>=0){
    r.next=now+1000;uint16_t cfg,temp;
    r.valid=tmpRegister(c.pin&0x7f,1,cfg)&&tmpRegister(c.pin&0x7f,0,temp);
    if(r.valid)r.value=decodeTMP102(temp,cfg&0x10);
  }
#endif
}
