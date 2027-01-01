
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#include "shared_mem.h"
#define NLP_COMBINED
#define NLP_COMBINED_NOINLINE
#define NLP_UID_LEN 11
#define PHY_MAX_FRAME 162
#define SYNC 0xD5
#define TRACE_CTL 0x60
#define PKT_IDLE 0
#define PKT_ARMED 1
#define SM_REQ 0x70
#define SM_JOB_CTL 0x72
#define SM_JOB_BUSY 7
typedef struct {uint8_t bytes[PHY_MAX_FRAME],used,need;uint16_t last;} decoder;
static nlp_shared_mem shared_mem;
typedef struct {uint8_t owner[NLP_UID_LEN],state,error,local_block,remote_block,attempts,waiting;uint16_t ticket,deadline,overall;uint32_t local_epoch,local_version,remote_epoch,remote_version,operation_id,original_local_version;} sm_copy_job;
static sm_copy_job memjob;
static uint8_t uid[11]={1,2,3,4,5,6,7,8,9,10,11};
static uint8_t remote[11]={2,2,3,4,5,6,7,8,9,10,11};
static uint8_t trace_armed,raw_busy,queued,sending;
static uint16_t trace_at,trace_arm_deadline;
static struct {uint8_t state,count;} packet_trace;
static uint8_t out[162],outlen;
static uint8_t enqueue(const uint8_t*b,uint8_t n){memcpy(out,b,n);outlen=n;return 1;}
static void uart_send(const uint8_t*b,uint8_t n){memcpy(out,b,n);outlen=n;}
static uint16_t phy_ms(void){return 1234;}
static uint8_t phy_trace_state(void){return raw_busy;}
static uint8_t phy_trace_count(void){return 0;}
static uint16_t phy_get_ticks(void){return 1333;}
static uint8_t phy_trace_busy(void){return raw_busy;}
static uint16_t phy_trace_delta(uint8_t i){return i;}
#include "combined_guard_generated.inc"

static void call_raw(uint8_t op){
 decoder d={0};d.need=app_frame(d.bytes,TRACE_CTL,uid,&op,1);outlen=0;raw_handler(&d,1);assert(outlen>=22&&out[2]==0xe0);
}
static void call_job(uint8_t start,uint32_t op,uint8_t block){
 decoder d={0};uint8_t payload[34]={0};
 if(start){
  payload[0]=1;memcpy(payload+1,remote,11);sm_put32(payload+12,0x55);payload[16]=0;payload[17]=block;
  sm_put32(payload+18,0x66);sm_put32(payload+22,0);sm_put32(payload+26,op);sm_put32(payload+30,0x99);
  d.need=app_frame(d.bytes,SM_JOB_CTL,uid,payload,34);
 }else{
  payload[1]=1;sm_put32(payload+2,0x99);d.need=app_frame(d.bytes,SM_JOB_CTL,uid,payload,6);
 }
 outlen=0;sm_job_ctl(&d,1);assert(outlen==38&&out[2]==0xf2);
}
int main(void){
 uint32_t epoch;assert(!sm_open(&shared_mem,0x66,&epoch));
 // Active copy, including waiting, rejects a new raw ARM but not status.
 memjob.state=1;memjob.waiting=1;memjob.ticket=7;memjob.operation_id=123;
 call_raw(1);assert(out[14]==1&&!trace_armed&&memjob.state==1&&memjob.ticket==7);
 call_raw(0);assert(out[14]==0);
 // Completed or failed copy permits raw ARM; the RAM pool remains unchanged.
 memjob.state=2;call_raw(1);assert(out[14]==0&&trace_armed&&trace_at==1244&&trace_arm_deadline==1384);
 sm_copy_job save=memjob;nlp_shared_mem pool=shared_mem;
 call_job(1,456,0);assert(out[14]==7&&!memcmp(&save,&memjob,sizeof save)&&!memcmp(&pool,&shared_mem,sizeof pool));
 call_job(0,0,0);assert(out[14]==0&&out[15]==2);
 trace_armed=0;raw_busy=1;call_job(1,456,0);assert(out[14]==7&&!memcmp(&save,&memjob,sizeof save));
 // With raw off, a packet-trace arm does not block the normal decoded job.
 raw_busy=0;packet_trace.state=PKT_ARMED;call_job(1,456,0);assert(out[14]==0&&memjob.state==1&&memjob.operation_id==456&&memjob.ticket==8);
 save=memjob;call_raw(1);assert(out[14]==1&&!trace_armed&&!memcmp(&save,&memjob,sizeof save));
 // Identical repeat remains accepted and mismatched identity remains refused.
 raw_busy=1;call_job(1,456,0);assert(out[14]==0&&!memcmp(&save,&memjob,sizeof save));
 call_job(1,456,1);assert(out[14]==SM_TX_MISMATCH&&!memcmp(&save,&memjob,sizeof save));
 call_job(1,457,0);assert(out[14]==7&&!memcmp(&save,&memjob,sizeof save));
 call_job(0,0,0);assert(out[14]==0&&out[15]==1);
 // A failed job frees raw ARM.
 raw_busy=0;packet_trace.state=PKT_IDLE;memjob.state=3;call_raw(1);assert(out[14]==0&&trace_armed);
 puts("13 exact handler guard scenarios passed");
 return 0;
}
