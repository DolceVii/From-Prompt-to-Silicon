"""Host-side RTC protocol helpers for tested refined firmware (UTC wire format).
Quality 0 invalid, 1 valid RTC source, 2 synchronized, 3 holdover, 4 reacquiring.
Only explicit local-gateway initialization may write DS3231 calendar.
"""
import datetime as dt,struct,time
from updater import make_frame
UTC=dt.timezone.utc
EPOCH=dt.datetime(2000,1,1,tzinfo=UTC)
END_2099=int((dt.datetime(2100,1,1,tzinfo=UTC)-EPOCH).total_seconds())
QUALITY={0:'invalid',1:'rtc_source',2:'synchronized',3:'holdover',4:'reacquiring'}

def request(link,uid,opcode,payload=b'',*,timeout=.5,retries=3):
    start=time.monotonic()
    for i in range(retries):
        link.serial.write(make_frame(opcode,uid,payload));link.serial.flush()
        for op,src,data in link.listen(time.monotonic()+timeout):
            if op==(opcode|0x80) and src==uid:return data,i,round((time.monotonic()-start)*1000,3)
    raise TimeoutError(f'RTC opcode {opcode:#x}: no verified response')

def utc_text(q,seconds,millisecond):
    if q not in QUALITY or not 0<=millisecond<1000:raise ValueError('Invalid RTC time fields')
    if not q:return None
    if not 0<=seconds<END_2099:raise ValueError('RTC UTC outside 2000..2099')
    return (EPOCH+dt.timedelta(seconds=seconds,milliseconds=millisecond)).isoformat()

def parse_state(raw):
    if len(raw)!=44:raise ValueError('Invalid refined RTC state length')
    q,source,bcast,source_valid,local,sec,ms,age,seq,have,io,rtcsec,ok,fail=struct.unpack('<4BIIHIHBBIHH',raw[:30])
    detected,probe,confidence,phase,resid,temp,valid,report_age=struct.unpack('<BBBhhhBI',raw[30:])
    if any(v not in (0,1) for v in (source,bcast,source_valid,have,detected,probe,valid)) or confidence>2:raise ValueError('Invalid RTC state flags')
    if valid and not -160<=temp<=340:raise ValueError('Invalid RTC temperature')
    return dict(status=0,quality=q,quality_name=QUALITY.get(q,'unknown'),source=bool(source),broadcast=bool(bcast),source_valid=bool(source_valid),local_ms=local,epoch2000_s=sec,ms=ms,utc=utc_text(q,sec,ms),sync_age_ms=age,seq=seq,have_sample=bool(have),io_result=io,rtc_seconds=rtcsec,rtc_read_ok=ok,rtc_read_fail=fail,rtc_detected=bool(detected),auto_probe_done=bool(probe),confidence=confidence,source_phase_error_ms=phase,receiver_residual_ms=resid,temperature_q4=temp,temperature_c=temp/4 if valid else None,temperature_valid=bool(valid),temperature_report_age_ms=report_age)

def parse_lcd_buffer(raw):
    if len(raw)!=38:raise ValueError('Invalid LCD buffer length')
    screen,q,valid,temp,dst=struct.unpack('<BBBhB',raw[:6])
    if q not in QUALITY or any(v not in (0,1) for v in (screen,valid,dst)):raise ValueError('Invalid LCD RTC flags')
    if any(v<32 or v>126 for v in raw[6:]):raise ValueError('Nonprintable LCD buffer')
    return dict(status=0,rtc_screen=bool(screen),quality=q,quality_name=QUALITY[q],temperature_q4=temp,temperature_valid=bool(valid and screen),temperature_c=temp/4 if valid and screen else None,timezone=('EEST' if dst else 'EET') if q and screen else None,lines=[raw[6:22].decode('ascii'),raw[22:38].decode('ascii')])

def parse_stack(raw):
    if len(raw)!=6:raise ValueError('Invalid stack measurement length')
    static,current,untouched=struct.unpack('<HHH',raw)
    if static>2048 or current>2048-static or untouched>2048-static:raise ValueError('Invalid stack measurement range')
    return dict(status=0,static_ram=static,current_gap=current,untouched_watermark=untouched,approximate=True)

def parse_event(raw):
    if len(raw)!=15:raise ValueError('Invalid RTC event length')
    valid,q,kind,tok,local,sec,ms=struct.unpack('<BBBHIIH',raw)
    if valid not in (0,1) or kind>3:raise ValueError('Invalid RTC event flags')
    return dict(status=0,valid=bool(valid),quality=q,quality_name=QUALITY.get(q,'unknown'),kind={0:'none',1:'tx_completion',2:'rx_processing',3:'trace_tx_completion'}[kind],token=tok,local_ms=local,epoch2000_s=sec,ms=ms,utc=utc_text(q,sec,ms))

def bcd(x):return ((x//10)<<4)|(x%10)
def debcd(x):
    if (x&15)>9 or (x>>4)>9:raise ValueError('Invalid RTC BCD')
    return (x>>4)*10+(x&15)

def parse_diag(raw):
    if len(raw)!=30:raise ValueError('Invalid RTC diagnostic length')
    cmd,state,reason,token,start,end,count,stage=struct.unpack('<BBBHHHBB',raw[:11]);r=raw[11:]
    result=dict(command_status=cmd,state=state,reason=reason,token=token,transaction_ms=(end-start)&65535,read_bytes=count,stage=stage)
    if state==2 and stage==0 and count==19:
        result.update(raw_hex=r.hex(),osf=bool(r[15]&0x80),control=r[14],register_status=r[15],temperature_q4=int.from_bytes(r[17:18],'big',signed=True)*4+(r[18]>>6))
        try:
            if r[2]&0x40 or r[5]&0x80:raise ValueError('Unsupported 12-hour or century flag')
            value=dt.datetime(2000+debcd(r[6]),debcd(r[5]&31),debcd(r[4]&63),debcd(r[2]&63),debcd(r[1]&127),debcd(r[0]&127),tzinfo=UTC);result['utc_calendar']=value.isoformat()
        except ValueError:result['utc_calendar']=None
    return result

def parse_recovery(raw):
    if len(raw)!=10:raise ValueError('Invalid RTC recovery diagnostic length')
    attempts,idle,failed,result,before,after,pulses=struct.unpack('<HHHBBBB',raw)
    if result>4 or before>7 or after>3 or pulses>9 or (idle+failed)&65535!=attempts:
        raise ValueError('Invalid RTC recovery fields')
    if result==0 and (attempts or idle or failed or before or after or pulses):raise ValueError('Invalid initial RTC recovery diagnostic')
    return dict(status=0,attempts=attempts,bus_idle=idle,failed=failed,last_result=result,last_result_name={0:'never',1:'lines_released',2:'scl_low',3:'sda_low',4:'stop_not_released'}[result],before_sda_high=bool(before&1),before_scl_high=bool(before&2),before_stop_pending=bool(before&4),after_sda_high=bool(after&1),after_scl_high=bool(after&2),pulses=pulses)

def rtc_recovery_request(link,uid):return parse_recovery(request(link,uid,0x6d)[0])
def rtc_state_request(link,uid):return parse_state(request(link,uid,0x65)[0])
def rtc_buffer_request(link,uid):return parse_lcd_buffer(request(link,uid,0x6a)[0])
def rtc_stack_request(link,uid):return parse_stack(request(link,uid,0x69)[0])
def rtc_event_request(link,uid):return parse_event(request(link,uid,0x68)[0])
def rtc_mode(link,uid,mode):
    if mode not in (0,1,2,3):raise ValueError('Invalid source mode')
    x=parse_diag(request(link,uid,0x61,bytes([3,mode]),retries=1)[0])
    if x['command_status']:raise RuntimeError('RTC mode request rejected')
    return x

def wait_diag(link,uid,payload,token):
    # Never retransmit a set command: ambiguous ACK is handled as an error.
    x=parse_diag(request(link,uid,0x61,payload,retries=1)[0]);deadline=time.monotonic()+1.5
    while (x['state']==1 or x['stage']) and time.monotonic()<deadline:
        time.sleep(.025);x=parse_diag(request(link,uid,0x61,b'\0')[0])
    if x['command_status'] or x['token']!=token or x['state']!=2 or x['stage'] or x['read_bytes']!=19:raise RuntimeError('RTC diagnostic transaction failed; do not repeat an ambiguous calendar write automatically')
    return x

def utc_calendar_bytes(t):
    if t.tzinfo is None:raise ValueError('Timezone-aware UTC required')
    t=t.astimezone(UTC)
    if not 2000<=t.year<=2099:raise ValueError('RTC supported range 2000..2099')
    return bytes(bcd(x) for x in (t.second,t.minute,t.hour,t.isoweekday(),t.day,t.month,t.year-2000))

def rtc_init_now(link,uid):
    """Explicit one-shot initializer. Caller must verify uid is the local USB gateway."""
    before_state=rtc_state_request(link,uid)
    if not before_state['rtc_detected']:raise RuntimeError('No valid DS3231-like device detected at boot; diagnose before writing')
    write_started=False
    try:
        rtc_mode(link,uid,0);time.sleep(.03)
        tok=int(time.time()*100)&65535;pre=wait_diag(link,uid,b'\x01'+struct.pack('<H',tok),tok)
        target=int(time.time())+1;delay=target-time.time()-.003
        if delay>0:time.sleep(delay)
        while time.time()<target:pass
        before=dt.datetime.now(UTC);t=dt.datetime.fromtimestamp(target,UTC);tok=(tok+1)&65535
        write_started=True;post=wait_diag(link,uid,b'\x02'+struct.pack('<H',tok)+utc_calendar_bytes(t),tok);after=dt.datetime.now(UTC)
        if post.get('osf') or post.get('utc_calendar') is None or post['control']!=pre['control'] or post['register_status']&8!=pre['register_status']&8 or post['register_status']&pre['register_status']&3!=pre['register_status']&3:raise RuntimeError('RTC readback/control/status verification failed')
        got=dt.datetime.fromisoformat(post['utc_calendar'])
        if got not in (t,t+dt.timedelta(seconds=1)):raise RuntimeError('RTC readback calendar mismatch')
        return dict(status=0,requested_utc=t.isoformat(),host_before_write_utc=before.isoformat(),host_after_readback_utc=after.isoformat(),host_before_after_boundary_ms=round((before-t).total_seconds()*1000,3),write_readback_bracket_ms=round((after-before).total_seconds()*1000,3),before=pre,verified=post,note='Host bracket only; not an independent absolute timing measurement. Source acquires valid RTC rollover automatically.')
    except Exception:
        # If no write was attempted, restore previous valid source mode. If write may
        # have happened, return failure and inspect readback before another explicit write.
        if not write_started and before_state['source']:
            try:
                rtc_mode(link,uid,1)
                if not before_state['broadcast']:rtc_mode(link,uid,2)
            except Exception:pass
        raise
