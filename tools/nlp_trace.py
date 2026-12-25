import argparse, bisect, binascii, json, pathlib, struct, subprocess, sys, time
from mailbox_io import read_json, write_json
from updater import Link, make_frame, stop_adaptive_session
from adaptive_link import configure, baseline, send, peer_request, RENEW
from rtc_time import rtc_state_request,rtc_mode,rtc_event_request
import serial
ROOT=pathlib.Path(__file__).resolve().parents[1]
def trace_request(s,l,observer,payload,retries=3):
    for _ in range(retries):
        send(s,0x60,observer,payload)
        for op,uid,p in l.listen(time.monotonic()+.6):
            if op==0xe0 and uid==observer and len(p)>=6:return p
    raise TimeoutError('No valid trace response')
def decode_edges(deltas,ticks):
    edges=[];t=0
    for d in deltas:t+=d;edges.append(t)
    def level(t):return 1-(bisect.bisect_right(edges,t)&1)
    out=[];starts=[];minstart=0
    for ix,t in enumerate(edges):
        if ix%2 or t<minstart:continue
        if level(t+.5*ticks)!=0 or level(t+9.5*ticks)!=1:continue
        val=sum(level(t+(1.5+i)*ticks)<<i for i in range(8))
        out.append(val);starts.append(t);minstart=t+9.7*ticks
        if len(out)==2 and not 12<=out[1]<=158:break
        if len(out)>=2 and len(out)==out[1]+4:break
    b=bytes(out)
    valid=len(b)>=16 and b[0]==0xd5 and len(b)==b[1]+4 and binascii.crc_hqx(b[1:-2],0xffff)==int.from_bytes(b[-2:],'little')
    return edges,b,starts,valid
def capture(s,l,observer,word):
    expected=make_frame(0x20,bytes(11),word)
    ack=trace_request(s,l,observer,b'\x01')
    if ack[0]!=0 or ack[1]!=5:raise RuntimeError('Arm rejected')
    time.sleep(.025);send(s,0x20,bytes(11),word);time.sleep(.18)
    status=trace_request(s,l,observer,b'\x00')
    if status[0] or status[1] not in (2,3) or not status[2]:raise RuntimeError('Capture empty or busy')
    count=status[2];ticks=int.from_bytes(status[4:6],'little');deltas=[]
    for start in range(0,count,16):
        page=trace_request(s,l,observer,bytes([2,start]))
        if page[0] or page[2]!=count or page[3]!=start or len(page)!=6+2*min(16,count-start):raise RuntimeError('Invalid trace page')
        deltas+=list(struct.unpack('<'+'H'*((len(page)-6)//2),page[6:]))
    edges,b,starts,valid=decode_edges(deltas,ticks)
    passed=valid and b==expected and status[1]==2
    result={'word':word.decode(),'ticks_per_bit':ticks,'count':count,'crc_ok':valid,'exact_match':passed}
    # Unexpected traffic may contain identities; preserve only the verified broadcast.
    if passed:result.update(deltas_ticks=deltas,edges_ticks=edges,frame_hex=b.hex(),byte_start_ticks=starts)
    return result
def main():
    p=argparse.ArgumentParser(description='Controlled digital D8 observation; requires active adaptive_link and one optional trace firmware node. Pauses autonomous peer tasks and restarts their counters.')
    p.add_argument('--port',required=True);p.add_argument('--observer',help='Observer UID (otherwise auto-detect)')
    p.add_argument('--output',default='build/nlp_trace.json');a=p.parse_args()
    state=read_json(ROOT/'build/adaptive_state.json')
    if state.get('status')!='active' or state.get('port','').upper()!=a.port.upper() or time.time()-(ROOT/'build/adaptive_state.json').stat().st_mtime>15:raise RuntimeError('Start adaptive controller first')
    nodes=[bytes.fromhex(u) for u in state['nodes']];gateway=nodes[0];remote=nodes[1:]
    if len(nodes)<2:raise RuntimeError('At least two nodes required')
    observations={'status':'running','captures':[],'note':'Peer tasks paused; counters restarted when restored. Trace uses 16MHz Timer1 ticks; no analog voltage measured.'}
    saved={};stopped=False;s=None;rtc_paused=False;rtc_gateway=False
    def save():write_json(pathlib.Path(a.output),observations)
    try:
        # Capture the peer configuration before changing anything.
        for u in nodes:
            data=json.loads(subprocess.check_output([sys.executable,str(ROOT/'tools/nlpctl.py'),'--uid',u.hex(),'peer-status'],text=True,timeout=45))
            if data.get('status')!=0:raise RuntimeError('Cannot read peer status')
            saved[u]=data
        stop_adaptive_session(a.port);stopped=True
        s=serial.Serial(a.port,250000,timeout=.025,write_timeout=2);l=Link(s);time.sleep(2)
        # Suppress the local RTC SYNC broadcasts for a quiet capture; never alter calendar.
        try:rs=rtc_state_request(l,gateway)
        except (TimeoutError,ValueError):rs=None
        if rs and rs['source']:
            rtc_gateway=True
            if rs['broadcast']:rtc_mode(l,gateway,2);rtc_paused=True
        elif rs:
            for u in remote:
                try:other=rtc_state_request(l,u)
                except (TimeoutError,ValueError):continue
                if other['source'] and other['broadcast']:raise RuntimeError('Active RTC source is remote; use its USB gateway for controlled quiet-bus capture')
        observations['rtc_broadcast_paused']=rtc_paused
        for u,past in saved.items():
            if past['active']:
                if peer_request(l,u,b'\x02')['status']!=0:raise RuntimeError('Could not pause peer')
        if not all(configure(s,l,gateway,remote,48000,500000)):raise RuntimeError('48k qualification failed')
        send(s,RENEW);time.sleep(.05)
        if a.observer:
            observer=bytes.fromhex(a.observer)
            if observer not in remote:raise ValueError('Observer must be a remote node')
            trace_request(s,l,observer,b'\x00')
        else:
            found=[]
            for u in remote:
                try:trace_request(s,l,u,b'\x00',retries=1);found.append(u)
                except TimeoutError:pass
            if len(found)!=1:raise RuntimeError('Need exactly one trace-enabled remote node; select --observer if multiple')
            observer=found[0]
        for word in (b'NLP BUS',b'HELLO',b'AI NODE'):
            send(s,RENEW);time.sleep(.05)
            try:
                result=capture(s,l,observer,word)
                if rtc_gateway and result.get('exact_match'):
                    crc=int.from_bytes(bytes.fromhex(result['frame_hex'])[-2:],'little');event=rtc_event_request(l,gateway)
                    result.update(source_frame_crc16=crc,source_rtc_event=event,trace_time_link_verified=event['token']==crc and event['kind']=='trace_tx_completion' and event['quality']==1)
                observations['captures'].append(result)
            except Exception as e:observations['captures'].append({'word':word.decode(),'error':str(e)})
            save()
        observations['status']='complete' if all(x.get('exact_match') for x in observations['captures']) else 'incomplete'
    except Exception as e:observations['status']='error';observations['error']=str(e)
    finally:
        if stopped:
            if s:
                if rtc_paused:
                    try:rtc_mode(l,gateway,3);observations['rtc_broadcast_restored']=True
                    except Exception as e:observations['rtc_restore_error']=str(e)
                try:baseline(s,l,wait=True)
                finally:s.close()
            try:
                with serial.Serial(a.port,250000,timeout=.05,write_timeout=2) as ser:
                    l=Link(ser);time.sleep(1)
                    for u,past in saved.items():
                        if past['active']:
                            r=peer_request(l,u,bytes([1])+bytes.fromhex(past['worker_uid'])+bytes([past['rate_kbit']])+struct.pack('<H',past['period_ms']))
                            if r.get('status')!=0 or not r.get('active'):raise RuntimeError('Peer restore failed')
                observations['restored_peers']=True
            except Exception as e:observations['restore_error']=str(e)
            creation=getattr(subprocess,'CREATE_NO_WINDOW',0)
            with (ROOT/'build/nlp_trace_reconnect.log').open('w') as f,(ROOT/'build/nlp_trace_reconnect.err').open('w') as err:
                proc=subprocess.Popen([sys.executable,'-u',str(ROOT/'tools/adaptive_link.py'),'--port',a.port,'--start-bus','48000'],cwd=ROOT,stdout=f,stderr=err,creationflags=creation)
            end=time.monotonic()+100
            while time.monotonic()<end:
                try:
                    current=read_json(ROOT/'build/adaptive_state.json')
                    if current['pid']==proc.pid and current['status']=='active':
                        observations['reconnected']=True;observations['usb_baud']=current['usb_baud'];observations['bus_baud']=current['bus_baud'];break
                except Exception:pass
                if proc.poll() is not None:break
                time.sleep(1)
            observations.setdefault('reconnected',False)
        save()
    print(json.dumps({k:v for k,v in observations.items() if k!='captures'},indent=2))
    print('Exact captures:',sum(x.get('exact_match',False) for x in observations['captures']), '/',len(observations['captures']))
    if observations['status']!='complete' or not observations.get('reconnected') or not observations.get('restored_peers') or observations.get('rtc_restore_error'):raise SystemExit(1)
if __name__=='__main__':main()
