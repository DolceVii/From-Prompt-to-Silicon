#pragma once
// DS3231 datasheet rev10: snapshot via pointer-only write and repeated START.
// Explicitly provisioned only. Never set time, clear OSF, or write a data register.
static bool rtcBcdValid(uint8_t v,uint8_t max){return (v&15)<=9&&v<=max;}
static bool rtcDecode(const uint8_t*p,uint8_t status,uint8_t*out){
 if((status&128)||(p[2]&128)||p[3]<1||p[3]>7)return false;
 uint8_t sec=p[0],minute=p[1],h=p[2],day=p[4],month=p[5],year=p[6];
 if(h&64){bool pm=h&32;h&=31;if(!h||!rtcBcdValid(h,0x12))return false;if(h==0x12)h=0;if(pm){h+=0x12;if((h&15)>9)h+=6;}}
 else if(!rtcBcdValid(h,0x23))return false;
 if(!rtcBcdValid(sec,0x59)||!rtcBcdValid(minute,0x59)||!rtcBcdValid(year,0x99)||!month||!rtcBcdValid(month,0x12)||!day)return false;
 uint8_t maxDay=month==2?(((year+((year>>4)<<1))&3)==0?0x29:0x28):(((month+(month>7))&1)?0x31:0x30);
 if(!rtcBcdValid(day,maxDay))return false;
 out[0]=h;out[1]=minute;out[2]=sec;return true;
}
static bool rtcRead(uint8_t*out){
 uint8_t data[16]={0},len=1;
 return ioI2cTransfer(0x68,data,len,16)==16&&rtcDecode(data,data[15],out);
}

