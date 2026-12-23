/* Explicitly authorized generic relay. Stage is built per role/UID. In this
 * offline build headers use public synthetic fixture authentication only. */
#include "generic_relay_base.inc"
#include <avr/pgmspace.h>
#include "generic_stage.h"
#ifndef EXPECTED_FLOOR
#define EXPECTED_FLOOR (PRIMARY_COUNTER-1) /* legacy generated header only */
#endif
#if EXPECTED_FLOOR < 0 || EXPECTED_FLOOR >= PRIMARY_COUNTER
#error Invalid expected floor
#endif

typedef int (*record_reader)(uint16_t,uint8_t*,void*);
typedef int (*store_exchange)(const uint8_t*,uint8_t*,void*);
extern int relay_store_handle(void*,uint16_t,uint16_t,uint32_t,uint16_t,const uint8_t*,uint8_t*,record_reader,void*);
extern int relay_pull_record(uint16_t,uint16_t,uint32_t,uint8_t,uint32_t,uint8_t*,store_exchange,void*);
static uint8_t verified_role(void){uint8_t want[8];
#if ROLE==2
 memcpy_P(want,stage_storage_uid,8);return node==STORAGE_ID&&!memcmp(uid,want,8);
#else
 memcpy_P(want,stage_writer_uid,8);return node==WRITER_ID&&!memcmp(uid,want,8);
#endif
}
#if ROLE==2
static union{uint32_t a;uint8_t bytes[16];} ss;
static int remote_data(uint16_t i,uint8_t*out,void*ctx){(void)ctx;if(i>=REMOTE_PAGES)return 0;memcpy_P(out,stage_records+140U*i,140);return 1;}
static void resume_stage(void){}
static void handle_role(uint8_t kind,uint8_t*req){
 if(!verified_role())return;
 if(kind==72&&rd16(req)==TARGET_ID&&req[11]==0x55&&req[12]==0){reply_diag(req,0,(uint8_t)node,0x5912);return;}
 if(rd16(req)!=WRITER_ID||(kind!=80&&kind!=82))return;peer_last=elapsed;
 uint8_t replies[102];int n=relay_store_handle(ss.bytes,STORAGE_ID,WRITER_ID,PLAN_SHORT,REMOTE_PAGES,req,replies,remote_data,0);
 for(int i=0;i<n;i++)if(!send_retry(replies+17U*i))break;
}
#else
extern int relay_transfer(uint16_t,uint16_t,uint16_t,uint16_t,uint32_t,const uint8_t*,store_exchange,record_reader,void*);
extern int relay_preflight(uint16_t,uint32_t,record_reader,void*);
typedef uint8_t(*rd_cb)(uint16_t,void*);typedef int(*wr_cb)(uint16_t,uint8_t,void*);
extern int journal_load(rd_cb,void*,const uint8_t*,uint8_t*);
extern int journal_save(rd_cb,wr_cb,void*,uint8_t*);
#define JOURNAL_OFFSET 512
static uint8_t phase=0,seq=0,auth_half=0,preflight_ok=0,fallback=0,record[28],tag[8],plan[8];
static uint32_t ticket=0,nonce=0,started=0,pull_ticket=0;
static int16_t outcome=0;
static void erase_buf(uint8_t*p,uint8_t n){volatile uint8_t*q=p;while(n--)*q++=0;}
static uint8_t jread(uint16_t i,void*c){(void)c;return eeprom_read_byte((const uint8_t*)(JOURNAL_OFFSET+i));}
static int jwrite(uint16_t i,uint8_t v,void*c){(void)c;wdt_reset();eeprom_update_byte((uint8_t*)(JOURNAL_OFFSET+i),v);return jread(i,0)==v;}
static uint8_t durable(uint8_t p){record[3]=p;return journal_save(jread,jwrite,0,record)!=0;}
static void result(const uint8_t*q,uint32_t x){uint8_t r[17]={0};wr16(r,node);r[2]=2;r[3]=73;wr16(r+4,rd16(q));r[6]=q[6];memcpy(r+7,q+7,4);wr32(r+11,x);wr16(r+15,crc16(r,15));send_retry(r);}
static void arm_mac(uint32_t n,uint8_t*expected){uint8_t m[62],key[16];memcpy(m,"RLY2",4);memcpy_P(m+4,stage_target_uid,8);memcpy_P(m+12,stage_writer_uid,8);memcpy_P(m+20,stage_storage_uid,8);wr16(m+28,TARGET_ID);wr16(m+30,WRITER_ID);wr16(m+32,STORAGE_ID);wr16(m+34,PRIMARY_LENGTH);wr32(m+36,PRIMARY_CRC);wr16(m+40,PRIMARY_COUNTER);wr16(m+42,FALLBACK_LENGTH);wr32(m+44,FALLBACK_CRC);wr16(m+48,FALLBACK_COUNTER);memcpy(m+50,plan,8);wr32(m+58,n);eeprom_read_block(key,(const void*)KEY_ADDR,16);nlp_mac(key,m,62,expected);erase_buf(key,16);}
static uint8_t valid_arm(uint32_t n,const uint8_t*t){uint8_t ex[8],diff=0;arm_mac(n,ex);for(uint8_t i=0;i<8;i++)diff|=ex[i]^t[i];erase_buf(ex,8);return n&&!diff;}
static int peer_x(const uint8_t*q,uint8_t*replies,void*c){(void)c;uint8_t expected=1,got=0;if(q[3]==82){expected=0;uint8_t mask=q[11];while(mask){expected+=mask&1;mask>>=1;}}if(!expected||expected>6||!send_retry(q))return -1;for(uint8_t i=0;i<70&&got<expected;i++){wdt_reset();if(waitLevel(0,10000)&&readFrame()&&rd16(frame)==STORAGE_ID&&rd16(frame+4)==WRITER_ID&&(frame[3]==81||frame[3]==83)){memcpy(replies+17U*got,frame,17);got++;}updateTime();}peer_last=elapsed;return got;}
static int image_record(uint16_t i,uint8_t*out,void*c){(void)c;wdt_reset();if(fallback){if(i>=FALLBACK_PAGES)return 0;memcpy_P(out,stage_records+(PRIMARY_PAGES-REMOTE_PAGES+i)*140U,140);return 1;}if(i>=PRIMARY_PAGES)return 0;if(i>=REMOTE_PAGES){memcpy_P(out,stage_records+(i-REMOTE_PAGES)*140U,140);return 1;}for(uint8_t a=0;a<3;a++){pull_ticket++;if(!pull_ticket)pull_ticket=1;if(!relay_pull_record(WRITER_ID,STORAGE_ID,PLAN_SHORT,(uint8_t)i,pull_ticket,out,peer_x,0))return 1;}return 0;}
static int target_x(const uint8_t*q,uint8_t*r,void*c){(void)c;wdt_reset();if(!send_retry(q))return -1;if(q[3]==44)return 0;for(uint8_t i=0;i<100;i++){wdt_reset();if(waitLevel(0,10000)&&readFrame()&&rd16(frame)==TARGET_ID&&rd16(frame+4)==WRITER_ID&&frame[6]==q[6]&&frame[7]==q[3]&&(frame[3]==ACK||frame[3]==ERROR)){memcpy(r,frame,17);updateTime();peer_last=elapsed;return 1;}updateTime();}peer_last=elapsed;return 0;}
static int ctl(uint8_t k,uint16_t arg,const uint8_t*v,uint8_t*r){uint8_t q[17]={0};wr16(q,node);q[2]=2;q[3]=k;wr16(q+4,TARGET_ID);q[6]=++seq;wr16(q+7,arg);if(v)memcpy(q+11,v,4);wr16(q+15,crc16(q,15));for(uint8_t i=0;i<3;i++){int x=target_x(q,r,0);if(x<0)return -1;if(x==1)return r[3]==ACK?r[8]:-2;}return -1;}
static void pause_ms(uint16_t n){while(n--){wdt_reset();delayUs(1000);updateTime();}peer_last=elapsed;}
static uint8_t enter_target(void){uint8_t r[17],key[16],msg[18],ent[8];if(ctl(QUERY,0xffff,0,r)==0)return 1;if(ctl(ENTER,0,0,r)!=1)return 0;uint32_t n=rd32(r+11);if(!n)return 0;memcpy_P(msg,stage_target_uid,8);wr32(msg+8,n);wr16(msg+12,WRITER_ID);memcpy(msg+14,"ENTR",4);eeprom_read_block(key,(const void*)KEY_ADDR,16);nlp_mac(key,msg,18,ent);erase_buf(key,16);uint8_t ok=ctl(ENTER_LO,0,ent,r)==0&&ctl(ENTER_HI,0,ent+4,r)==0;erase_buf(ent,8);if(ok)pause_ms(650);return ok;}
static uint8_t done(uint16_t counter){uint8_t r[17];return ctl(FINISH,counter,0,r)==0;}
static int transfer_one(void){uint8_t man[8];uint16_t len=fallback?FALLBACK_LENGTH:PRIMARY_LENGTH,c=fallback?FALLBACK_COUNTER:PRIMARY_COUNTER;uint32_t crc=fallback?FALLBACK_CRC:PRIMARY_CRC;memcpy_P(man,fallback?stage_fallback_manifest:stage_primary_manifest,8);if(done(c))return 0;if(!enter_target())return -40;return relay_transfer(WRITER_ID,TARGET_ID,len,c,crc,man,target_x,image_record,0);}
static void run(void){
 if(!verified_role()||!valid_arm(rd32(record+12),record+16)){phase=6;return;}
 // Marker-last journal already committed; each retry is persisted before I/O.
 for(;;){
  fallback=record[3]==2;
  if(record[3]!=1&&record[3]!=2){phase=record[3];return;}
  if(record[24]>=3){if(done(fallback?FALLBACK_COUNTER:PRIMARY_COUNTER)){phase=fallback?4:3;durable(phase);outcome=0;return;}if(fallback){outcome=-60;durable(6);phase=6;return;}record[24]=0;if(!durable(2)){phase=6;return;}continue;}
  // Recheck local rescue bytes before any target transfer. Primary data were
  // fully checked before authorization; each individual record is checked again.
  uint8_t saved=fallback;fallback=1;if(relay_preflight(FALLBACK_LENGTH,FALLBACK_CRC,image_record,0)){outcome=-61;phase=6;return;}fallback=saved;
  record[24]++;if(!durable(record[3])){phase=6;return;}
  outcome=(int16_t)transfer_one();if(!outcome){phase=fallback?4:3;durable(phase);return;}
  // A lost FINISH response can coincide with automatic application rejoin.
  pause_ms(4500);if(done(fallback?FALLBACK_COUNTER:PRIMARY_COUNTER)){phase=fallback?4:3;durable(phase);outcome=0;return;}
 }
}
static void resume_stage(void){memcpy_P(plan,stage_plan,8);if(!verified_role())return;int n=journal_load(jread,0,plan,record);if(n>=0&&valid_arm(rd32(record+12),record+16)){phase=record[3];pull_ticket=rd32(record+12)^0x72a0f000UL;if(phase==1||phase==2)run();}}
static void handle_role(uint8_t k,uint8_t*q){if(!verified_role()||rd16(q)!=TARGET_ID)return;peer_last=elapsed;
 if(k==72&&q[11]==0x55&&q[12]==0){reply_diag(q,0,(uint8_t)node,0x5913);return;}
 if(k==72&&q[11]==0x55&&q[12]==3){reply_diag(q,0,phase,(uint16_t)outcome);return;}
 if(k==72&&q[11]==0x55&&q[12]==1&&phase==0){reply_diag(q,0,0,0);phase=7;pull_ticket=rd32(q+7);fallback=1;int rb=relay_preflight(FALLBACK_LENGTH,FALLBACK_CRC,image_record,0);fallback=0;int rp=relay_preflight(PRIMARY_LENGTH,PRIMARY_CRC,image_record,0);preflight_ok=!rb&&!rp&&done(EXPECTED_FLOOR);outcome=preflight_ok?0:-62;phase=preflight_ok?8:6;return;}
 if(k==72&&q[11]==0x55&&q[12]==2&&phase==8&&preflight_ok){ticket=rd32(q+7);if(!ticket){result(q,0);return;}nonce=eeprom_read_dword((const uint32_t*)CHALLENGE_ADDR);if(nonce==0xffffffffUL)nonce=0;if(nonce==0xfffffffeUL){result(q,0);return;}++nonce;eeprom_update_dword((uint32_t*)CHALLENGE_ADDR,nonce);started=elapsed;auth_half=0;phase=9;result(q,nonce);return;}
 if((k!=71&&k!=74)||rd32(q+7)!=ticket||elapsed-started>=40000000UL||phase!=9)return;
 if(k==71&&!auth_half){memcpy(tag,q+11,4);auth_half=1;reply_diag(q,0,9,0);return;}
 if(k==74&&auth_half==1){memcpy(tag+4,q+11,4);if(!valid_arm(nonce,tag)){phase=6;reply_diag(q,8,phase,0);return;}memset(record,0,28);memcpy(record+4,plan,8);wr32(record+12,nonce);memcpy(record+16,tag,8);if(!durable(1)){phase=6;reply_diag(q,8,phase,0);return;}phase=1;reply_diag(q,0,phase,0);erase_buf(tag,8);pause_ms(250);run();}
}
#endif
static void peer_dispatch(void){uint8_t k=frame[3],q[17];uint16_t dst=rd16(frame+4),src=rd16(frame);if((k==1||k==67)&&(dst==0||dst==node)){uint8_t s=frame[6];delayUs((uint16_t)(node*3500U));reply_identity(21,1,node);if(src&&src!=node)reply_identity(68,s,src);return;}if(dst!=node)return;memcpy(q,frame,17);handle_role(k,q);}
