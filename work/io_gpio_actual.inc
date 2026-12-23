static bool ioGPIO(uint8_t op,uint8_t a,uint8_t b,uint8_t c,uint8_t&v,bool validate=false){
 if(op==IO_WRITE){if(!ioPin(a)||(ioMode[a]!=OUT&&ioMode[a]!=OD)||c>1)return false;if(!validate){if(ioMode[a]==OUT)digitalWrite(a,c);else pinMode(a,c?INPUT:OUTPUT);v=c;}return true;}
 if(op==IO_READ){if(!ioPin(a)||!ioMode[a]||ioMode[a]>OD)return false;if(!validate)v=digitalRead(a);return true;}
 if(op!=IO_PORT)return false;
 bool rd=a&128;a&=127;uint8_t start=a*8;if(a>2)return false;
 for(uint8_t p=start,mask=b;mask;p++,mask>>=1)if(mask&1){if(!ioPin(p)||(rd?(!ioMode[p]||ioMode[p]>OD):ioMode[p]!=OUT))return false;}
 if(validate)return true;v=rd?0:c&b;
 for(uint8_t p=start,mask=b,bit=1;mask;p++,mask>>=1,bit<<=1)if(mask&1){if(rd){if(digitalRead(p))v|=bit;}else digitalWrite(p,(c&bit)!=0);}
 return true;
}
