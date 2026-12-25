"""Optional telemetry wrapper, retains the measured adaptive-link policy.
Logs packet attempts with current cached clock features, plus periodic shared bus events.
No firmware/calendar writes, no policy changes, no device UIDs in public telemetry files.
"""
import argparse,datetime as dt,json,pathlib,struct,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1];B=ROOT/'build';sys.path.insert(0,str(ROOT/'tools'))
import adaptive_link as a
from rtc_time import request as req,parse_state as state,parse_event as event
U={}  # Session aliases assigned from discovered gateway/remotes, never export UIDs.
active_uids=[]
orig_service=a.service_requests;orig_echo=a.echo;orig_configure=a.configure
phase="qualification";actual_bus=None;actual_usb=None
started=time.monotonic();next_clock=started;next_event=started;event_seq=0;token0=int(time.time()*100)&65535
cached={};last_payload={};last_start={};packet_id=0
clock_file=event_file=packet_file=counter_file=None
COUNTERS=('queue_forward_drop','queue_reply_drop','queue_peer_drop','queue_other_drop','tx_exhausted','bus_crc_bad','phy_collisions','rx_stop_error','rx_ring_overflow','queue_deferred','peer_cached_deferred','queue_third_deferred')
def parse_link_counters(raw):
    if len(raw) not in (18,20,22,24):raise ValueError('Invalid link counter response length')
    return dict(zip(COUNTERS,struct.unpack('<'+'H'*(len(raw)//2),raw)))
def safe_error(ex):
    text=str(ex)
    for uid,name in U.items():text=text.replace(uid.hex(),name).replace(uid.hex().upper(),name)
    return text
def sample_diag(link,allowed,reason):
    data={}
    for uid in allowed:
        try:
            raw,retries,rtt=req(link,uid,0x6b,timeout=.25,retries=2)
            data[U.get(uid,'Unknown')]=parse_link_counters(raw)
            data[U.get(uid,'Unknown')]['query_retries']=retries
        except Exception as ex:data[U.get(uid,'Unknown')]={'error':safe_error(ex)}
    log(counter_file,dict(host_utc=dt.datetime.now(dt.timezone.utc).isoformat(),elapsed_s=round(time.monotonic()-started,6),reason=reason,nodes=data))

def log(f,x):
    try:f.write(json.dumps(x,separators=(',',':'))+'\n')
    except OSError as ex:print('RTC telemetry write error:',ex,flush=True)
def sample(link,allowed):
    global next_clock,next_event,event_seq
    orig_service(link,allowed)
    t=time.monotonic()
    if t<next_clock:return
    next_clock=t+15
    states={}
    for uid in allowed:
        name=U.get(uid,'Unknown')
        try:
            raw,retries,rtt=req(link,uid,0x65,timeout=.25,retries=2);s=state(raw);at=time.monotonic();prior=cached.get(uid);s['clock_query_retries']=retries;s['clock_query_rtt_ms']=round(rtt,3)
            if prior:
                previous_at,previous=prior;s['sample_interval_host_ms']=round((at-previous_at)*1000,3);s['seq_delta_mod']=(s['seq']-previous['seq'])&65535;s['local_delta_ms']=(s['local_ms']-previous['local_ms'])&0xffffffff;s['rtc_read_ok_delta_mod']=(s['rtc_read_ok']-previous['rtc_read_ok'])&65535;s['rtc_read_fail_delta_mod']=(s['rtc_read_fail']-previous['rtc_read_fail'])&65535
                if s['quality'] and previous['quality']:
                    s['logical_utc_delta_ms']=(s['epoch2000_s']-previous['epoch2000_s'])*1000+s['ms']-previous['ms'];s['logical_minus_local_delta_ms']=s['logical_utc_delta_ms']-s['local_delta_ms']
            cached[uid]=(at,s);states[name]=s
        except Exception as ex:states[name]={'error':safe_error(ex)}
    log(clock_file,dict(elapsed_s=round(time.monotonic()-started,6),host_utc=dt.datetime.now(dt.timezone.utc).isoformat(),nodes=states,missing_nodes=sum('error' in x for x in states.values()),invalid_nodes=sum(x.get('quality')==0 for x in states.values()),reacquiring_nodes=sum(x.get('quality')==4 for x in states.values()),holdover_nodes=sum(x.get('quality')==3 for x in states.values())))
    if t>=next_event and allowed:
        next_event=t+60;sender=allowed[event_seq%len(allowed)];tok=(token0+event_seq)&65535;event_seq+=1;host_before=dt.datetime.now(dt.timezone.utc).isoformat();a.send(link.serial,0x66,sender,struct.pack('<H',tok));time.sleep(.16);ev={}
        for uid in allowed:
            name=U.get(uid,'Unknown')
            try:x=event(req(link,uid,0x68,timeout=.25,retries=2)[0]);ev[name]=x if x['valid'] and x['token']==tok else {'missing':True,'latest_token':x['token']}
            except Exception as ex:ev[name]={'missing':True,'error':safe_error(ex)}
        host_after=dt.datetime.now(dt.timezone.utc).isoformat();times=[x['epoch2000_s']*1000+x['ms'] for x in ev.values() if x.get('quality')]
        lcd={}
        for uid in allowed:
            try:
                p=req(link,uid,0x6a,timeout=.25,retries=2)[0];screen,q,valid,temp,dst=struct.unpack('<BBBhB',p[:6]);assert len(p)==38;lcd[U[uid]]={'rtc_screen':bool(screen),'quality':q,'temperature_valid':bool(valid),'temperature_q4':temp,'timezone':'EEST' if dst else 'EET','lines':[p[6:22].decode('ascii'),p[22:38].decode('ascii')]}
            except Exception as ex:lcd[U[uid]]={'error':safe_error(ex)}
        stack={}
        for uid in allowed:
            try:stack[U.get(uid,'Unknown')]=dict(zip(('static_ram','current_gap','untouched_watermark'),struct.unpack('<HHH',req(link,uid,0x69,timeout=.25,retries=2)[0])))
            except Exception as ex:stack[U.get(uid,'Unknown')]={'error':safe_error(ex)}
        log(event_file,dict(elapsed_s=round(time.monotonic()-started,6),token=tok,sender=U.get(sender,'Unknown'),nodes=ev,software_spread_ms=max(times)-min(times) if len(times)==len(allowed) else None,locked_spread_ms=max(times)-min(times) if len(times)==len(allowed) and all(v.get('quality') in (1,2) for v in ev.values()) else None,stack=stack,lcd_buffers=lcd,host_before_event_utc=host_before,host_after_event_utc=host_after))
        sample_diag(link,allowed,'periodic')
        if any(isinstance(v.get('untouched_watermark'),int) and v['untouched_watermark']<200 for v in stack.values()):
            print('Measured stack watermark <200 B; cooperative safety stop',flush=True);a.STOP.write_text('RTC candidate stack watermark safety stop',encoding='utf-8')
def measured_echo(link,uid,payload,timeout):
    global packet_id
    t=time.monotonic();host_before=dt.datetime.now(dt.timezone.utc).isoformat();prior=last_payload.get(uid);previous=last_start.get(uid);sample=cached.get(uid);features={}
    if prior and prior[0]==payload:pid,attempt=prior[1],prior[2]+1
    else:packet_id+=1;pid,attempt=packet_id,1;last_start[uid]=t
    if sample:
        at,s=sample;features={'feature_age_host_ms':round((t-at)*1000,3),'quality':s['quality'],'sync_age_ms':s['sync_age_ms'],'remote_monotonic_ms':s['local_ms'],'rtc_seconds':s['epoch2000_s'],'rtc_ms':s['ms'],'rtc_utc':s['utc'],'temperature_q4':s.get('temperature_q4'),'temperature_valid':s.get('temperature_valid'),'temperature_age_ms':s.get('temperature_report_age_ms'),'confidence':s.get('confidence'),'receiver_residual_ms':s.get('receiver_residual_ms')}
    result=orig_echo(link,uid,payload,timeout);last_payload[uid]=(payload,pid,attempt)
    log(packet_file,dict(packet_id=pid,attempt=attempt,target=U.get(uid,'Unknown'),elapsed_s=round(t-started,6),host_before_utc=host_before,host_after_utc=dt.datetime.now(dt.timezone.utc).isoformat(),controller_phase=phase,bus_baud=actual_bus,usb_baud=actual_usb,previous_packet_interval_ms=round((t-previous)*1000,3) if previous is not None and attempt==1 else None,ok=bool(result),latency_ms=round((time.monotonic()-t)*1000,3),payload_bytes=len(payload),**features))
    if phase=='operational' and not result and attempt==3:sample_diag(link,active_uids,'third_attempt_failed')
    return result
def measured_configure(s,l,gateway,remote,bus_baud,usb_baud):
    global phase,actual_bus,actual_usb
    phase='qualification';actual_bus=bus_baud;actual_usb=usb_baud
    active_uids[:]=[gateway,*remote]
    if gateway not in U and 'Gateway' not in U.values():U[gateway]='Gateway'
    for uid in active_uids:
        if uid not in U:
            i=2
            while f'Node{i}' in U.values():i+=1
            U[uid]=f'Node{i}'
    outcome=orig_configure(s,l,gateway,remote,bus_baud,usb_baud)
    if all(outcome):phase='operational'
    return outcome
if __name__=='__main__':
    p=argparse.ArgumentParser(add_help=False);p.add_argument('--output-prefix',type=pathlib.Path,default=B/('rtc_monitor_'+time.strftime('%Y%m%d_%H%M%S')));opts,remaining=p.parse_known_args();sys.argv=[sys.argv[0],*remaining]
    prefix=opts.output_prefix.resolve();paths=[prefix.with_name(prefix.name+suffix) for suffix in ('.clocks.jsonl','.events.jsonl','.packets.jsonl','.counters.jsonl')]
    if not prefix.parent.is_dir():raise RuntimeError('Output directory must already exist')
    if any(x.exists() for x in paths):raise RuntimeError('Telemetry output already exists; choose a different prefix')
    clock_file,event_file,packet_file,counter_file=[x.open('x',encoding='utf-8',buffering=1) for x in paths]
    print('RTC monitor output:',*[str(x) for x in paths],flush=True)
    a.service_requests=sample;a.echo=measured_echo;a.configure=measured_configure
    try:a.main()
    finally:clock_file.close();event_file.close();packet_file.close();counter_file.close()
