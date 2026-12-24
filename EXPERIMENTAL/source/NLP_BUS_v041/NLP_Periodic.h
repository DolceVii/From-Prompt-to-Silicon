#pragma once
#include "NLP_RTC.h"
// One reversible local service, started only by typed committed batch op13.
// Time bounded by TTL (<2^31 ms), no persistence or automatic arm.
uint8_t periodicMode=0,periodicPin=255;
static uint8_t periodicStep=0,periodicLevel=0,periodicReason=0,periodicBcd[3];
static uint16_t periodicOwner=0,periodicPeriod=0;
static uint32_t periodicUntil=0,periodicDue=0,periodicStart=0,periodicAnchor=0,periodicShown=0;
static void periodicStop(uint8_t reason){
 uint8_t old=periodicMode;if(!old)return;periodicMode=0;periodicReason=reason;
 if(old==1){digitalWrite(periodicPin,LOW);ioResetPin(periodicPin);}
 else if(old>=2)ioRelease(1);
 periodicPin=255;periodicOwner=0;
}
static bool periodicCommand(uint8_t op,uint16_t owner,int32_t&result){
 // TTL uint16 seconds, a verified pin or singleton supported LCD address.
 if(op==0){if(periodicMode&&owner!=periodicOwner&&owner!=config.id)return false;periodicStop(1);result=0;return true;}
 if(periodicMode)return false;
 uint16_t ttl=read16(ioBuffer+(op==1?3:op==2?4:2));if(!ttl)return false;
 uint32_t now=millis();
 if(op==1){uint8_t pin=ioBuffer[0];uint16_t period=read16(ioBuffer+1);
  if(period<50||period>30000||!ioPin(pin)||ioMode[pin])return false;
  digitalWrite(pin,LOW);pinMode(pin,OUTPUT);ioMode[pin]=OUT;periodicPin=pin;periodicPeriod=period;periodicLevel=0;periodicDue=now+period;
 }else if(op==2||op==3){
  uint32_t anchor=(uint32_t(ioBuffer[1])<<16)|read16(ioBuffer+2);
  if(ioBuffer[0]!=0x27||(op==2?anchor>=86400UL:ioBuffer[1]!=0x68)||!ioConfigure(1,0,0))return false;
  periodicAnchor=anchor;periodicStart=now;periodicDue=now+50;periodicStep=0;periodicShown=0xffffffffUL;
 }else return false;
 periodicOwner=owner;periodicUntil=now+1000UL*ttl;periodicMode=op;periodicReason=0;result=0;return true;
}
// Standard verified PCF8574 wiring: P0=RS, P1=RW low, P2=E, P3=backlight.
static bool periodicLCD(uint8_t v,bool rs,bool nibble=false){
 uint8_t hi=(v&0xf0)|uint8_t(rs)|8,lo=(uint8_t)(v<<4)|uint8_t(rs)|8;
 uint8_t data[6]={hi,uint8_t(hi|4),hi,lo,uint8_t(lo|4),lo};uint8_t len=nibble?3:6;
 return ioI2cTransfer(0x27,data,len,0)==0;
}
static uint8_t toBcd(uint8_t v){return ((v/10)<<4)|(v%10);}
static void periodicTick(uint32_t now,bool idle){
 if(!periodicMode)return;
 if(due(now,periodicUntil)){periodicStop(2);return;}
 if((periodicMode!=3||periodicStep<=8)&&!due(now,periodicDue))return;
 if(periodicMode==1){
  // Preserve the phase established on START, skipping overdue edges rather
  // than accumulating drift or replaying a burst of transitions.
  uint32_t late=now-periodicDue;
  bool toggle=true;
  if(late>=periodicPeriod){toggle=!(late/periodicPeriod&1);late%=periodicPeriod;}
  if(toggle){periodicLevel^=1;digitalWrite(periodicPin,periodicLevel);}
  periodicDue=now+periodicPeriod-late;return;
 }
 if(!idle)return;
 // A single short Wire transaction per idle loop, never an I2C delay loop.
 if(periodicStep<8){
  static const uint8_t init[]={0x30,0x30,0x30,0x20,0x28,0x0c,0x01,0x06};
  if(!periodicLCD(init[periodicStep],false,periodicStep<4)){periodicStop(3);return;}
  periodicDue=now+(periodicStep==0?5:periodicStep==6?2:1);periodicStep++;return;
 }
 if(periodicStep==8){
  uint32_t seconds;
  if(periodicMode==3){if(!rtcRead(periodicBcd)){periodicStop(3);return;}periodicDue=now+1000;periodicStep=18;return;}
  seconds=(periodicAnchor+(now-periodicStart)/1000UL)%86400UL;
  if(seconds==periodicShown)return;
  periodicShown=seconds;
  uint8_t base=seconds>=43200UL?12:0;uint16_t halfDay=(uint16_t)(base?seconds-43200UL:seconds);uint16_t rem=halfDay%3600U;periodicBcd[0]=toBcd(base+halfDay/3600U);periodicBcd[1]=toBcd(rem/60U);periodicBcd[2]=toBcd(rem%60U);
  if(!periodicLCD(0x80,false)){periodicStop(3);return;}periodicStep=9;return;
 }
 if(periodicStep==18){if(!periodicLCD(0x80,false)){periodicStop(3);return;}periodicStep=9;return;}
 uint8_t pos=periodicStep-9,chr=':';
 if(pos!=2&&pos!=5){uint8_t val=periodicBcd[pos/3];chr='0'+((pos==0||pos==3||pos==6)?val>>4:val&15);}
 if(!periodicLCD(chr,true)){periodicStop(3);return;}
 if(++periodicStep==17)periodicStep=8;
}

