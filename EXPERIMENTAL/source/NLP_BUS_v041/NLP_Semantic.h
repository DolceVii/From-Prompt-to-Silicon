#pragma once
// Ο πυρήνας δεν γνωρίζει τι είναι LED, αντλία ή θερμόμετρο.
// Οι δυνατότητες ταυτοποιούνται από κανονικοποιημένο όνομα και 32-bit semantic key.
static uint32_t nameKey(const char*s){uint32_t h=2166136261UL;while(*s){h^=(uint8_t)*s++;h*=16777619UL;}return h;}
static bool validName(const char*s){uint8_t n=0;while(n<17&&s[n]){char c=s[n++];if(!(c>='A'&&c<='Z')&&!(c>='0'&&c<='9')&&c!='_'&&c!='-')return false;}return n&&n<=16;}
static bool validUnit(const char*s){uint8_t i=0;while(i<5&&s[i]){if(s[i]<33||s[i]>126)return false;i++;}return i<=4;}
static bool validCap(const Capability&c){return validName(c.name)&&validUnit(c.unit)&&validDriver(c.driver,c.pin);}
static Frame semanticFrame(uint8_t kind,uint16_t target,uint8_t seq,uint32_t key,uint32_t value){
  Frame f=frameHeader(kind,target,seq);write32(f.b+7,key);write32(f.b+11,value);write16(f.b+15,crc16(f.b,15));return f;
}
static void seal(Frame&f){write16(f.b+15,crc16(f.b,15));}
 #if !NLP_SIZE_OPT
static int8_t findKey(uint32_t key){for(uint8_t i=0;i<config.count;i++)if(nameKey(config.cap[i].name)==key)return i;return -1;}
#endif
static void saveConfig(){
  EEPROM.put(0,config.magic);EEPROM.put(2,config.id);
#if NLP_AGENT
  return; // Do not write old capability storage in the generic-only profile.
#else
  // Ανεξάρτητη περιοχή EEPROM από τα UID και bootloader metadata.
  uint16_t old;EEPROM.get(CAP_ADDR,old);
  bool changed=old!=CAP_MAGIC||EEPROM.read(CAP_ADDR+2)!=config.count;
  for(uint8_t i=0;i<config.count;i++){Capability c;EEPROM.get(CAP_ADDR+3+i*sizeof c,c);if(memcmp(&c,&config.cap[i],sizeof c))changed=true;}
  if(!changed)return;
  EEPROM.put(CAP_ADDR,(uint16_t)0);
  EEPROM.update(CAP_ADDR+2,config.count);
  for(uint8_t i=0;i<config.count;i++)EEPROM.put(CAP_ADDR+3+i*sizeof(Capability),config.cap[i]);
  EEPROM.put(CAP_ADDR,CAP_MAGIC);
#endif
}
static void loadConfig(){
  EEPROM.get(0,config.magic);EEPROM.get(2,config.id);
  if(config.magic!=CONFIG_MAGIC||!permanentId(config.id)){config={};return;}
  #if NLP_AGENT
   #if !NLP_SIZE_OPT
  config.count=0;
  #endif
  return; // Old named outputs remain disabled and saved metadata untouched.
  #else
  uint16_t m;EEPROM.get(CAP_ADDR,m);if(m!=CAP_MAGIC)return;
  config.count=EEPROM.read(CAP_ADDR+2);if(config.count>MAX_CAP){config.count=0;return;}
  for(uint8_t i=0;i<config.count;i++){
    EEPROM.get(CAP_ADDR+3+i*sizeof(Capability),config.cap[i]);
    if(!validCap(config.cap[i])||!localResourceAllowed(config.cap[i])){config.count=0;return;}
    for(uint8_t j=0;j<i;j++)if(resourceConflict(config.cap[i],config.cap[j])||nameKey(config.cap[i].name)==nameKey(config.cap[j].name)){config.count=0;return;}
  }

#endif
}
#if !NLP_SIZE_OPT
static void activatePins(){for(uint8_t i=0;i<config.count;i++)startDriver(config.cap[i],runtime[i]);}
static void releasePins(){for(uint8_t i=0;i<config.count;i++)stopDriver(config.cap[i]);}
static bool addCapability(const Capability&c){
  if(!validCap(c)||!localResourceAllowed(c))return false;
#if NLP_RAW
  if(!strcmp(c.name,"IO")||(ioMask()&(c.driver==TMP102?I2C_PINS:(1UL<<c.pin))))return false;
#endif
  int8_t i=findKey(nameKey(c.name));
  if(i>=0&&strcmp(c.name,config.cap[i].name))return false;
  for(uint8_t j=0;j<config.count;j++)if(j!=i&&resourceConflict(config.cap[j],c))return false;
  if(i<0){if(config.count>=MAX_CAP)return false;i=config.count++;}
  else {if(!memcmp(&c,&config.cap[i],sizeof c))return true;stopDriver(config.cap[i]);}
  config.cap[i]=c;startDriver(c,runtime[i]);saveConfig();return true;
}
static bool deleteCapability(uint32_t key){
  int8_t i=findKey(key);if(i<0)return true;
  stopDriver(config.cap[i]);--config.count;
  for(uint8_t j=i;j<config.count;j++){config.cap[j]=config.cap[j+1];runtime[j]=runtime[j+1];}
  saveConfig();return true;
}
#endif
static void printCapability(uint16_t node,const Capability&c,uint8_t type,uint8_t access){
  Serial.print(F("CAPABILITY NODE "));Serial.print(node);Serial.print(' ');Serial.print(c.name);
  Serial.print(F(" DRIVER "));Serial.print(driverName(c.driver));Serial.print(F(" PIN "));Serial.print(c.pin);
  Serial.print(F(" TYPE "));Serial.print(type==BOOLEAN?F("BOOL"):type==INTEGER?F("INT32"):type==FIXED_MILLI?F("MILLI32"):F("UNKNOWN"));
  Serial.print(F(" ACCESS "));Serial.print(access&2?F("GET SET"):F("GET"));Serial.print(F(" UNIT "));Serial.println(c.unit[0]?c.unit:"-");
}
static uint8_t annIndex=0,annPart=6,annSeq=0;
static uint16_t annTarget=0;
static void announce(uint16_t target,uint8_t seq){annIndex=0;annPart=0;annTarget=target;annSeq=seq;}
#if NLP_AGENT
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
#else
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

#endif
struct DescCache { uint16_t node;uint32_t hash;uint8_t flags;Capability c; };
static DescCache desc[4]={};
static uint8_t descNext=0;
static void receiveDescription(const Frame&f){
  uint16_t target=read16(f.b+4);if(target&&target!=config.id)return;
  uint16_t node=read16(f.b);uint32_t h=read32(f.b+7);uint8_t part=f.b[3]-DESC0;
  DescCache*d=nullptr;for(uint8_t i=0;i<4;i++)if(desc[i].node==node&&desc[i].hash==h){d=&desc[i];break;}
  if(!d){d=&desc[descNext++%4];*d={};d->node=node;d->hash=h;}
  if(part<4){memcpy(d->c.name+part*4,f.b+11,4);d->flags|=1<<part;}
  else if(part==4){memcpy(d->c.unit,f.b+11,4);d->flags|=16;}
  else {
    d->c.driver=f.b[11];d->c.pin=f.b[12];
    if(d->flags==31&&validName(d->c.name)&&validUnit(d->c.unit)&&nameKey(d->c.name)==h)
      printCapability(node,d->c,f.b[13],f.b[14]);
    else{Serial.print(F("INCOMPLETE DESCRIPTOR NODE "));Serial.println(node);}
    d->flags=0;
  }
}
static char requestName[17]={};
static void printValue(uint8_t kind,int32_t v){
  if(kind==S_BOOL)Serial.print(v?F("ON"):F("OFF"));
  else if(kind==S_MILLI){if(v<0)Serial.print('-');uint32_t x=v<0?0UL-(uint32_t)v:(uint32_t)v;Serial.print(x/1000);Serial.print('.');if(x%1000<100)Serial.print('0');if(x%1000<10)Serial.print('0');Serial.print(x%1000);}
  else Serial.print(v);
}
static void response(const Frame&f){
  uint32_t h=read32(f.b+7);
  #if NLP_COMPACT_USB
    usbWrite(f);
#else
    Serial.print(f.b[3]==S_ERROR?F("ERROR NODE "):F("ANSWER NODE "));Serial.print(read16(f.b));Serial.print(' ');
  if(requestName[0]&&h==nameKey(requestName))Serial.print(requestName);else Serial.print(h);
  Serial.print(' ');if(f.b[3]==S_ERROR)Serial.print(F("UNAVAILABLE/INVALID"));else printValue(f.b[3],(int32_t)read32(f.b+11));Serial.println();
#endif
  if(pending&&f.b[6]==pendingFrame.b[6]&&read32(pendingFrame.b+7)==h&&pendingFrame.b[3]>=S_GET&&pendingFrame.b[3]<=S_SET&&
     (!read16(pendingFrame.b+4)||read16(pendingFrame.b+4)==read16(f.b))){ownMatched=true;pending=false;}
}
static bool executeLocal(const Frame&f,bool local){
  uint32_t h=read32(f.b+7);
#if NLP_RAW
  if(h==0x61E8FCB1UL){int32_t v=0;bool ok=ioDispatch(f,v);Frame reply=semanticFrame(ok?S_INT:S_ERROR,read16(f.b),f.b[6],h,v);if(local)response(reply);else queueFrame(reply);return true;}
#endif
  #if NLP_AGENT
  return false;
  #else
  int8_t i=findKey(h);if(i<0)return false;
  const Capability&c=config.cap[i];Runtime&r=runtime[i];int32_t v=0;
  bool ok=(f.b[3]==S_GET||writeDriver(c,r,(int32_t)read32(f.b+11)))&&readDriver(c,r,v);
  uint8_t t=typeOf(c.driver);Frame reply=semanticFrame(ok?(t==BOOLEAN?S_BOOL:t==INTEGER?S_INT:S_MILLI):S_ERROR,read16(f.b),f.b[6],h,v);
  if(local)response(reply);else queueFrame(reply);return true;
  #endif
}
static void startRequest(uint8_t kind,uint16_t target,const char*name,int32_t v){
  if(pending){Serial.println(F("REQUEST BUSY"));return;}
  if(!validName(name)){Serial.println(F("INVALID NAME"));return;}
  strcpy(requestName,name);pendingFrame=semanticFrame(kind,target,++nextSeq,nameKey(name),v);
  ownMatched=false;
  if(!target||target==config.id)ownMatched=executeLocal(pendingFrame,true);
  if(target==config.id){if(!ownMatched)Serial.println(F("NOT FOUND"));return;}
  pending=true;attempts=0;dueAt=millis()+8+(config.id%17)*3;
}
// CONFIG: 2 τμήματα ονόματος + commit. Κάθε frame επιβεβαιώνεται χωριστά.
#if !NLP_SIZE_OPT
static Capability txConfig={},rxConfig={};
static uint16_t rxOwner=0;
static uint8_t rxSeq=0,rxFlags=0;
static uint32_t rxDeadline=0;
static uint16_t lastCommitOwner=0;static uint8_t lastCommitSeq=0;static bool lastCommitOK=false;static uint32_t lastCommitUntil=0;
static void printConfigResult(uint16_t node,bool ok){
  Serial.print(ok?F("CONFIG OK NODE "):F("CONFIG FAILED NODE "));Serial.println(node);
}
static void applyConfig(const Frame&f,bool local){
  uint8_t k=f.b[3];uint16_t from=read16(f.b);bool ok=false;
  if(k==CFG_DEL)ok=deleteCapability(read32(f.b+7));
  else if(k==CFG0||k==CFG1){
    if(k==CFG0&&(!rxOwner||due(millis(),rxDeadline)||rxOwner==from)){
      if(rxOwner!=from||rxSeq!=f.b[6]||due(millis(),rxDeadline)){rxConfig={};rxFlags=0;if(lastCommitOwner==from&&lastCommitSeq==f.b[6])lastCommitOwner=0;}
      rxOwner=from;rxSeq=f.b[6];rxDeadline=millis()+15000;
    }
    if(rxOwner==from&&rxSeq==f.b[6]&&!due(millis(),rxDeadline)){
      memcpy(rxConfig.name+(k-CFG0)*8,f.b+7,8);rxFlags|=1<<(k-CFG0);ok=true;
    }
  }else if(k==CFG_COMMIT&&lastCommitOwner==from&&lastCommitSeq==f.b[6]&&!due(millis(),lastCommitUntil)){ok=lastCommitOK;}
  else if(k==CFG_COMMIT&&rxOwner==from&&rxSeq==f.b[6]&&rxFlags==3&&!due(millis(),rxDeadline)){
    rxConfig.driver=f.b[7];rxConfig.pin=f.b[8];memcpy(rxConfig.unit,f.b+9,4);
    ok=addCapability(rxConfig);lastCommitOwner=from;lastCommitSeq=f.b[6];lastCommitOK=ok;lastCommitUntil=millis()+10000;rxOwner=0;rxFlags=0;
  }
  if(local)printConfigResult(config.id,ok);
  else{Frame a=frameHeader(CFG_ACK,from,f.b[6]);a.b[7]=k;a.b[8]=ok;seal(a);queueFrame(a);}
  if(ok&&(k==CFG_COMMIT||k==CFG_DEL))announce(0,0);
}
static void nextConfigFrame(uint8_t kind,uint16_t target,uint8_t seq){
  pendingFrame=semanticFrame(kind,target,seq,0,0);
  if(kind==CFG0||kind==CFG1)memcpy(pendingFrame.b+7,txConfig.name+(kind-CFG0)*8,8);
  else if(kind==CFG_COMMIT){pendingFrame.b[7]=txConfig.driver;pendingFrame.b[8]=txConfig.pin;memcpy(pendingFrame.b+9,txConfig.unit,4);}
  else write32(pendingFrame.b+7,nameKey(txConfig.name));
  seal(pendingFrame);pending=true;ownMatched=false;attempts=0;dueAt=millis()+20;
}
static void configAck(const Frame&f){
  if(!pending||read16(f.b+4)!=config.id||read16(f.b)!=read16(pendingFrame.b+4)||f.b[6]!=pendingFrame.b[6]||f.b[7]!=pendingFrame.b[3])return;
  uint8_t k=f.b[7];if(k<CFG0||k>CFG_DEL)return;
  if(!f.b[8]||k==CFG_COMMIT||k==CFG_DEL){pending=false;printConfigResult(read16(f.b),f.b[8]);return;}
  nextConfigFrame(k+1,read16(f.b),f.b[6]);
}
static void parseConfig(char**t,uint8_t n){
  uint16_t id,p=4;bool del=false;Capability c={};const char*name=nullptr;
  if(pending){Serial.println(F("REQUEST BUSY"));return;}
  if(n<3||!number(t[1],id)||!permanentId(id))goto invalid;
  if(n==3){name=t[2];c.driver=GPIO_OUT;c.pin=4;}
  else if(n==4&&NLP_STREQ(t[2],"DEL")){name=t[3];del=true;}
  else if((n==6||n==7)&&NLP_STREQ(t[2],"ADD")){
    name=t[3];c.driver=driverCode(t[4]);const char*pin=t[5];
    if(c.driver==TMP102){
      // I2C διεύθυνση ως δεκαδικό resource ID 200..203 για συμβατό 17-byte frame.
      if(!number(pin,p)||p<200||p>203)goto invalid;
    }else if(pin[0]=='A'){if(!number(pin+1,p)||p>5)goto invalid;p+=14;}
    else if(!number(pin[0]=='D'?pin+1:pin,p)||p>19)goto invalid;
    c.pin=p;const char*u=n==7?t[6]:((c.driver==DS18B20||c.driver==TMP102)?"C":c.driver==ADC_IN?"RAW":"");
    if(strlen(u)>4||!validUnit(u))goto invalid;strcpy(c.unit,u);
  }else goto invalid;
  if(!validName(name))goto invalid;strcpy(c.name,name);
  if(!del&&!validCap(c))goto invalid;
  if(id==config.id){bool ok=del?deleteCapability(nameKey(c.name)):addCapability(c);printConfigResult(id,ok);if(ok)announce(0,0);return;}
  txConfig=c;nextConfigFrame(del?CFG_DEL:CFG0,id,++nextSeq);return;
invalid:Serial.println(F("INVALID CONFIG"));
}

#endif
