#include <furi.h>
#include <furi_hal.h>
#include <gui/gui.h>
#include <expansion/expansion.h>
#include <storage/storage.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define RING_N 2048u
#define MASK (RING_N-1u)
#define LOG_N 64u
#define MAX_FRAME 162u
#define SYNC 0xD5
typedef struct { uint32_t t; uint8_t level; } Edge;
typedef struct { uint32_t ms,rate; uint8_t n; uint8_t b[MAX_FRAME]; } Record;
typedef struct {uint32_t sec, anchor, accepted, pairs, rejected; uint16_t ms, seq; int16_t temp_q; bool valid,temp_valid;} RtcData;
typedef struct {
    Edge ring[RING_N];
    volatile uint32_t head,tail,edges,dropped;
    volatile bool exit,reset,change,toggle_auto; volatile bool stats_page; bool armed,automatic,locked;
    uint32_t bytes,valid,bad,stop_error,ids;
    uint32_t bit,rate,last_rx,at,frame_time,min_edge;
    uint8_t selected,active,index,byte,level,used,need,lastop;
    uint8_t frame[MAX_FRAME],uids[16][11];
    FuriMessageQueue* log_queue; FuriThread* writer; char log_path[120]; volatile uint32_t logged,log_drop,log_error; uint32_t scan_at,last_good,scan_edges;
    RtcData rtc; FuriMutex* rtc_lock;
    uint8_t pending_source[11],accepted_source[11];
    uint16_t pending_seq; uint32_t pending_at;
    bool pending;
} App;
static const uint32_t rates[]={48000,36000,24000,12000};
static const uint32_t ticks[]={1332,1776,2668,5332};
static uint32_t cycles(void){return furi_hal_cortex_timer_get(0).start;}
static uint16_t crc16(const uint8_t* d,uint8_t n){
    uint16_t c=0xffff; while(n--){c^=(uint16_t)*d++<<8;
    for(uint8_t i=0;i<8;i++)c=(c&0x8000)?(uint16_t)((c<<1)^0x1021):(uint16_t)(c<<1);}return c;
}
static void edge_isr(void* ctx){
    App* a=ctx;uint32_t t=cycles();uint8_t l=furi_hal_gpio_read(&gpio_ext_pa7);
    uint32_t h=a->head; a->edges++;
    if(h-a->tail>=RING_N){a->dropped++;return;}
    a->ring[h&MASK]=(Edge){t,l}; __DMB(); a->head=h+1;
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
    char b[64];RtcData r=rtc_snapshot(a);uint32_t now=furi_get_tick(),age=now-r.accepted;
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
        canvas_set_font(c,FontSecondary);canvas_draw_str_aligned(c,64,44,AlignCenter,AlignBottom,a->armed?"Waiting for RTC":"Press OK to start");
        canvas_draw_str_aligned(c,64,54,AlignCenter,AlignBottom,"RTC TEMP: --.-- C");
    }
    canvas_draw_line(c,0,56,127,56);canvas_set_font(c,FontSecondary);
    snprintf(b,sizeof(b),"RX %luk  ID:%lu   DOWN",(unsigned long)(a->rate/1000u),(unsigned long)a->ids);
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
        Record r={.ms=furi_get_tick(),.rate=a->rate,.n=n};memcpy(r.b,a->frame,n);if(furi_message_queue_put(a->log_queue,&r,0)!=FuriStatusOk)a->log_drop++;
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
static void consume(App* a,Edge e){
    advance(a,e.t);
    if(!a->active && a->level && !e.level){
        a->active=1;a->index=0;a->byte=0;a->at=e.t+a->bit/2;
    }
    a->level=e.level;
}
static void draw(Canvas* c,void* ctx){
    App* a=ctx;char b[64];
    if(!a->stats_page){draw_rtc(c,a);return;}
    canvas_clear(c);canvas_set_font(c,FontPrimary);canvas_draw_str(c,1,10,"NLP-BUS  /  RX ONLY");
    canvas_draw_line(c,0,13,127,13);canvas_set_font(c,FontSecondary);
    snprintf(b,sizeof(b),"%lu %s | IDs:%lu",(unsigned long)a->rate,a->automatic?(a->locked?"AUTO":"SCAN"):"MAN",(unsigned long)a->ids);canvas_draw_str(c,2,24,b);
    snprintf(b,sizeof(b),"CRC OK:%lu  ERR:%lu",(unsigned long)a->valid,(unsigned long)a->bad);canvas_draw_str(c,2,34,b);
    snprintf(b,sizeof(b),"Bytes:%lu  OP:%02X",(unsigned long)a->bytes,a->lastop);canvas_draw_str(c,2,44,b);
    snprintf(b,sizeof(b),"Drop:%lu  Log:%lu",(unsigned long)a->dropped,(unsigned long)a->logged);canvas_draw_str(c,2,54,b);
    canvas_draw_str(c,2,63,a->armed ? "L/R rate UP auto DOWN RTC" : "OK start (passive)   BACK");
}
static void input(InputEvent* e,void* ctx){
    App* a=ctx;if(e->type!=InputTypeShort)return;
    if(e->key==InputKeyBack)a->exit=true;
    if(e->key==InputKeyDown){a->stats_page=!a->stats_page;}
    if(e->key==InputKeyOk){a->reset=true;}
    if(e->key==InputKeyUp){a->toggle_auto=true;}
    if(e->key==InputKeyLeft||e->key==InputKeyRight){
        a->selected=(a->selected+(e->key==InputKeyRight?1:3))%4;a->automatic=false;a->change=true;
    }
}
static void reset_decoder(App* a){
    furi_hal_gpio_disable_int_callback(&gpio_ext_pa7);
    a->head=a->tail=a->edges=a->dropped=0;
    a->bytes=a->valid=a->bad=a->stop_error=a->ids=0;a->scan_at=a->last_good=furi_get_tick();a->scan_edges=0;
    a->lastop=a->active=a->used=0;a->pending=false;
    a->bit=ticks[a->selected];a->rate=rates[a->selected];
    a->level=furi_hal_gpio_read(&gpio_ext_pa7);
    furi_hal_gpio_enable_int_callback(&gpio_ext_pa7);
}
static void stage(const char* msg){
    Storage* st=furi_record_open(RECORD_STORAGE);
    storage_common_mkdir(st,"/ext/apps_data/nlp_bus_analyzer");
    File* f=storage_file_alloc(st);
    if(storage_file_open(f,"/ext/apps_data/nlp_bus_analyzer/stage.txt",FSAM_WRITE,FSOM_OPEN_APPEND)){
        storage_file_write(f,msg,strlen(msg));storage_file_write(f,"\n",1);storage_file_close(f);
    }
    storage_file_free(f);furi_record_close(RECORD_STORAGE);
}
static int32_t logger(void* ctx){
    App* a=ctx;Storage* st=furi_record_open(RECORD_STORAGE);File* f=storage_file_alloc(st);
    bool open=storage_file_open(f,a->log_path,FSAM_WRITE,FSOM_CREATE_NEW);
    const char* hdr="device_tick_ms,rate_bps,length,frame_hex\n";
    if(open){if(storage_file_write(f,hdr,strlen(hdr))!=strlen(hdr))a->log_error++;}
    else a->log_error++;
    Record r;char line[2*MAX_FRAME+60];
    while(furi_message_queue_get(a->log_queue,&r,FuriWaitForever)==FuriStatusOk){
        if(!r.n)break;
        if(!open){a->log_error++;continue;}
        int n=snprintf(line,sizeof(line),"%lu,%lu,%u,",(unsigned long)r.ms,(unsigned long)r.rate,r.n);
        for(uint8_t j=0;j<r.n;j++)n+=snprintf(line+n,sizeof(line)-n,"%02X",r.b[j]);
        line[n++]='\n';
        if(storage_file_write(f,line,n)==(size_t)n)a->logged++;else a->log_error++;
        if((a->logged&63u)==0u)storage_file_sync(f);
    }
    if(open){storage_file_sync(f);storage_file_close(f);}
    storage_file_free(f);furi_record_close(RECORD_STORAGE);return 0;
}
static void save(App* a){
    Storage* st=furi_record_open(RECORD_STORAGE);
    File* f=storage_file_alloc(st);char b[220];
    if(storage_file_open(f,"/ext/apps_data/nlp_bus_analyzer/stats.txt",FSAM_WRITE,FSOM_CREATE_ALWAYS)){
        int n=snprintf(b,sizeof(b),"rate=%lu edges=%lu bytes=%lu valid=%lu crc_error=%lu\n",(unsigned long)a->rate,(unsigned long)a->edges,(unsigned long)a->bytes,(unsigned long)a->valid,(unsigned long)a->bad);
        storage_file_write(f,b,n);
        n=snprintf(b,sizeof(b),"stop_error=%lu dropped=%lu ids=%lu logged=%lu log_drop=%lu log_error=%lu\n",(unsigned long)a->stop_error,(unsigned long)a->dropped,(unsigned long)a->ids,(unsigned long)a->logged,(unsigned long)a->log_drop,(unsigned long)a->log_error);storage_file_write(f,b,n);
        RtcData r=rtc_snapshot(a);n=snprintf(b,sizeof(b),"rtc_pairs=%lu rtc_rejected=%lu rtc_sec2000=%lu rtc_ms=%u rtc_temp_q4=%d rtc_temp_valid=%u rtc_age_ms=%lu\n",(unsigned long)r.pairs,(unsigned long)r.rejected,(unsigned long)r.sec,r.ms,r.temp_q,r.temp_valid,(unsigned long)(furi_get_tick()-r.accepted));storage_file_write(f,b,n);
        n=snprintf(b,sizeof(b),"log=%s\n",a->log_path);storage_file_write(f,b,n);storage_file_close(f);
    }
    storage_file_free(f);furi_record_close(RECORD_STORAGE);
}
int32_t nlp_bus_analyzer_app(void* arg){
    UNUSED(arg); App* a=calloc(1,sizeof(App)); if(!a)return -1;
    a->selected=3;a->automatic=true;a->rate=rates[3];a->bit=ticks[3];a->rtc_lock=furi_mutex_alloc(FuriMutexTypeNormal);
    stage("v1.3 entry");
    Expansion* expansion=furi_record_open(RECORD_EXPANSION);
    expansion_disable(expansion);
    stage("expansion disabled");
    furi_hal_power_insomnia_enter();
    stage("insomnia");
    furi_hal_gpio_init(&gpio_ext_pa7,GpioModeInput,GpioPullNo,GpioSpeedLow);
    a->level=furi_hal_gpio_read(&gpio_ext_pa7);
    stage("input initialized");
    Gui* g=furi_record_open(RECORD_GUI);ViewPort* vp=view_port_alloc();
    view_port_draw_callback_set(vp,draw,a);view_port_input_callback_set(vp,input,a);
    gui_add_view_port(g,vp,GuiLayerFullscreen);
    stage("GUI ready");
    a->log_queue=furi_message_queue_alloc(LOG_N,sizeof(Record));
    DateTime dt;furi_hal_rtc_get_datetime(&dt);
    snprintf(a->log_path,sizeof(a->log_path),"/ext/apps_data/nlp_bus_analyzer/rx_%04u%02u%02u_%02u%02u%02u_%lu.csv",dt.year,dt.month,dt.day,dt.hour,dt.minute,dt.second,(unsigned long)furi_get_tick());
    a->writer=furi_thread_alloc_ex("NLPLog",4096,logger,a);
    furi_thread_set_priority(a->writer,FuriThreadPriorityLow);
    furi_thread_start(a->writer);
    uint32_t last=0,seen_drop=0;
    while(!a->exit){
        if(!a->armed){
            if(a->reset){
                a->reset=false;stage("arming");
                furi_hal_gpio_init(&gpio_ext_pa7,GpioModeInterruptRiseFall,GpioPullNo,GpioSpeedVeryHigh);
                stage("interrupt mode");
                a->level=furi_hal_gpio_read(&gpio_ext_pa7);
                furi_hal_gpio_add_int_callback(&gpio_ext_pa7,edge_isr,a);
                a->armed=true;a->scan_at=a->last_good=furi_get_tick();
            }
            if(!a->armed){
                a->rate=rates[a->selected];a->bit=ticks[a->selected];
                view_port_update(vp);furi_delay_ms(100);continue;
            }
        }
        if(a->toggle_auto){a->toggle_auto=false;a->automatic=true;a->locked=false;a->change=true;}
        if(a->change||a->reset){a->change=a->reset=false;a->locked=false;reset_decoder(a);seen_drop=0;}
        if(a->dropped!=seen_drop){
            furi_hal_gpio_disable_int_callback(&gpio_ext_pa7);a->tail=a->head;seen_drop=a->dropped;
            a->active=a->used=0;a->level=furi_hal_gpio_read(&gpio_ext_pa7);
            furi_hal_gpio_enable_int_callback(&gpio_ext_pa7);
        }
        uint32_t now=cycles();uint32_t head=a->head;
        while(a->tail!=head){__DMB();Edge e=a->ring[a->tail&MASK];a->tail++;consume(a,e);}
        if(a->tail==a->head)advance(a,now);
        uint32_t ms=furi_get_tick();
        if(a->automatic){
            if(a->valid>=2)a->locked=true;
            if((!a->locked && ms-a->scan_at>=2500u && ms-a->last_good>=2500u && a->edges>10 && a->valid<2) || (a->locked && ms-a->last_good>=5000u && a->edges-a->scan_edges>100u)){
                a->locked=false;
                a->selected=(a->selected+1)%4;reset_decoder(a);seen_drop=0;
            }
        }
        if(ms-last>=200){last=ms;view_port_update(vp);}
        furi_delay_ms(1);
    }
    if(a->armed){furi_hal_gpio_disable_int_callback(&gpio_ext_pa7);furi_hal_gpio_remove_int_callback(&gpio_ext_pa7);}
    furi_hal_gpio_init(&gpio_ext_pa7,GpioModeAnalog,GpioPullNo,GpioSpeedLow);
    furi_hal_power_insomnia_exit(); expansion_enable(expansion);furi_record_close(RECORD_EXPANSION);
    Record end={0};furi_message_queue_put(a->log_queue,&end,FuriWaitForever);furi_thread_join(a->writer);furi_thread_free(a->writer);furi_message_queue_free(a->log_queue);save(a);gui_remove_view_port(g,vp);view_port_free(vp);furi_record_close(RECORD_GUI);furi_mutex_free(a->rtc_lock);free(a);return 0;
}




