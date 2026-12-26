#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../src/app/packet_trace.h"
int main(void){
 nlp_packet_trace t={0};uint8_t store[PKT_TRACE_CAPACITY+2],buf[PKT_TRACE_CAPACITY];
 memset(store,0xa5,sizeof store);for(unsigned i=0;i<sizeof buf;i++)buf[i]=(uint8_t)i;
 buf[0]=0xd5;buf[1]=158;buf[2]=0x20;
 pkt_arm(&t,0x20,100);t.start=125;
 assert(pkt_finish(&t,store+1,buf,162,1,PKT_END_FRAME,159));
 assert(t.state==PKT_FULL&&t.count==162&&t.crc_ok==1&&t.start==125&&t.end==159);
 assert(!memcmp(store+1,buf,162)&&store[0]==0xa5&&store[163]==0xa5);
 assert(!pkt_finish(&t,store+1,buf,20,0,PKT_BYTE_GAP,170));
 pkt_arm(&t,0x62,200);
 assert(!pkt_finish(&t,store+1,buf,162,1,PKT_END_FRAME,205)&&t.state==PKT_ARMED);
 buf[2]=0x62;
 assert(pkt_finish(&t,store+1,buf,162,0,PKT_END_FRAME,210)&&t.state==PKT_FULL&&!t.crc_ok);
 pkt_arm(&t,PKT_ANY_OP,300);
 assert(pkt_finish(&t,store+1,buf,2,1,PKT_BAD_LENGTH,301)&&t.state==PKT_PARTIAL&&!t.crc_ok&&t.count==2);
 pkt_arm(&t,0x62,350);
 assert(!pkt_finish(&t,store+1,buf,2,0,PKT_BYTE_GAP,360));
 assert(pkt_finish(&t,store+1,buf,63,0,PKT_BYTE_GAP,370)&&t.state==PKT_PARTIAL&&t.count==63);
 pkt_arm(&t,PKT_ANY_OP,65500);
 pkt_expire(&t,1000);assert(t.state==PKT_ARMED);
 pkt_expire(&t,1464);assert(t.state==PKT_TIMEOUT&&t.count==0);
 pkt_arm(&t,PKT_ANY_OP,1);
 assert(!pkt_finish(&t,store+1,buf,0,1,PKT_END_FRAME,2));
 assert(!pkt_finish(&t,store+1,buf,163,1,PKT_END_FRAME,2));
 assert(store[0]==0xa5&&store[163]==0xa5);
 puts("packet trace: full-size, CRC failure, filter, partial, gap, wrap, bounds PASS");return 0;
}
