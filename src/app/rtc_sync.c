/* Experimental RTC synchronization. Local monotonic milliseconds never adjusted.
 * TWI clock/calendar 0x68, 50k; cooperative bounded transactions; 1ms resolution.
 * SYNC/FOLLOW-UP timestamps are main-loop frame processing/completion, NOT edge capture.
 */
#include <avr/io.h>
#include <util/delay.h>
#include <string.h>
#include "rtc_sync.h"
#ifdef __AVR_ATmega328PB__
#define RBR TWBR0
#define RSR TWSR0
#define RDR TWDR0
#define RCR TWCR0
#else
#define RBR TWBR
#define RSR TWSR
#define RDR TWDR
#define RCR TWCR
#endif
#define INT 0x80
#define ACK 0x40
#define START 0x20
#define STOP 0x10
#define EN 0x04
#define N 19
#define SYNC_OP 0x62
#define FOLLOW_OP 0x63
#define EVENT_OP 0x67
#define UID 11
#define WAIT_START 1
#define WAIT_SLAW 2
#define WAIT_PTR 3
#define WAIT_RESTART 4
#define WAIT_SLAR 5
#define WAIT_DATA 6
#define WAIT_WRITE 7
#define WAIT_STOP 8
#define READ 0
#define CAL_WRITE 1
#define OSF_WRITE 2
#define ST_NORMAL 0
#define ST_SET_CAL 1
#define ST_SET_VERIFY 2
#define ST_SET_OSF 3
#define ST_SET_FINAL 4
#define TWI_GPIO_MASK (_BV(PC4)|_BV(PC5))
#define TWI_CLEAR_LINES() ((PINC>>PC4)&3)
#define TWI_CLEAR_LOW(m) (DDRC|=(uint8_t)((m)<<PC4))
#define TWI_CLEAR_RELEASE(m) (DDRC&=(uint8_t)~((m)<<PC4))
#define TWI_CLEAR_WAIT() _delay_us(5)
#include "twi_bus_clear.h"
static uint16_t rtc_recover_attempts,rtc_recover_idle,rtc_recover_failed;
static uint8_t rtc_recover_result,rtc_recover_before,rtc_recover_after,rtc_recover_pulses;
static uint8_t phase,result,reason,count,final_result,data[N],writecal[7],op,stage,status_write;
static uint8_t source_on,bcast_on,source_valid,received_valid,sync_pending,follow_pending,event_pending,event_valid,event_kind,event_q;
static uint16_t token,started,finished,deadline,last16,seq,rxseq,accepted_seq,event_token,event_pending_token,rtc_ok_reads,rtc_fail_reads;
static uint8_t pending_source[UID],accepted_source[UID];
static uint32_t local,anchor_local,last_sample_local,last_sample_sec,anchor_sec,source_last_valid,accepted_local,rx_local,event_local,event_sec,follow_sec,rtc_read_local;
static uint16_t anchor_ms,event_ms,follow_ms;
static uint8_t have_sample,probe_done,rtc_present,probe_in_progress,consecutive_read_fail,confidence,probe_attempts;
#define RTC_PROBE_MAX 4
static int16_t source_phase_error,receiver_residual,temperature_q;
static uint8_t temperature_valid;
static uint32_t temperature_local;
static uint32_t requested_sec;
static uint32_t next_read,next_sync;
static uint16_t get16(const uint8_t*p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
static void put16(uint8_t*p,uint16_t v){p[0]=v;p[1]=v>>8;}
static uint32_t get32(const uint8_t*p){return (uint32_t)get16(p)|((uint32_t)get16(p+2)<<16);}
static void put32(uint8_t*p,uint32_t v){put16(p,(uint16_t)v);put16(p+2,v>>16);}
static void update(uint16_t now){local+=(uint16_t)(now-last16);last16=now;}
static uint8_t due16(uint16_t now,uint16_t at){return (int16_t)(now-at)>=0;}
static uint8_t due32(uint32_t now,uint32_t at){return (int32_t)(now-at)>=0;}
static uint8_t bcd(uint8_t v,uint8_t max){uint8_t x=(v>>4)*10+(v&15);return ((v&15)>9||(v>>4)>9||x>max)?255:x;}
static uint8_t mdays(uint8_t y,uint8_t m){return m==2?(y%4==0?29:28):(m==4||m==6||m==9||m==11?30:31);}
/* Seconds from 2000-01-01 UTC, range 2000..2099 only. */
static uint8_t decode(const uint8_t*r,uint32_t*out){
 uint8_t s=bcd(r[0]&0x7f,59),m=bcd(r[1]&0x7f,59),h=bcd(r[2]&0x3f,23),y=bcd(r[6],99),mon=bcd(r[5]&0x1f,12),d=bcd(r[4]&0x3f,31),w=r[3]&7;
 if((r[2]&0x40)||(r[5]&0x80)||s==255||m==255||h==255||y==255||mon==255||!mon||d==255||!d||d>mdays(y,mon)||w<1||w>7)return 0;
 uint32_t days=365UL*y+(y+3)/4;for(uint8_t i=1;i<mon;i++)days+=mdays(y,i);days+=d-1;*out=days*86400UL+(uint32_t)h*3600UL+(uint16_t)m*60+s;return 1;
}
static void clock_at(uint32_t at,uint32_t *s,uint16_t *ms){
 /* at normally >= anchor; allow prior shared frame timestamp within 2s. */
 int32_t delta=(int32_t)(at-anchor_local);int32_t v=delta+(int32_t)anchor_ms;int32_t q=v/1000;int16_t r=v%1000;if(r<0){q--;r+=1000;}*s=anchor_sec+q;*ms=(uint16_t)r;
}
static uint8_t quality_at(uint32_t at){
 if(source_on)return source_valid&&at-source_last_valid<3000?1:0;
 if(!received_valid){return 0;}uint32_t age=at-accepted_local;if(age<3500)return confidence>=2?2:4;if(age<15000&&confidence>=2)return 3;return 0;
}
static void advance(uint8_t p,uint8_t v){phase=p;deadline=last16+5;RCR=v;}
uint8_t rtc_busy(void){return phase!=0;}
static void stop(uint8_t r){final_result=r;advance(WAIT_STOP,INT|STOP|EN);}
/* Only the TWI peripheral and PC4/PC5 are touched. No calendar write,
 * no node restart; never force SCL/SDA high. A failed transfer remains failed.
 * In the normal source loop the next fresh read follows the existing backoff. */
static uint8_t rtc_recover_bus(void){
 rtc_recover_attempts++;rtc_recover_before=TWI_CLEAR_LINES()|((RCR&STOP)?4:0);
 RCR=0;PORTC&=(uint8_t)~TWI_GPIO_MASK;
 rtc_recover_result=twi_bus_clear(&rtc_recover_pulses);
 rtc_recover_after=TWI_CLEAR_LINES();
 RSR=0;RBR=152;RCR=EN;
 if(rtc_recover_result==TWI_CLEAR_OK){rtc_recover_idle++;return 1;}
 rtc_recover_failed++;return 0;
}
void rtc_recovery_diag(uint8_t*p){
 put16(p,rtc_recover_attempts);put16(p+2,rtc_recover_idle);put16(p+4,rtc_recover_failed);
 p[6]=rtc_recover_result;p[7]=rtc_recover_before;p[8]=rtc_recover_after;p[9]=rtc_recover_pulses;
}
static void begin(uint8_t o){
 op=o;count=reason=0;started=last16;result=1;
 if(((RCR&STOP)||TWI_CLEAR_LINES()!=3)&&!rtc_recover_bus()){result=5;phase=0;finished=last16;stage=ST_NORMAL;if(op==READ&&(source_on||probe_in_progress)){rtc_fail_reads++;if(source_on&&consecutive_read_fail<255)consecutive_read_fail++;}probe_in_progress=0;return;}
 RSR=0;RBR=152;advance(WAIT_START,INT|START|EN);
}
static void auto_enable(void){source_on=bcast_on=1;source_valid=have_sample=0;received_valid=confidence=0;next_read=local;next_sync=local;consecutive_read_fail=0;}
static void observe(void){
 uint32_t sec;if((data[15]&0x80)||!decode(data,&sec)){source_valid=0;have_sample=0;temperature_valid=0;return;}
 int16_t t=(int16_t)(int8_t)data[17]*4+(data[18]>>6);temperature_valid=!(data[18]&0x3f)&&t>=-160&&t<=340;
 if(temperature_valid){temperature_q=t;temperature_local=local;}
 uint32_t now=rtc_read_local;
 if(have_sample&&sec==last_sample_sec+1&&now-last_sample_local<=400){
  uint32_t midpoint=last_sample_local+(now-last_sample_local)/2;
  if(source_valid&&local-source_last_valid<3000){
   uint32_t old_s;uint16_t old_ms;clock_at(midpoint,&old_s,&old_ms);
   int32_t err=(int32_t)(sec-old_s)*1000-(int32_t)old_ms;
   source_phase_error=err>32767?32767:err<-32768?-32768:(int16_t)err;
   int16_t correction=err>10?10:err<-10?-10:(int16_t)err;
   int16_t adjusted=(int16_t)old_ms+correction;if(adjusted<0){old_s--;adjusted+=1000;}else if(adjusted>=1000){old_s++;adjusted-=1000;}
   anchor_sec=old_s;anchor_ms=(uint16_t)adjusted;
  }else{anchor_sec=sec;anchor_ms=0;source_phase_error=0;}
  anchor_local=midpoint;source_valid=1;source_last_valid=local;
 }
 else if(have_sample&&(sec<last_sample_sec||sec>last_sample_sec+1)){source_valid=0;}
 last_sample_sec=sec;last_sample_local=now;have_sample=1;
}
static void finish(uint8_t r){
 phase=0;result=r;finished=last16;
 if(r!=2){if(op==READ&&(source_on||probe_in_progress)){rtc_fail_reads++;if(source_on&&consecutive_read_fail<255)consecutive_read_fail++;}probe_in_progress=0;stage=ST_NORMAL;return;}
 if(stage==ST_SET_CAL){stage=ST_SET_VERIFY;begin(READ);return;}
 if(stage==ST_SET_VERIFY){uint32_t sec;if(!decode(data,&sec)||(sec!=requested_sec&&sec!=requested_sec+1)){result=7;stage=ST_NORMAL;return;}
  /* Preserve EN32kHz. Writing 1 to alarm flags leaves them unchanged; clear OSF only. */
  status_write=(data[15]&0x08)|0x03;stage=ST_SET_OSF;begin(OSF_WRITE);return;}
 if(stage==ST_SET_OSF){stage=ST_SET_FINAL;begin(READ);return;}
 if(stage==ST_SET_FINAL){uint32_t sec;if((data[15]&0x80)||!decode(data,&sec)||(sec!=requested_sec&&sec!=requested_sec+1)){result=8;stage=ST_NORMAL;return;}stage=ST_NORMAL;rtc_present=probe_done=1;auto_enable();}
 if(op==READ&&probe_in_progress){uint32_t sec;probe_in_progress=0;
  /* DS3231 has no device ID register. Check calendar, reserved status/temperature bits,
     and require observed second rollover before claiming a valid source. */
  if(decode(data,&sec)&&!(data[15]&0x70)&&!(data[18]&0x3f)){probe_done=1;rtc_present=1;rtc_ok_reads++;if(!(data[15]&0x80)){auto_enable();observe();}}
  return;
 }
 if(op==READ&&source_on){rtc_ok_reads++;consecutive_read_fail=0;observe();}
}
void rtc_read(uint16_t t){if(phase)return;token=t;stage=ST_NORMAL;begin(READ);}
uint8_t rtc_set(uint16_t t,const uint8_t*b){uint32_t sec;if(phase)return 1;if(!decode(b,&sec))return 2;token=t;requested_sec=sec;memcpy(writecal,b,7);source_valid=0;have_sample=0;stage=ST_SET_CAL;begin(CAL_WRITE);return 0;}
uint8_t rtc_bcast_enabled(void){return bcast_on;}
void rtc_source(uint8_t mode){
 if(mode==0){source_on=bcast_on=source_valid=have_sample=0;sync_pending=follow_pending=0;}
 else if(mode==1){auto_enable();}
 else if(mode==2){bcast_on=0;sync_pending=follow_pending=0;}
 else if(mode==3&&source_on){bcast_on=1;next_sync=local;}
}
void rtc_tick(uint16_t now){
 update(now);
 if(!phase){
  /* An initial fault is not proof of absent hardware. Retry at bounded
      intervals (1, 5, 20 s), then leave absent nodes alone. No calendar write. */
   if(!source_on&&!probe_done&&due32(local,200)&&due32(local,next_read)){
    ++probe_attempts;probe_in_progress=1;
    if(probe_attempts>=RTC_PROBE_MAX)probe_done=1;
    next_read=local+(probe_attempts==1?1000UL:probe_attempts==2?5000UL:20000UL);
    stage=ST_NORMAL;begin(READ);return;
   }
  if(source_on&&due32(local,next_read)){next_read=local+(consecutive_read_fail>=3?5000:100);stage=ST_NORMAL;begin(READ);}return;}

 if(phase==WAIT_STOP){if(!(RCR&STOP)){finish(final_result);return;}if(due16(now,deadline)){(void)rtc_recover_bus();finish(6);}return;}
 if(due16(now,deadline)||due16(now,started+50)){reason=RSR&0xf8;stop(4);return;}
 if(!(RCR&INT))return;
 uint8_t st=RSR&0xf8;
 switch(phase){
 case WAIT_START:if(st!=0x08&&st!=0x10)break;RDR=0xd0;advance(WAIT_SLAW,INT|EN);return;
 case WAIT_SLAW:if(st!=0x18)break;RDR=op==OSF_WRITE?0x0f:0;advance(WAIT_PTR,INT|EN);return;
 case WAIT_PTR:if(st!=0x28)break;
  if(op==READ){rtc_read_local=local;advance(WAIT_RESTART,INT|START|EN);return;}
  RDR=op==CAL_WRITE?writecal[0]:status_write;count=1;advance(WAIT_WRITE,INT|EN);return;
 case WAIT_WRITE:if(st!=0x28)break;if(op==CAL_WRITE&&count<7){RDR=writecal[count++];advance(WAIT_WRITE,INT|EN);return;}stop(2);return;
 case WAIT_RESTART:if(st!=0x10)break;RDR=0xd1;advance(WAIT_SLAR,INT|EN);return;
 case WAIT_SLAR:if(st!=0x40)break;advance(WAIT_DATA,INT|ACK|EN);return;
 case WAIT_DATA:if(st!=(count==N-1?0x58:0x50))break;data[count++]=RDR;if(count==N){stop(2);return;}advance(WAIT_DATA,INT|EN|(count==N-1?0:ACK));return;
 default:break;
 }
 reason=st;if(st==0x38){RCR=INT|EN;finish(3);return;}stop(3);
}
void rtc_diag_status(uint8_t*p){p[0]=result;p[1]=reason;put16(p+2,token);put16(p+4,started);put16(p+6,finished);p[8]=count;p[9]=stage;memcpy(p+10,data,N);}
void rtc_state(uint8_t*p){
 uint32_t s=0;uint16_t ms=0;uint8_t q=quality_at(local);if(q)clock_at(local,&s,&ms);p[0]=q;p[1]=source_on;p[2]=bcast_on;p[3]=source_valid;put32(p+4,local);put32(p+8,s);put16(p+12,ms);put32(p+14,source_on?local-source_last_valid:received_valid?local-accepted_local:0xffffffffUL);put16(p+18,source_on?seq:accepted_seq);p[20]=have_sample;p[21]=result;put32(p+22,last_sample_sec);put16(p+26,rtc_ok_reads);put16(p+28,rtc_fail_reads);p[30]=rtc_present;p[31]=probe_done;p[32]=confidence;put16(p+33,(uint16_t)source_phase_error);put16(p+35,(uint16_t)receiver_residual);put16(p+37,(uint16_t)temperature_q);p[39]=temperature_valid&&q&&local-temperature_local<5000;put32(p+40,temperature_valid?local-temperature_local:0xffffffffUL);
}
static void record_event(uint16_t t,uint8_t kind){event_token=t;event_kind=kind;event_local=local;event_q=quality_at(local);event_sec=0;event_ms=0;if(event_q)clock_at(local,&event_sec,&event_ms);event_valid=1;}
void rtc_event_request(uint16_t t){if(!event_pending){event_pending=1;event_pending_token=t;}}
void rtc_event_status(uint8_t*p){p[0]=event_valid;p[1]=event_q;p[2]=event_kind;put16(p+3,event_token);put32(p+5,event_local);put32(p+9,event_sec);put16(p+13,event_ms);}
uint8_t rtc_tx_frame(uint8_t*p,const uint8_t*uid,uint8_t*n){
 if(source_on&&bcast_on&&quality_at(local)==1){
  if(follow_pending){follow_pending=0;memcpy(p,uid,UID);put16(p+11,seq);put32(p+13,follow_sec);put16(p+17,follow_ms);put16(p+19,(uint16_t)temperature_q);p[21]=temperature_valid&&local-temperature_local<5000;*n=22;return FOLLOW_OP;}
  if(!sync_pending&&due32(local,next_sync)){seq++;sync_pending=1;next_sync=local+1000;memcpy(p,uid,UID);put16(p+11,seq);*n=13;return SYNC_OP;}
 }
 if(event_pending){event_pending=0;memcpy(p,uid,UID);put16(p+11,event_pending_token);*n=13;return EVENT_OP;}
 return 0;
}
void rtc_tx_done(uint8_t code,uint8_t ok,uint16_t now,const uint8_t*p){
 update(now);if(code==SYNC_OP){sync_pending=0;if(ok&&source_on&&bcast_on&&quality_at(local)==1){clock_at(local,&follow_sec,&follow_ms);follow_pending=1;}}
 else if(code==EVENT_OP&&ok)record_event(get16(p+11),1);
}
void rtc_rx(uint8_t code,const uint8_t*p,uint8_t n,uint16_t now){
 update(now);
 if(code==EVENT_OP&&n==13){record_event(get16(p+11),2);return;}
 if(source_on)return;
 if(code==SYNC_OP&&n==13){if(received_valid&&quality_at(local)&&memcmp(accepted_source,p,UID))return;memcpy(pending_source,p,UID);rxseq=get16(p+11);rx_local=local;return;}
 if(code==FOLLOW_OP&&n==22&&rxseq==get16(p+11)&&local-rx_local<2000&&!memcmp(pending_source,p,UID)&&get16(p+17)<1000){
  if(received_valid&&accepted_seq==rxseq&&local-accepted_local<2000&&!memcmp(accepted_source,p,UID))return;
  uint32_t sec=get32(p+13);uint16_t ms=get16(p+17);
  uint16_t gap=(uint16_t)(rxseq-accepted_seq);
  /* A proven lock survives one isolated missed pair if still fresh and the next
     residual confirms consistency. Reacquisition still requires consecutive pairs. */
  if(received_valid&&local-accepted_local<3500&&!memcmp(accepted_source,p,UID)&&(gap==1||(gap==2&&confidence>=2))){
   uint32_t old_s;uint16_t old_ms;clock_at(rx_local,&old_s,&old_ms);int32_t err=(int32_t)(sec-old_s)*1000+(int32_t)ms-old_ms;
   receiver_residual=err>32767?32767:err<-32768?-32768:(int16_t)err;
   if(err>=-30&&err<=30){if(confidence<2)confidence++;}else confidence=0;
  }else{confidence=0;receiver_residual=0;}
  anchor_local=rx_local;anchor_sec=sec;anchor_ms=ms;accepted_local=local;accepted_seq=rxseq;memcpy(accepted_source,p,UID);received_valid=1;temperature_q=(int16_t)get16(p+19);temperature_valid=p[21]&&temperature_q>=-160&&temperature_q<=340;temperature_local=local;
 }
}

uint8_t rtc_quality(void){return quality_at(local);}
uint8_t rtc_detected(void){return rtc_present;}

void rtc_trace_stamp(uint16_t token,uint16_t now){update(now);record_event(token,3);}

/* Europe/Athens: EET UTC+02, EEST UTC+03 under current EU rule.
 * Last Sundays of March/October switch at 01:00 UTC. Epoch2000 Saturday.
 * The protocol and all logged RTC timestamps remain UTC. */
static uint8_t greek_dst(uint32_t sec){
 uint32_t days=sec/86400UL;uint32_t sod=sec%86400UL;uint16_t doy=(uint16_t)days;uint8_t y=0;
 while(y<100&&doy>=(uint16_t)(365+(y%4==0))){doy-=365+(y%4==0);y++;}
 uint16_t march31=31+mdays(y,2)+30;uint16_t oct31=march31+214; /* March31 to October31 =214 days */
 uint32_t start_year=days-doy;uint16_t start=march31-(uint8_t)((start_year+march31+6)%7);uint16_t end=oct31-(uint8_t)((start_year+oct31+6)%7);
 return (doy>start||(doy==start&&sod>=3600UL))&&(doy<end||(doy==end&&sod<3600UL));
}
uint8_t rtc_display_data(uint8_t*f,int16_t*t,uint8_t*v,uint8_t*dst){
 uint8_t q=quality_at(local);*t=temperature_q;*v=q&&temperature_valid&&local-temperature_local<5000;*dst=0;
 if(!q){memset(f,0,6);return 0;}uint32_t sec;uint16_t ms;clock_at(local,&sec,&ms);*dst=greek_dst(sec);sec+=*dst?10800UL:7200UL;
 uint32_t days=sec/86400UL;uint32_t sod=sec%86400UL;uint8_t y=0,m=1;
 while(y<100&&days>=(uint16_t)(365+(y%4==0))){days-=365+(y%4==0);y++;}
 if(y>=100){memset(f,0,6);*v=0;return 0;}
 while(m<12&&days>=mdays(y,m)){days-=mdays(y,m);m++;}f[0]=(uint8_t)days+1;f[1]=m;f[2]=y;f[3]=sod/3600UL;f[4]=(sod/60UL)%60;f[5]=sod%60;return q;
}
