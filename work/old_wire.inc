static Frame makeFrame(uint8_t kind,uint16_t origin,uint8_t seq,
                       uint8_t sub,uint8_t sel,uint8_t type,uint8_t unit,uint32_t val) {
  Frame f={};
  write16(f.b,wireId());
  f.b[2]=VERSION; f.b[3]=kind; write16(f.b+4,origin); f.b[6]=seq;
  f.b[7]=sub; f.b[8]=sel; f.b[9]=type; f.b[10]=unit;
  write32(f.b+11,val);
  write16(f.b+15,crc16(f.b,15));
  return f;
}
static Frame identityFrame(uint8_t kind,uint8_t report=0) {
  Frame f=makeFrame(kind,wireId(),report,ANY,0,NONE,NO_UNIT,0);
  write64(f.b+7,nodeUid); write16(f.b+15,crc16(f.b,15)); return f;
}
static Frame semanticFrame(uint8_t kind,uint16_t target,uint8_t seq,uint32_t key,uint32_t value){
  Frame f=makeFrame(kind,target,seq,0,0,0,0,0);write32(f.b+7,key);write32(f.b+11,value);write16(f.b+15,crc16(f.b,15));return f;
}
static void seal(Frame&f){write16(f.b+15,crc16(f.b,15));}
static void serviceAnnouncement(){
  if(queueCount>=2||pending)return;
  if(annIndex>=config.count+NLP_RAW){
    // End marker for directed descriptors; v0.3 nodes safely ignore kind 68.
    if(annTarget&&annPart!=7){
      Frame f=semanticFrame(DESC_END,annTarget,annSeq,0,0);
      f.b[11]=config.count+NLP_RAW;f.b[12]=NLP_ENABLE_DS18B20|(NLP_ENABLE_TMP102<<1);
      f.b[13]=NLP_MCU;f.b[14]=NLP_PHY_DIV;seal(f);if(queueFrame(f))annPart=7;
    }
    return;
  }
  #if NLP_RAW
  #if NLP_AGENT
  const Capability&c=ioCapability;
  #else
  const Capability&c=annIndex==config.count?ioCapability:config.cap[annIndex];
  #endif
  #else
  const Capability&c=config.cap[annIndex];
  #endif
  uint32_t h=
#if NLP_AGENT
 0x61E8FCB1UL;
#else
 nameKey(c.name);
#endif
  Frame f=semanticFrame(DESC0+annPart,annTarget,annSeq,h,0);
  if(annPart<4)memcpy(f.b+11,c.name+annPart*4,4);
  else if(annPart==4)memcpy(f.b+11,c.unit,4);
  else{f.b[11]=c.driver;f.b[12]=c.pin;f.b[13]=c.driver==8?INTEGER:typeOf(c.driver);f.b[14]=c.driver==8?3:accessOf(c.driver);}
  seal(f);if(queueFrame(f)){if(++annPart==6){annPart=0;annIndex++;}}
}
