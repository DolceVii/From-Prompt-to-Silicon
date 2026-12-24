static void testTinyVector(const uint8_t* v, bool local,uint8_t model=0){
 reset();unsigned periodicBefore=periodicStarts;
 int16_t score=-6;score+=int16_t(int8_t(v[0]))*32;score+=int16_t(int8_t(v[1]))*27;score+=int16_t(int8_t(v[2]))*22;score+=int16_t(int8_t(v[3]))*17;
 if(model)score=287+20*int16_t(int8_t(v[0]))+24*int16_t(int8_t(v[1]))+6*int16_t(int8_t(v[2]));
 uint8_t expected=score>=0;
 open(100,4,14,model);assert(status()==IB_OPENED);
 data(100,0,v,4);uint16_t crc=digest(4,14,model,0,v);
 commit(100,crc,1,local);assert(status()==IB_DONE&&replies[0].b[12]==1);
 assert(ioLen==1&&ioBuffer[0]==expected);
 assert(replies.size()==2&&replies[1].b[3]==IB_BYTES&&replies[1].b[11]==expected);
 commit(100,crc,1,local);assert(status()==IB_DONE&&ioBuffer[0]==expected);
 assert(!effects&&!delayCount&&!scanCount&&!xferCount&&!scalarReads&&periodicStarts==periodicBefore);canary();
}
static void tinymlTests(){
 uint8_t a[]={128,129,255,0,1,126,127};
 unsigned edge=0;
 for(uint8_t x:a)for(uint8_t y:a)for(uint8_t z:a)for(uint8_t w:a){uint8_t v[]={x,y,z,w};testTinyVector(v,(edge%2)==0,0);testTinyVector(v,(edge++%2)==0,1);}
 for(unsigned k=0;k<100000;k++){uint8_t v[]={uint8_t(rng()),uint8_t(rng()),uint8_t(rng()),uint8_t(rng())};testTinyVector(v,(k%2)==0,0);testTinyVector(v,(k%2)==0,1);}
 for(unsigned n=0;n<256;n++){reset();open(100,uint8_t(n),14);assert(status()==(n==4?IB_OPENED:IB_INVALID));}
 for(unsigned a=0;a<256;a++){reset();open(100,4,14,uint8_t(a),0);assert(status()==(a<=1?IB_OPENED:IB_INVALID));reset();open(100,4,14,0,uint8_t(a));assert(status()==(a==0?IB_OPENED:IB_INVALID));}
 uint8_t v[]={1,2,3,4};reset();open(100,4,14);assert(status()==IB_OPENED);
 commit(100,digest(4,14,0,0,v));assert(status()==IB_MISSING);
 data(100,0,v,4);commit(100,uint16_t(digest(4,14,0,0,v)^1));assert(status()==IB_INVALID&&ioLen==0);
 reset();Frame f=request(IB_SEMANTIC,100);f.b[12]=14;receive(f);assert(status()==IB_INVALID);
 reset();open(99,4,14);assert(status()==IB_STALE);
 reset();open(100,4,14);open(101,4,14,0,0,2);assert(status()==IB_BUSY);
 reset();open(100,4,14);data(100,0,v,4);v[0]^=1;data(100,0,v,4);commit(100,digest(4,14,0,0,v));assert(status()==IB_INVALID);
 reset();open(100,4,14);data(100,0,v,4);commit(100,digest(4,14,0,0,v),2);assert(status()==IB_UNKNOWN);
 assert(!effects&&!delayCount&&!scanCount&&!xferCount&&!scalarReads);canary();
 printf("TinyML exact batch state machine: %u edge + 100000 random vectors, local+remote routes and malformed/stale/duplicate/ticket checks passed\n",edge);
}

