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
