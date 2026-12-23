#pragma once
// DS3231 datasheet rev10: snapshot via pointer-only write and repeated START.
// Explicitly provisioned only. Never set time, clear OSF, or write a data register.
static uint8_t rtcBcd(uint8_t v,uint8_t max){uint8_t r=(v>>4)*10+(v&15);return (v&15)>9||r>max?255:r;}
static bool rtcDecode(const uint8_t*p,uint8_t status,uint32_t&out){
 if(status&128||p[2]&128||p[3]<1||p[3]>7)return false;
 uint8_t sec=rtcBcd(p[0],59),minute=rtcBcd(p[1],59),h=p[2],day=rtcBcd(p[4],31),month=rtcBcd(p[5],12),year=rtcBcd(p[6],99);
 if(h&64){uint8_t hour=rtcBcd(h&31,12);if(!hour||hour==255)return false;h=hour%12+((h&32)?12:0);}
 else h=rtcBcd(h,23);
 if(sec==255||minute==255||h==255||year==255||!day||!month||month==255)return false;
 // A user-provisioned 2000..2099 epoch; century bit is intentionally rejected.
 uint8_t maxDay=month==2?28+!(year&3):30+((month+(month>7))&1);
 if(day>maxDay)return false;
 out=3600UL*h+60UL*minute+sec;return true;
}
static bool rtcRead(uint32_t&out){
 Wire.clearWireTimeoutFlag();Wire.beginTransmission(0x68);Wire.write((uint8_t)0);
 if(Wire.endTransmission(false)||Wire.getWireTimeoutFlag())return false;
 if(Wire.requestFrom((uint8_t)0x68,(uint8_t)16,(uint8_t)true)!=16||Wire.getWireTimeoutFlag())return false;
 uint8_t data[7];for(uint8_t i=0;i<7;i++)data[i]=Wire.read();for(uint8_t i=7;i<15;i++)Wire.read();return rtcDecode(data,Wire.read(),out);
}
