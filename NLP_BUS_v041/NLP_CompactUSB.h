#pragma once
#ifndef NLP_HELPER
#define NLP_HELPER 0
#endif
// USB-only envelope, never emitted as a bus frame. Existing 17B frame and CRC retained.
enum UsbKind:uint8_t { USB_HELLO=224,USB_IDENTITY=225,USB_INFO=226,USB_ACK=227,USB_CONTROL=228,USB_CONTROL_RESULT=229 };
enum UsbAck:uint8_t { USB_TX_OK=0,USB_QUEUED=1,USB_INVALID=2,USB_BUSY=3,USB_NO_CONFIRMATION=4 };
static uint8_t usbCount=0;static Frame usbFrame;static uint32_t usbUntil;
static bool usbWarned=false;
static bool usbFW(uint8_t k){return (k>=FW_ENTER&&k<=FW_FINISH)||k==FW_ENTER_LO||k==FW_ENTER_HI||k==FW_BURST||k==FW_QUERY;}
static void usbWrite(const Frame& f){
 if(!usbSession)return;
 Serial.write((uint8_t)0xA5);Serial.write((uint8_t)0x5A);Serial.write(f.b,17);
}
static void usbAck(const Frame&f,uint8_t result){
 Frame r=frameHeader(USB_ACK,0,f.b[6]);r.b[7]=f.b[3];r.b[8]=result;
 memcpy(r.b+9,f.b+4,2);memcpy(r.b+11,f.b+15,2);seal(r);usbWrite(r);
}
static void usbHello(uint8_t seq){
 usbSession=true;
 Frame f=frameHeader(USB_IDENTITY,0,seq);write64(f.b+7,nodeUid);seal(f);usbWrite(f);
 f=frameHeader(USB_INFO,0,seq);write32(f.b+7,NLP_HELPER?0x5FFFFFUL:0x2EFFFFFUL);write16(f.b+11,0x0900);
 f.b[13]=NLP_MCU;f.b[14]=NLP_PHY_DIV;seal(f);usbWrite(f);
}
static void usbControl(const Frame&f){
 uint8_t op=f.b[7];uint16_t arg=read16(f.b+13);
 if(read32(f.b+8)||f.b[12]||(op!=2&&(!NLP_HELPER||op!=5)&&arg)||op<1||op>(NLP_HELPER?5:4)){usbAck(f,USB_INVALID);return;}
 if((op==2||op==3)&&(pending||queueCount)){usbAck(f,USB_BUSY);return;}
 #if NLP_HELPER
 if(op==5&&!helperGrant(arg)){usbAck(f,USB_INVALID);return;}
 #endif
 if(op==2&&!permanentId(arg)){usbAck(f,USB_INVALID);return;}
 Frame r=frameHeader(USB_CONTROL_RESULT,0,f.b[6]);r.b[7]=op;
 #if NLP_HELPER
 if(op==5)r.b[8]=helperOwner;
 #endif
 if(op==1)r.b[8]=EEPROM.read(BOOT_PRESENT_ADDR)==BOOT_PRESENT;
 seal(r);usbWrite(r);
 if(op==2)startJoin(arg);
 else if(op==3)renewUID();
 else if(op==4){identifying=true;identifyState=false;identifyNext=millis();identifyUntil=millis()+4000;}
}
static void usbAccept(const Frame&f){
 if(f.b[2]!=VERSION||read16(f.b+15)!=crc16(f.b,15))return;
 uint16_t src=read16(f.b),dst=read16(f.b+4);uint8_t kind=f.b[3];
 if(kind==USB_HELLO&&!src&&!dst&&!read32(f.b+7)&&!read32(f.b+11)){if(joined)usbHello(f.b[6]);return;}
 if(!usbSession||!joined)return;
 if(src!=config.id){usbAck(f,USB_INVALID);return;}
 if(kind==USB_CONTROL){if(dst==config.id)usbControl(f);else usbAck(f,USB_INVALID);return;}
 if(kind==DISCOVER&&dst==0&&!read32(f.b+7)&&!read32(f.b+11)){usbAck(f,queueFrame(f)?USB_QUEUED:USB_BUSY);return;}
 if(!permanentId(dst)){usbAck(f,USB_INVALID);return;}
 #if NLP_HELPER
 if(kind==HELP_REQUEST){usbAck(f,helperForward(f)?USB_QUEUED:USB_INVALID);return;}
 if(dst==config.id&&(ibRequest(kind)||kind==S_SET||usbFW(kind)||kind==IDENTIFY))helperErase();
 #endif
 if(ibRequest(kind)){
  if(dst==config.id){ibDispatch(f,true);usbAck(f,USB_TX_OK);}
  else usbAck(f,queueFrame(f)?USB_QUEUED:USB_BUSY);
  return;
 }
 if(usbFW(kind)){
  if(dst!=config.id){usbAck(f,queueFrame(f)?USB_QUEUED:USB_BUSY);return;}
  if(kind!=FW_ENTER&&kind!=FW_ENTER_LO&&kind!=FW_ENTER_HI){usbAck(f,USB_INVALID);return;}
  if(read32(f.b+7)||(kind==FW_ENTER&&read32(f.b+11))){usbAck(f,USB_INVALID);return;}
  if(pending||queueCount){usbAck(f,USB_BUSY);return;}
  firmwareEnter(f);if(queueCount==1){usbWrite(queue[0]);popFrame();}return;
 }
 if(kind==S_GET||kind==S_SET){
  if(pending){usbAck(f,USB_BUSY);return;}
  if(dst==config.id){if(!executeLocal(f,true))usbAck(f,USB_INVALID);return;}
  pendingFrame=f;pending=true;ownMatched=false;attempts=0;dueAt=millis()+8+(config.id%17)*3;return;
 }
 if(kind==DESCRIBE&&dst!=config.id&&!read32(f.b+7)&&!read32(f.b+11)){usbAck(f,queueFrame(f)?USB_QUEUED:USB_BUSY);return;}
 if(kind==IDENTIFY&&dst==config.id&&read32(f.b+11)<=65533UL&&permanentId((uint16_t)read32(f.b+11))&&read32(f.b+7)==0x00000200UL){
   usbAck(f,queueFrame(f)?USB_QUEUED:USB_BUSY);return;
 }
 usbAck(f,USB_INVALID);
}
static void serialService(){
 if(usbCount&&due(millis(),usbUntil))usbCount=0;
 if(!Serial.available())return;
 uint8_t b=Serial.read();
 if(!usbCount){
  if(b==0xA5){usbCount=1;usbUntil=millis()+100;}
  else if(!usbWarned&&b>=32&&b<=126){usbWarned=true;Serial.println(F("NLP-COMPACT V22 BINARY REQUIRED"));}
  return;
 }
 if(usbCount==1){usbCount=b==0x5A?2:(b==0xA5?1:0);return;}
 usbFrame.b[usbCount-2]=b;
 if(++usbCount==19){usbCount=0;usbAccept(usbFrame);}
}


