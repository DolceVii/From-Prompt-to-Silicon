#include <furi.h>
#include <furi_hal.h>
#include <furi_hal_bus.h>
#include <stm32wbxx_ll_tim.h>
#include <stm32wbxx_ll_dma.h>
#include <stm32wbxx_ll_dmamux.h>
#include <gui/gui.h>
#include <expansion/expansion.h>
#include <storage/storage.h>
#include <notification/notification.h>
#include <notification/notification_messages.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "page_rotation.h"
#include "d8_transfer.h"

#define RING_N 4096u
#define MASK (RING_N-1u)
#define LOG_N 64u
#define MAX_FRAME 162u
#define SYNC 0xD5
#define WAVE_N 96u
#define WAVE_BITS 16u
typedef struct { uint32_t t; uint8_t level; } Edge;
// A completed, immutable snapshot of actual digital transitions.
typedef struct {
    uint32_t span, stamp, rate;
    uint8_t n;
    uint32_t dt[WAVE_N];
    uint8_t level[WAVE_N];
} Wave;
typedef struct { uint32_t ms,rate; uint8_t n; uint8_t b[MAX_FRAME]; } Record;
typedef struct {uint32_t sec, anchor, accepted, pairs, rejected; uint16_t ms, seq; int16_t temp_q; bool valid,temp_valid;} RtcData;
typedef struct {
    volatile uint16_t dma_ring[RING_N];
    uint32_t tail,edges,dropped,dma_errors,parity_errors,stall_errors;
    uint32_t capture_poll_at;
    uint8_t capture_level;
    bool capture_on,capture_failed,parity_pending;
    bool exit,reset,change; volatile bool saving,stats_failed; NlpPageRotation pages; bool armed,automatic,locked;
    FuriMessageQueue* input_queue;
    uint32_t bytes,valid,bad,stop_error,ids;
    uint32_t bit,rate,last_rx,at,frame_time,min_edge;
    uint8_t selected,active,index,byte,level,used,need,lastop;
    uint8_t frame[MAX_FRAME],uids[16][11];
    FuriMessageQueue* log_queue; FuriThread* writer; volatile uint8_t transfer_status; volatile bool transfer_intent,transfer_cancel; volatile uint32_t transfer_arm_tick,transfer_done,transfer_size,transfer_rejected; uint8_t transfer_digest[32]; volatile uint32_t logged,log_drop,log_abandon,log_error; uint32_t scan_at,last_good,scan_edges;
    RtcData rtc; FuriMutex* rtc_lock;
    uint8_t pending_source[11],accepted_source[11];
    uint16_t pending_seq; uint32_t pending_at;
    bool pending;
    Wave wave_build, wave_view;
    uint32_t wave_start, wave_last, wave_count, wave_overflow, wave_bad;
    bool wave_active;
} App;
static const uint32_t rates[]={48000,36000,24000,12000};
static const uint32_t ticks[]={1332,1776,2668,5332};
static uint32_t cycles(void){return furi_hal_cortex_timer_get(0).start;}
static uint16_t crc16(const uint8_t* d,uint8_t n){
    uint16_t c=0xffff; while(n--){c^=(uint16_t)*d++<<8;
    for(uint8_t i=0;i<8;i++)c=(c&0x8000)?(uint16_t)((c<<1)^0x1021):(uint16_t)(c<<1);}return c;
}
// TIM17 CH1 on PA7 AF14: hardware timestamps for both edges.
// DMA1 CH3 is unassigned in the official firmware resource table.
#define CAP_DMA DMA1
#define CAP_CH LL_DMA_CHANNEL_3
#define CAP_SCALE 64u
static uint32_t capture_head(void){return (RING_N-LL_DMA_GetDataLength(CAP_DMA,CAP_CH))&MASK;}
static void capture_stop(App* a){
    if(!a->capture_on)return;
    LL_TIM_CC_DisableChannel(TIM17,LL_TIM_CHANNEL_CH1);
    LL_TIM_DisableDMAReq_CC1(TIM17);
    LL_DMA_DisableChannel(CAP_DMA,CAP_CH);
    LL_TIM_DisableCounter(TIM17);
    LL_DMA_ClearFlag_GI3(CAP_DMA);
    furi_hal_gpio_init(&gpio_ext_pa7,GpioModeInput,GpioPullNo,GpioSpeedLow);
    furi_hal_bus_disable(FuriHalBusTIM17);
    a->capture_on=false;
}
static bool capture_start(App* a){
    if(furi_hal_bus_is_enabled(FuriHalBusTIM17)||LL_DMA_IsEnabledChannel(CAP_DMA,CAP_CH))return false;
    furi_hal_bus_enable(FuriHalBusTIM17);
    a->capture_on=true;
    LL_TIM_SetPrescaler(TIM17,CAP_SCALE-1u);
    LL_TIM_SetAutoReload(TIM17,0xffff);
    LL_TIM_GenerateEvent_UPDATE(TIM17);TIM17->SR=0;
    LL_TIM_IC_SetActiveInput(TIM17,LL_TIM_CHANNEL_CH1,LL_TIM_ACTIVEINPUT_DIRECTTI);
    LL_TIM_IC_SetPolarity(TIM17,LL_TIM_CHANNEL_CH1,LL_TIM_IC_POLARITY_BOTHEDGE);
    LL_TIM_IC_SetFilter(TIM17,LL_TIM_CHANNEL_CH1,LL_TIM_IC_FILTER_FDIV1);
    LL_DMA_ClearFlag_GI3(CAP_DMA);
    LL_DMA_SetPeriphRequest(CAP_DMA,CAP_CH,LL_DMAMUX_REQ_TIM17_CH1);
    LL_DMA_ConfigTransfer(CAP_DMA,CAP_CH,LL_DMA_DIRECTION_PERIPH_TO_MEMORY|LL_DMA_MODE_CIRCULAR|
        LL_DMA_PERIPH_NOINCREMENT|LL_DMA_MEMORY_INCREMENT|LL_DMA_PDATAALIGN_HALFWORD|
        LL_DMA_MDATAALIGN_HALFWORD|LL_DMA_PRIORITY_VERYHIGH);
    LL_DMA_ConfigAddresses(CAP_DMA,CAP_CH,(uint32_t)&TIM17->CCR1,(uint32_t)a->dma_ring,LL_DMA_DIRECTION_PERIPH_TO_MEMORY);
    LL_DMA_SetDataLength(CAP_DMA,CAP_CH,RING_N);
    furi_hal_gpio_init_ex(&gpio_ext_pa7,GpioModeAltFunctionOpenDrain,GpioPullNo,GpioSpeedLow,GpioAltFn14TIM17);
    LL_TIM_EnableCounter(TIM17);
    // Verify timer clock against the system DWT before enabling the input capture.
    uint32_t dt=cycles();uint16_t ct=(uint16_t)TIM17->CNT;
    furi_delay_ms(2);
    uint32_t elapsed=cycles()-dt;uint32_t timer_elapsed=(uint16_t)((uint16_t)TIM17->CNT-ct)*CAP_SCALE;
    if(timer_elapsed<elapsed*9u/10u||timer_elapsed>elapsed*11u/10u){capture_stop(a);return false;}
    a->tail=0; a->capture_level=a->level=furi_hal_gpio_read(&gpio_ext_pa7);
    a->capture_poll_at=cycles();a->parity_pending=false;
    LL_DMA_EnableChannel(CAP_DMA,CAP_CH);
    LL_TIM_EnableDMAReq_CC1(TIM17);
    LL_TIM_CC_EnableChannel(TIM17,LL_TIM_CHANNEL_CH1);
    return true;
}
static uint16_t read16(const uint8_t* p){return (uint16_t)p[0]|((uint16_t)p[1]<<8);}
static uint32_t read32(const uint8_t* p){return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24);}
static uint32_t edge_tick(uint32_t t){
    return furi_get_tick()-(uint32_t)(cycles()-t)/64000u;
}
static void rtc_feed(App* a,const uint8_t* b,uint8_t n,uint32_t t){
    if(b[2]!=0x62 && b[2]!=0x63)return;
    for(uint8_t i=3;i<14;i++){if(b[i]!=0)return;}
    uint32_t now=edge_tick(t);
    const uint8_t* p=b+14;
    if(furi_mutex_acquire(a->rtc_lock,FuriWaitForever)!=FuriStatusOk)return;
    RtcData* r=&a->rtc;
    if(b[2]==0x62 && n==29){
        if(!r->valid || now-r->accepted>=3500u || memcmp(a->accepted_source,p,11)==0){
            memcpy(a->pending_source,p,11);a->pending_seq=read16(p+11);a->pending_at=now;a->pending=true;
        }
    }else if(b[2]==0x63 && n==38){
        uint16_t seq=read16(p+11),ms=read16(p+17);
        uint32_t sec=read32(p+13);int16_t q=(int16_t)read16(p+19);
        bool match=a->pending && seq==a->pending_seq && now-a->pending_at<2000u && memcmp(a->pending_source,p,11)==0;
        bool repeat=r->valid && seq==r->seq && now-r->accepted<2000u && memcmp(a->accepted_source,p,11)==0;
        if(match && !repeat && ms<1000u && sec<3155760000u && p[21]<=1u){
            r->sec=sec;r->ms=ms;r->anchor=a->pending_at;r->accepted=now;r->seq=seq;r->temp_q=q;
            r->temp_valid=p[21]&&q>=-160&&q<=340;r->valid=true;r->pairs++;
            memcpy(a->accepted_source,p,11);a->pending=false;
        }else if(!repeat){r->rejected++;}
    }
    furi_mutex_release(a->rtc_lock);
}
static uint8_t month_days(uint8_t y,uint8_t m){
    static const uint8_t len[]={31,28,31,30,31,30,31,31,30,31,30,31};
    return len[m-1]+((m==2 && y%4==0)?1:0);
}
static bool athens_dst(uint32_t sec){
    uint32_t days=sec/86400u,sod=sec%86400u;uint16_t doy=days;uint8_t y=0;
    while(y<100 && doy>=365u+(y%4==0)){doy-=365u+(y%4==0);y++;}
    uint16_t march31=31+month_days(y,2)+30,oct31=march31+214;
    uint32_t year_start=days-doy;
    uint16_t start=march31-(year_start+march31+6)%7,end=oct31-(year_start+oct31+6)%7;
    return (doy>start || (doy==start && sod>=3600u)) && (doy<end || (doy==end && sod<3600u));
}
static void date_parts(uint32_t sec,uint8_t* f){
    uint32_t day=sec/86400u,sod=sec%86400u;uint8_t y=0,m=1;
    while(y<100 && day>=365u+(y%4==0)){day-=365u+(y%4==0);y++;}
    while(m<12 && day>=month_days(y,m)){day-=month_days(y,m);m++;}
    f[0]=day+1;f[1]=m;f[2]=y;f[3]=sod/3600u;f[4]=(sod/60u)%60;f[5]=sod%60;
}
static RtcData rtc_snapshot(App* a){
    RtcData r={0};
    if(furi_mutex_acquire(a->rtc_lock,FuriWaitForever)==FuriStatusOk){r=a->rtc;furi_mutex_release(a->rtc_lock);}
    return r;
}
static void draw_rtc(Canvas* c,App* a){
    char b[64];
    if(a->transfer_status==3){
        __DMB();canvas_clear(c);canvas_set_font(c,FontPrimary);canvas_draw_str(c,1,10,"VERIFIED SHA-256");canvas_draw_line(c,0,13,127,13);canvas_set_font(c,FontSecondary);
        for(unsigned row=0;row<4;row++){for(unsigned i=0;i<8;i++)snprintf(b+2*i,3,"%02x",a->transfer_digest[row*8+i]);canvas_draw_str(c,2,24+10*row,b);}
        canvas_draw_str(c,2,63,"DOWN next / BACK");return;
    }
    RtcData r=rtc_snapshot(a);uint32_t now=furi_get_tick(),age=now-r.accepted;
    canvas_clear(c);canvas_set_font(c,FontPrimary);canvas_draw_str(c,1,10,"NLP-BUS  /  RTC");
    canvas_draw_line(c,0,13,127,13);
    if(r.valid && age<10000u){
        uint32_t sec=r.sec+(r.ms+(now-r.anchor))/1000u;
        bool dst=athens_dst(sec);uint8_t f[6];date_parts(sec+(dst?10800u:7200u),f);
        canvas_set_font(c,FontBigNumbers);snprintf(b,sizeof(b),"%02u:%02u:%02u",f[3],f[4],f[5]);
        canvas_draw_str_aligned(c,64,33,AlignCenter,AlignBottom,b);
        canvas_set_font(c,FontSecondary);
        snprintf(b,sizeof(b),"%02u/%02u/20%02u  %s  %s",f[0],f[1],f[2],dst?"EEST":"EET",age<3500u?"SYNC":"HOLD");
        canvas_draw_str_aligned(c,64,44,AlignCenter,AlignBottom,b);
        if(r.temp_valid && age<5000u){
            int q=r.temp_q;unsigned m=q<0?-q:q;snprintf(b,sizeof(b),"RTC TEMP: %s%u.%02u C",q<0?"-":"",m/4,(m%4)*25);
        }else snprintf(b,sizeof(b),"RTC TEMP: --.-- C");
        canvas_draw_str_aligned(c,64,54,AlignCenter,AlignBottom,b);
    }else{
        canvas_set_font(c,FontPrimary);canvas_draw_str_aligned(c,64,33,AlignCenter,AlignBottom,"--:--:--");
        canvas_set_font(c,FontSecondary);canvas_draw_str_aligned(c,64,44,AlignCenter,AlignBottom,a->capture_failed?"Capture unavailable":(a->armed?"Waiting for RTC":"Press OK to start"));
        canvas_draw_str_aligned(c,64,54,AlignCenter,AlignBottom,"RTC TEMP: --.-- C");
    }
    canvas_draw_line(c,0,55,127,55);canvas_set_font(c,FontSecondary);
    snprintf(b,sizeof(b),"RX %luk ID:%lu PG:%s",(unsigned long)(a->rate/1000u),(unsigned long)a->ids,a->pages.automatic?"AUTO":"HOLD");
    canvas_draw_str(c,2,63,b);
}
static void feed(App* a,uint8_t b,uint32_t t){
    a->bytes++;
    if((uint32_t)(t-a->last_rx)>640000u)a->used=0;
    a->last_rx=t;
    if(!a->used){if(b==SYNC){a->frame[a->used++]=b;a->frame_time=t;}return;}
    if(a->used==1){if(b<12||b>158){a->used=0;return;}a->need=b+4;}
    a->frame[a->used++]=b;
    if(a->used!=a->need)return;
    uint8_t n=a->need;uint16_t crc=crc16(a->frame+1,n-3);
    if(crc==((uint16_t)a->frame[n-1]<<8|a->frame[n-2])){
        a->valid++;a->last_good=furi_get_tick();a->scan_edges=a->edges;a->lastop=a->frame[2];rtc_feed(a,a->frame,n,t);
        bool any=false;for(int i=3;i<14;i++)if(a->frame[i])any=true;
        if(any){bool known=false;for(uint32_t i=0;i<a->ids;i++)if(!memcmp(a->uids[i],a->frame+3,11))known=true;
        if(!known&&a->ids<16)memcpy(a->uids[a->ids++],a->frame+3,11);}
        if(a->frame[2]==D8_RX_OP&&!memcmp(a->frame+3,D8_RX_UID,11)){Record r={.ms=furi_get_tick(),.rate=a->rate,.n=n};memcpy(r.b,a->frame,n);if(furi_message_queue_put(a->log_queue,&r,0)!=FuriStatusOk)a->log_drop++;}
    }else a->bad++;
    a->used=0;
}
static void advance(App* a,uint32_t t){
    while(a->active && (int32_t)(t-a->at)>=0){
        if(a->index==0){if(a->level){a->active=0;break;}}
        else if(a->index<=8){if(a->level)a->byte|=(1u<<(a->index-1));}
        else {if(a->level)feed(a,a->byte,a->at);else{a->stop_error++;a->used=0;}
              a->active=0;break;}
        a->index++;a->at+=a->bit;
    }
}
// Never touch the GPIO or timer configuration: display taps the existing RX stream.
static void wave_invalidate(App* a){
    a->wave_active=false;
    if(furi_mutex_acquire(a->rtc_lock,FuriWaitForever)==FuriStatusOk){
        a->wave_view.n=0;furi_mutex_release(a->rtc_lock);
    }
}
static void wave_finish(App* a,uint32_t t){
    if(!a->wave_active || (int32_t)(t-a->wave_start)<(int32_t)a->wave_build.span)return;
    a->wave_active=false;
    a->wave_build.stamp=edge_tick(a->wave_start+a->wave_build.span);
    a->wave_last=furi_get_tick();
    if(furi_mutex_acquire(a->rtc_lock,FuriWaitForever)==FuriStatusOk){
        a->wave_view=a->wave_build;a->wave_count++;
        furi_mutex_release(a->rtc_lock);
    }
}
static void wave_edge(App* a,Edge e){
    wave_finish(a,e.t);
    if(a->wave_active){
        Wave* w=&a->wave_build;
        if(w->n>=WAVE_N){
            a->wave_active=false;a->wave_overflow++;a->wave_last=furi_get_tick();
        }else{
            w->dt[w->n]=e.t-a->wave_start;
            w->level[w->n++]=e.level;
        }
    }else if(!e.level && a->level && ((!a->wave_count && !a->wave_overflow) || furi_get_tick()-a->wave_last>=180u)){
        // Trigger on an observed falling edge, at most about five times per second.
        a->wave_start=e.t;a->wave_build.span=a->bit*WAVE_BITS;
        a->wave_build.rate=a->rate;a->wave_build.n=1;
        a->wave_build.dt[0]=0;a->wave_build.level[0]=0;
        a->wave_active=true;
    }
}
static void draw_wave(Canvas* c,App* a){
    Wave w={0};
    if(furi_mutex_acquire(a->rtc_lock,FuriWaitForever)==FuriStatusOk){
        w=a->wave_view;furi_mutex_release(a->rtc_lock);
    }
    canvas_clear(c);canvas_set_font(c,FontPrimary);
    canvas_draw_str(c,1,10,"NLP-BUS  /  PULSES");
    canvas_draw_line(c,0,13,127,13);
    canvas_set_font(c,FontSecondary);
    if(!w.n){
        canvas_draw_str_aligned(c,64,33,AlignCenter,AlignBottom,a->capture_failed?"Capture unavailable":(a->armed?"Waiting for edges":"Press OK to start"));
        canvas_draw_str(c,2,63,a->pages.automatic?"PG:AUTO  DOWN next":"PG:HOLD  DOWN next");return;
    }
    const int x0=12,x1=126,yh=24,yl=43;
    canvas_draw_str(c,1,yh+3,"1");canvas_draw_str(c,1,yl+3,"0");
    for(int k=0;k<=4;k++){
        int x=x0+(x1-x0)*k/4;
        for(int y=16;y<=49;y+=4)canvas_draw_dot(c,x,y);
    }
    // A falling-edge trigger at x0; subsequent timestamps determine all edge positions.
    canvas_draw_line(c,x0,yh,x0,yl);
    int prev=x0,level=w.level[0]?yh:yl;
    for(uint8_t j=1;j<w.n;j++){
        int x=x0+(int)((w.dt[j]*(uint32_t)(x1-x0))/w.span);
        int next=w.level[j]?yh:yl;
        canvas_draw_line(c,prev,level,x,level);
        if(next!=level)canvas_draw_line(c,x,level,x,next);
        prev=x;level=next;
    }
    canvas_draw_line(c,prev,level,x1,level);
    char b[40];uint32_t us=(w.span+32u)/64u;
    snprintf(b,sizeof(b),"%luk  %luus  %u edges",(unsigned long)(w.rate/1000u),(unsigned long)us,w.n);
    canvas_draw_str(c,2,54,b);
    canvas_draw_line(c,0,55,127,55);
    snprintf(b,sizeof(b),"%s  PG:%s  DOWN",furi_get_tick()-w.stamp<1000u?"LIVE":"HOLD",a->pages.automatic?"AUTO":"HOLD");canvas_draw_str(c,2,63,b);
}
static void consume(App* a,Edge e){
    wave_edge(a,e);
    advance(a,e.t);
    if(!a->active && a->level && !e.level){
        a->active=1;a->index=0;a->byte=0;a->at=e.t+a->bit/2;
    }
    a->level=e.level;
}
// Drain a snapshot of the DMA producer. Timestamp each edge using the sampled
// free-running timer and the common 64 MHz DWT timebase (1 us capture resolution). Never advance the
// decoder beyond the producer snapshot.
static void capture_poll(App* a){
    uint32_t before=cycles();uint32_t head=capture_head();uint16_t ctr;uint32_t now,start;
    do{start=cycles();ctr=(uint16_t)TIM17->CNT;now=cycles();}while(now-start>256u);
    uint32_t elapsed=now-a->capture_poll_at;a->capture_poll_at=now;
    bool te=LL_DMA_IsActiveFlag_TE3(CAP_DMA);
    bool over=(TIM17->SR&TIM_SR_CC1OF)!=0;
    if(te||over||elapsed>3700000u){
        if(te||over)a->dma_errors++;
        if(elapsed>3700000u)a->stall_errors++;
        a->dropped++;a->tail=head;a->active=a->used=0;
        a->capture_level=a->level=furi_hal_gpio_read(&gpio_ext_pa7);a->parity_pending=false;
        wave_invalidate(a);TIM17->SR=~TIM_SR_CC1OF;LL_DMA_ClearFlag_GI3(CAP_DMA);
        if(te){capture_stop(a);a->capture_failed=true;a->armed=false;}
        return;
    }
    while(a->tail!=head){
        __DMB();uint16_t stamp=a->dma_ring[a->tail];a->tail=(a->tail+1u)&MASK;
        uint32_t age=(uint16_t)(ctr-stamp)*CAP_SCALE;
        a->capture_level^=1u;a->edges++;
        consume(a,(Edge){now-age,a->capture_level});
    }
    // A stable producer with inconsistent physical level means a lost edge.
    bool pin=furi_hal_gpio_read(&gpio_ext_pa7);
    if(capture_head()==head&&pin!=a->capture_level){
        if(a->parity_pending){
            a->parity_errors++;a->dropped++;a->capture_level=a->level=pin;
            a->active=a->used=0;wave_invalidate(a);a->parity_pending=false;
        }else a->parity_pending=true;
        return;
    }else a->parity_pending=false;
    advance(a,before-64u);wave_finish(a,before-64u);
}
static void draw_diagnostics(Canvas* c,App* a){
    char b[64];
    canvas_clear(c);canvas_set_font(c,FontPrimary);canvas_draw_str(c,1,10,"NLP-BUS / ERRORS");
    canvas_draw_line(c,0,13,127,13);canvas_set_font(c,FontSecondary);
    snprintf(b,sizeof(b),"Stop:%lu DMA:%lu",(unsigned long)a->stop_error,(unsigned long)a->dma_errors);canvas_draw_str(c,2,24,b);
    snprintf(b,sizeof(b),"Parity:%lu Stall:%lu",(unsigned long)a->parity_errors,(unsigned long)a->stall_errors);canvas_draw_str(c,2,34,b);
    snprintf(b,sizeof(b),"SD drop:%lu",(unsigned long)(a->log_drop+a->log_abandon));canvas_draw_str(c,2,44,b);
    snprintf(b,sizeof(b),"SD errors:%lu",(unsigned long)a->log_error);canvas_draw_str(c,2,54,b);
    canvas_draw_str(c,2,63,a->pages.automatic?"PG:AUTO  DOWN next":"PG:HOLD  DOWN next");
}
static void draw(Canvas* c,void* ctx){
    App* a=ctx;char b[64];
    if(a->saving){canvas_clear(c);canvas_set_font(c,FontPrimary);canvas_draw_str_aligned(c,64,32,AlignCenter,AlignCenter,a->stats_failed?"Stats save failed":"Saving log...");return;}
    if(a->pages.page==0){draw_rtc(c,a);return;}
    if(a->pages.page==2){draw_wave(c,a);return;}
    if(a->pages.page==3){draw_diagnostics(c,a);return;}
    canvas_clear(c);canvas_set_font(c,FontPrimary);canvas_draw_str(c,1,10,"D8 FILE RX / TEST");
    canvas_draw_line(c,0,13,127,13);canvas_set_font(c,FontSecondary);
    const char* labels[]={"Pair file required","Waiting for manifest","Receiving test file","VERIFIED test FAP","Transfer failed","Timed out"};
    uint8_t status=a->transfer_status;
    canvas_draw_str(c,2,24,status<6?labels[status]:"Unknown");
    snprintf(b,sizeof(b),"%lu / %lu B",(unsigned long)a->transfer_done,(unsigned long)a->transfer_size);canvas_draw_str(c,2,34,b);
    snprintf(b,sizeof(b),"Reject:%lu Qdrop:%lu",(unsigned long)a->transfer_rejected,(unsigned long)a->log_drop);canvas_draw_str(c,2,44,b);
    snprintf(b,sizeof(b),"RX %luk %s",(unsigned long)(a->rate/1000u),a->automatic?(a->locked?"AUTO":"SCAN"):"MAN");canvas_draw_str(c,2,54,b);
    canvas_draw_str(c,2,63,a->capture_failed?"Capture unavailable":(a->armed?"DOWN views / BACK":"OK arm passive RX"));
}
static void input(InputEvent* e,void* ctx){
    App* a=ctx;
    if(e->type!=InputTypeShort && !(e->type==InputTypeLong && e->key==InputKeyDown))return;
    furi_message_queue_put(a->input_queue,e,0);
}
static void process_input(App* a){
    InputEvent event;
    while(furi_message_queue_get(a->input_queue,&event,0)==FuriStatusOk){
        InputKey key=event.key;
        if(event.type==InputTypeLong){
            if(key==InputKeyDown)nlp_page_event(&a->pages,furi_get_tick(),NlpPageToggle);
            continue;
        }
        if(key==InputKeyBack){a->transfer_cancel=true;a->exit=true;}
        if(key==InputKeyDown)nlp_page_event(&a->pages,furi_get_tick(),NlpPageNext);
        if(key==InputKeyOk)a->reset=true;
        if(key==InputKeyUp){a->automatic=!a->automatic;a->locked=false;a->change=true;}
        if(key==InputKeyLeft||key==InputKeyRight){
            a->selected=(a->selected+(key==InputKeyRight?1:3))%4;a->automatic=false;a->change=true;
        }
    }
}
static void reset_decoder(App* a,bool reset_stats){
    // Retain already-accumulated edge parity; only reset decoding state.
    if(a->capture_on)capture_poll(a);
    if(reset_stats)a->edges=a->dropped=a->dma_errors=a->parity_errors=a->stall_errors=a->stop_error=0;
    wave_invalidate(a);
    a->bytes=a->valid=a->bad=a->ids=0;a->scan_at=a->last_good=furi_get_tick();a->scan_edges=a->edges;
    a->lastop=a->active=a->used=0;a->pending=false;
    a->bit=ticks[a->selected];a->rate=rates[a->selected];
    a->level=a->capture_level;
}
static void stage(const char* msg){
    Storage* st=furi_record_open(RECORD_STORAGE);
    storage_common_mkdir(st,"/ext/apps_data/nlp_bus_d8_receiver");
    File* f=storage_file_alloc(st);
    if(storage_file_open(f,"/ext/apps_data/nlp_bus_d8_receiver/stage.txt",FSAM_WRITE,FSOM_OPEN_APPEND)){
        storage_file_write(f,msg,strlen(msg));storage_file_write(f,"\n",1);storage_file_close(f);
    }
    storage_file_free(f);furi_record_close(RECORD_STORAGE);
}
#define PAIR_PATH "/ext/apps_data/nlp_bus_d8_receiver/pair.bin"
#define PART_PATH "/ext/apps_data/nlp_bus_d8_receiver/received_test.part"
#define FINAL_PATH "/ext/apps_data/nlp_bus_d8_receiver/received_test.fap"
typedef struct {Storage* st;File* f;App* app;bool open,created;} TransferFile;
static bool transfer_begin(void* ctx,uint32_t length){
    UNUSED(length);TransferFile* t=ctx;
    if(t->app->transfer_cancel)return false;
    if(storage_common_stat(t->st,FINAL_PATH,NULL)!=FSE_NOT_EXIST || storage_common_stat(t->st,PART_PATH,NULL)!=FSE_NOT_EXIST)return false;
    t->open=storage_file_open(t->f,PART_PATH,FSAM_WRITE,FSOM_CREATE_NEW);t->created=t->open;return t->open;
}
static bool transfer_write(void* ctx,const uint8_t* b,size_t n){
    TransferFile* t=ctx;return !t->app->transfer_cancel && t->open && storage_file_write(t->f,b,n)==n;
}
static bool transfer_commit(void* ctx,uint32_t length,const uint8_t digest[32]){
    TransferFile* t=ctx;
    if(t->app->transfer_cancel||!t->open)return false;
    bool synced=storage_file_sync(t->f);bool closed=storage_file_close(t->f);t->open=false;
    if(!synced||!closed)return false;
    t->open=storage_file_open(t->f,PART_PATH,FSAM_READ,FSOM_OPEN_EXISTING);
    if(!t->open)return false;
    bool ok=storage_file_size(t->f)==length;D8Sha hash;d8_sha_init(&hash);
    uint8_t b[256];uint32_t count=0;
    while(ok&&count<length){size_t n=length-count;if(n>sizeof(b))n=sizeof(b);
        if(storage_file_read(t->f,b,n)!=n){ok=false;break;}
        if(!count && (n<4||memcmp(b,"\x7f" "ELF",4))){ok=false;break;}
        d8_sha_update(&hash,b,n);count+=(uint32_t)n;
    }
    uint8_t actual[32];d8_sha_final(&hash,actual);
    ok=ok&&count==length&&d8_equal(actual,digest,32);
    if(!storage_file_close(t->f))ok=false;
    t->open=false;
    if(!ok||t->app->transfer_cancel||storage_common_stat(t->st,FINAL_PATH,NULL)!=FSE_NOT_EXIST)return false;
    if(storage_common_rename(t->st,PART_PATH,FINAL_PATH)!=FSE_OK)return false;
    t->created=false;return true;
}
static int32_t logger(void* ctx){
    App* a=ctx;Storage* st=furi_record_open(RECORD_STORAGE);File* f=storage_file_alloc(st);
    uint8_t pair[D8_RX_PAIR];bool paired=storage_file_open(f,PAIR_PATH,FSAM_READ,FSOM_OPEN_EXISTING);
    if(paired){paired=storage_file_size(f)==sizeof(pair)&&storage_file_read(f,pair,sizeof(pair))==sizeof(pair);if(!storage_file_close(f))paired=false;}
    TransferFile t={.st=st,.f=f,.app=a};D8Receiver rx;
    if(paired){d8_receiver_init(&rx,pair,(D8Storage){transfer_begin,transfer_write,transfer_commit,&t});a->transfer_status=1;}
    d8_wipe(pair,sizeof(pair));
    Record r;bool armed_seen=false,expired=false;uint32_t started=0,last_progress=0;
    while(true){
        FuriStatus event=furi_message_queue_get(a->log_queue,&r,furi_ms_to_ticks(100));
        uint32_t now=furi_get_tick();
        if(a->transfer_intent&&!armed_seen){armed_seen=true;started=last_progress=a->transfer_arm_tick;}
        if(paired&&!expired&&armed_seen&&rx.status<=D8_RECEIVING&&
           (now-started>=1200000u || now-last_progress>=(rx.status==D8_READY?120000u:300000u))){
            expired=true;a->transfer_status=5;
            if(t.open){storage_file_close(t.f);t.open=false;}
            if(t.created&&storage_common_remove(st,PART_PATH)==FSE_OK)t.created=false;
        }
        if(event==FuriStatusErrorTimeout)continue;
        if(event!=FuriStatusOk||!r.n)break;
        if(a->transfer_cancel||!paired||expired){a->log_abandon++;continue;}
        uint32_t previous=rx.done;D8Status before=rx.status;
        d8_receiver_feed(&rx,r.b+14,(size_t)r.n-16);
        if(rx.done>previous){a->logged++;last_progress=now;}
        if(before==D8_READY&&rx.status==D8_RECEIVING)last_progress=now;
        if(before!=D8_FAILED&&rx.status==D8_FAILED)a->log_error++;
        if(rx.status==D8_VERIFIED){memcpy(a->transfer_digest,rx.digest,32);__DMB();}
        a->transfer_done=rx.done;a->transfer_size=rx.length;a->transfer_rejected=rx.rejected;a->transfer_status=(uint8_t)rx.status+1;
    }
    if(t.open)storage_file_close(t.f);
    if(t.created)storage_common_remove(t.st,PART_PATH);
    if(paired)d8_wipe(&rx,sizeof(rx));
    storage_file_free(f);furi_record_close(RECORD_STORAGE);return 0;
}
static bool save(App* a){
    bool ok=false;
    Storage* st=furi_record_open(RECORD_STORAGE);
    File* f=storage_file_alloc(st);char b[220];
    if(storage_file_open(f,"/ext/apps_data/nlp_bus_d8_receiver/stats.txt",FSAM_WRITE,FSOM_CREATE_ALWAYS)){
        ok=true;
        int n=snprintf(b,sizeof(b),"rate=%lu edges=%lu bytes=%lu valid=%lu crc_error=%lu\n",(unsigned long)a->rate,(unsigned long)a->edges,(unsigned long)a->bytes,(unsigned long)a->valid,(unsigned long)a->bad);
        if(n<0 || (size_t)n>=sizeof(b) || storage_file_write(f,b,n)!=(size_t)n)ok=false;
        n=snprintf(b,sizeof(b),"stop_error=%lu dropped=%lu ids=%lu logged=%lu log_drop=%lu log_abandon=%lu log_error=%lu\n",(unsigned long)a->stop_error,(unsigned long)a->dropped,(unsigned long)a->ids,(unsigned long)a->logged,(unsigned long)a->log_drop,(unsigned long)a->log_abandon,(unsigned long)a->log_error);if(n<0 || (size_t)n>=sizeof(b) || storage_file_write(f,b,n)!=(size_t)n)ok=false;
        RtcData r=rtc_snapshot(a);n=snprintf(b,sizeof(b),"rtc_pairs=%lu rtc_rejected=%lu rtc_sec2000=%lu rtc_ms=%u rtc_temp_q4=%d rtc_temp_valid=%u rtc_age_ms=%lu\n",(unsigned long)r.pairs,(unsigned long)r.rejected,(unsigned long)r.sec,r.ms,r.temp_q,r.temp_valid,(unsigned long)(furi_get_tick()-r.accepted));if(n<0 || (size_t)n>=sizeof(b) || storage_file_write(f,b,n)!=(size_t)n)ok=false;
        n=snprintf(b,sizeof(b),"wave_count=%lu wave_overflow=%lu wave_bad=%lu wave_edges=%u wave_span_ticks=%lu page=%u\n",(unsigned long)a->wave_count,(unsigned long)a->wave_overflow,(unsigned long)a->wave_bad,a->wave_view.n,(unsigned long)a->wave_view.span,a->pages.page);if(n<0 || (size_t)n>=sizeof(b) || storage_file_write(f,b,n)!=(size_t)n)ok=false;
        n=snprintf(b,sizeof(b),"capture=TIM17_DMA dma_errors=%lu parity_errors=%lu stall_errors=%lu\n",(unsigned long)a->dma_errors,(unsigned long)a->parity_errors,(unsigned long)a->stall_errors);if(n<0 || (size_t)n>=sizeof(b) || storage_file_write(f,b,n)!=(size_t)n)ok=false;
        if(a->transfer_status==3){
            memcpy(b,"verified_sha256=",16);for(unsigned i=0;i<32;i++)snprintf(b+16+2*i,3,"%02x",a->transfer_digest[i]);b[80]='\n';b[81]=0;
            if(storage_file_write(f,b,81)!=81)ok=false;
        }
        n=snprintf(b,sizeof(b),"test_destination=%s\n",FINAL_PATH);if(n<0 || (size_t)n>=sizeof(b) || storage_file_write(f,b,n)!=(size_t)n)ok=false;
        if(!storage_file_sync(f))ok=false;
        if(!storage_file_close(f))ok=false;
    }
    storage_file_free(f);furi_record_close(RECORD_STORAGE);return ok;
}
int32_t nlp_bus_d8_receiver_app(void* arg){
    UNUSED(arg); App* a=calloc(1,sizeof(App)); if(!a)return -1;
    a->selected=0;a->automatic=true;a->rate=rates[0];a->bit=ticks[0];a->rtc_lock=furi_mutex_alloc(FuriMutexTypeNormal);
    nlp_page_init(&a->pages,furi_get_tick());a->pages.page=1;a->pages.automatic=false;
    stage("D8 test file receiver entry");
    Expansion* expansion=furi_record_open(RECORD_EXPANSION);
    expansion_disable(expansion);
    stage("expansion disabled");
    furi_hal_power_insomnia_enter();
    NotificationApp* notification=furi_record_open(RECORD_NOTIFICATION);
    notification_message_block(notification,&sequence_display_backlight_enforce_on);
    stage("insomnia");
    furi_hal_gpio_init(&gpio_ext_pa7,GpioModeInput,GpioPullNo,GpioSpeedLow);
    a->level=furi_hal_gpio_read(&gpio_ext_pa7);
    stage("input initialized");
    a->input_queue=furi_message_queue_alloc(16,sizeof(InputEvent));
    Gui* g=furi_record_open(RECORD_GUI);ViewPort* vp=view_port_alloc();
    view_port_draw_callback_set(vp,draw,a);view_port_input_callback_set(vp,input,a);
    gui_add_view_port(g,vp,GuiLayerFullscreen);
    stage("GUI ready");
    a->log_queue=furi_message_queue_alloc(LOG_N,sizeof(Record));
    a->writer=furi_thread_alloc_ex("D8FileRX",4096,logger,a);
    furi_thread_set_priority(a->writer,FuriThreadPriorityLow);
    furi_thread_start(a->writer);
    uint32_t last=0;
    while(!a->exit){
        process_input(a);if(a->exit)break;
        if(!a->armed){
            if(a->reset){
                a->reset=false;a->change=false;a->locked=false;reset_decoder(a,true);stage("arming hardware capture");
                a->capture_failed=!capture_start(a);
                a->armed=!a->capture_failed;
                if(a->armed){a->transfer_arm_tick=furi_get_tick();a->transfer_intent=true;}
                nlp_page_restart(&a->pages,furi_get_tick());
                a->scan_at=a->last_good=furi_get_tick();a->scan_edges=a->edges;
                if(!a->armed)stage("capture unavailable");
            }
            if(!a->armed){
                a->rate=rates[a->selected];a->bit=ticks[a->selected];
                view_port_update(vp);furi_delay_ms(100);continue;
            }
        }
        if(a->change||a->reset){bool reset_stats=a->reset;a->change=a->reset=false;a->locked=false;reset_decoder(a,reset_stats);}
        if(a->capture_on)capture_poll(a);
        uint32_t ms=furi_get_tick();
        if(a->automatic){
            if(a->valid>=2)a->locked=true;
            if((!a->locked && ms-a->scan_at>=2500u && ms-a->last_good>=2500u && a->edges-a->scan_edges>10 && a->valid<2) || (a->locked && ms-a->last_good>=5000u && a->edges-a->scan_edges>100u)){
                a->locked=false;
                a->selected=(a->selected+1)%4;reset_decoder(a,false);
            }
        }
        if(ms-last>=200){last=ms;nlp_page_event(&a->pages,ms,NlpPageTick);view_port_update(vp);}
        furi_delay_ms(1);
    }
    capture_stop(a);
    a->saving=true;view_port_update(vp);
    furi_hal_gpio_init(&gpio_ext_pa7,GpioModeAnalog,GpioPullNo,GpioSpeedLow);
    furi_hal_power_insomnia_exit(); expansion_enable(expansion);furi_record_close(RECORD_EXPANSION);
    Record end={0};furi_message_queue_put(a->log_queue,&end,FuriWaitForever);furi_thread_join(a->writer);furi_thread_free(a->writer);furi_message_queue_free(a->log_queue);if(!save(a)){a->stats_failed=true;view_port_update(vp);furi_delay_ms(1200);}notification_message_block(notification,&sequence_display_backlight_enforce_auto);furi_record_close(RECORD_NOTIFICATION);gui_remove_view_port(g,vp);view_port_free(vp);furi_record_close(RECORD_GUI);furi_message_queue_free(a->input_queue);furi_mutex_free(a->rtc_lock);free(a);return 0;
}




