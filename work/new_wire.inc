static Frame frameHeader(uint8_t kind,uint16_t origin,uint8_t seq) {
  Frame f={};
  write16(f.b,wireId()); f.b[2]=VERSION;f.b[3]=kind;write16(f.b+4,origin);f.b[6]=seq;
  return f;
}
static Frame makeFrame(uint8_t kind,uint16_t origin,uint8_t seq,
                       uint8_t sub,uint8_t sel,uint8_t type,uint8_t unit,uint32_t val) {
  Frame f=frameHeader(kind,origin,seq);
  f.b[7]=sub; f.b[8]=sel; f.b[9]=type; f.b[10]=unit;
  write32(f.b+11,val);
  write16(f.b+15,crc16(f.b,15));
  return f;
}
static Frame identityFrame(uint8_t kind,uint8_t report=0) {
  Frame f=frameHeader(kind,wireId(),report);
  write64(f.b+7,nodeUid); write16(f.b+15,crc16(f.b,15)); return f;
}
static Frame semanticFrame(uint8_t kind,uint16_t target,uint8_t seq,uint32_t key,uint32_t value){
  Frame f=frameHeader(kind,target,seq);write32(f.b+7,key);write32(f.b+11,value);write16(f.b+15,crc16(f.b,15));return f;
}
static void seal(Frame&f){write16(f.b+15,crc16(f.b,15));}
static void serviceAnnouncement(){
 if(queueCount>=2||pending)return;
 if(annIndex){
  if(annTarget&&annPart!=7){
   Frame f=frameHeader(DESC_END,annTarget,annSeq);f.b[11]=1;
   f.b[12]=NLP_ENABLE_DS18B20|(NLP_ENABLE_TMP102<<1);f.b[13]=NLP_MCU;f.b[14]=NLP_PHY_DIV;
   seal(f);if(queueFrame(f))annPart=7;
  }
  return;
 }
 Frame f=frameHeader(DESC0+annPart,annTarget,annSeq);write32(f.b+7,0x61E8FCB1UL);
 if(annPart==0){f.b[11]='I';f.b[12]='O';}
 else if(annPart==4){f.b[11]='R';f.b[12]='A';f.b[13]='W';}
 else if(annPart==5){f.b[11]=8;f.b[13]=INTEGER;f.b[14]=3;}
 seal(f);if(queueFrame(f)){if(++annPart==6){annPart=0;annIndex=1;}}
}
