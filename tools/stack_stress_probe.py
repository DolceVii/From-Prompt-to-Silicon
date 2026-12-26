
"""Matched stress/trace screening on real existing hardware. No calendar write or service pause. Output is local evidence; unqualified raw captures may contain node identities and must not be published."""
from pathlib import Path
import sys,time,struct,subprocess,json,random,binascii,hashlib,argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import serial
from updater import Link,make_frame,stop_adaptive_session
from adaptive_link import configure,baseline,send,RENEW,peer_request,gpio_request,lcd_request,describe_request,ml_request
from rtc_time import rtc_state_request,rtc_stack_request
from queue_diagnostics import queue_diag_request
from nlp_trace import trace_request,capture
from nlp_packet_trace import packet_request,packet_status,read_packet
from speed_probe import echo
from mailbox_io import read_json,write_json
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',required=True);parser.add_argument('--revision',type=int,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();rev=args.revision;P=args.output;P.parent.mkdir(parents=True,exist_ok=True)
meta={i:read_json(ROOT/f'private/node{i}/installed.json') for i in (1,2,3)}
uid={i:bytes.fromhex(m['uid']) for i,m in meta.items()}
assert all(m['app_version']==rev for m in meta.values())
def clean(t):
 for i,u in uid.items():t=t.replace(u.hex(),f'Node{i}').replace(u.hex().upper(),f'Node{i}')
 return t
R={'revision':rev,'scope':'Same 3 physical nodes, active RTC, peer and LED/LCD, no calendar writes or pause. Alternating full decoded and raw captures; sequential mixed max frames; three full-edge buffer cap trials, then recovery.','status':'running','blocks':[],'snapshots':[],'captures':[],'full_edge_cap':[]}
def save():write_json(P,R)
def snap(l,label):
 rows=[]
 for n,u in uid.items():
  g=gpio_request(l,u,0,0);p=peer_request(l,u,b'\0');r=rtc_state_request(l,u);lcd=lcd_request(l,u,b'\0');st=rtc_stack_request(l,u)
  rows.append({'node':n,'stack':st['untouched_watermark'],'static':st['static_ram'],'rtc_quality':r['quality'],'peer_active':p['active'],'peer_completed':p['completed'],'gpio_mode':g['mode'],'lcd_kind':lcd['kind'],'lcd_ready':lcd.get('ready'),'queue':{k:v for k,v in queue_diag_request(l,u).items() if k!='uid'}})
  if rows[-1]['stack']<200:raise RuntimeError('Watermark below 200 B, Node'+str(n))
  assert g['mode']==2 and p['active'] and r['quality']==(1 if n==1 else 2)
 R['snapshots'].append({'label':label,'rows':rows});save()
def renew(s):send(s,RENEW);time.sleep(.07)
def packet(s,l,num):
 payload=bytes((i*37+num*13)&255 for i in range(146));expected=make_frame(0x20,bytes(11),payload)
 h=packet_status(packet_request(s,l,uid[3],b'\1\x20'))
 if h['status']!=0 or h['state']!=1:raise RuntimeError('Packet arm rejected')
 # Raw arm while decoded ARMED must fail, not overwrite the shared buffer.
 rejected=trace_request(s,l,uid[3],b'\1')[0]!=0
 assert rejected
 send(s,0x20,bytes(11),payload);time.sleep(.12)
 h,raw=read_packet(s,l,uid[3]);matched=bool(h.get('host_crc_ok') and raw==expected and h['state']==2)
 x={'kind':'decoded','number':num,'matched':matched,'count':h['count'],'crc_ok':h.get('host_crc_ok',False),'cross_arm_rejected':rejected}
 if matched:x['frame_hex']=raw.hex();x['sha256']=hashlib.sha256(raw).hexdigest()
 return x
stopped=False;s=None
try:
 st=read_json(ROOT/'build/adaptive_state.json');assert st['status']=='active' and len(st['nodes'])==3 and st['port'].upper()==args.port.upper()
 stop_adaptive_session(args.port);stopped=True;s=serial.Serial(args.port,250000,timeout=.025,write_timeout=2);l=Link(s);time.sleep(2)
 found=l.discover(4);assert all(found.get(u.hex())=='application' for u in uid.values())
 snap(l,'baseline')
 assert all(configure(s,l,uid[1],[uid[2],uid[3]],48000,500000,found=found))
 rng=random.Random(9009)
 for block in range(4):
  renew(s);ok=0;recover=0;lat=[];sent=18
  for i in range(sent):
   u=uid[1+i%3];payload=rng.randbytes((16,48,146)[(i//3)%3]);t=time.monotonic();passed=echo(l,u,payload,.35)
   if not passed:
    for _ in range(2):
     time.sleep(.025);passed=echo(l,u,payload,.4)
     if passed:recover+=1;break
   ok+=passed;lat.append(round((time.monotonic()-t)*1000,3))
   if not passed:
    R['blocks'].append({'block':block,'sent':i+1,'ok':ok,'recovered':recover,'rtt_ms':lat});save();raise RuntimeError('Unexpected terminal echo failure in mixed block')
  R['blocks'].append({'block':block,'sent':sent,'ok':ok,'recovered':recover,'rtt_ms':lat})
  # Each capture is attempted once so partial captures are not hidden.
  renew(s)
  try:x=packet(s,l,block)
  except Exception as e:x={'kind':'decoded','number':block,'matched':False,'error':clean(str(e))}
  R['captures'].append(x);save()
  # Ensure an armed but empty packet request is explicitly cancelled after failed attempts.
  try:packet_request(s,l,uid[3],b'\3')
  except Exception:pass
  renew(s)
  try:
   x=capture(s,l,uid[3],(b'STACK',b'BUFFER',b'FRAME',b'LIMIT')[block]);x['kind']='raw';x['number']=block;x['matched']=x['exact_match']
  except Exception as e:x={'kind':'raw','number':block,'matched':False,'error':clean(str(e))}
  R['captures'].append(x);save()
  renew(s);snap(l,'block'+str(block))
 # Full edge buffer, with known broadcast long enough to overflow 104 edges:
 # record 104 deltas and state 3 (truncated), never claim the 162 B frame decoded.
 for i in range(3):
  renew(s)
  try:
   a=trace_request(s,l,uid[3],b'\1');assert a[0]==0 and a[1]==5
   time.sleep(.025);send(s,0x20,bytes(11),bytes([0x55])*146);time.sleep(.22)
   h=trace_request(s,l,uid[3],b'\0');count=h[2];state=h[1];deltas=[]
   if state==3 and count==104:
    for off in range(0,count,16):
     pg=trace_request(s,l,uid[3],bytes([2,off]))
     assert pg[0]==0 and pg[2]==count and pg[3]==off
     deltas.extend(struct.unpack('<'+'H'*((len(pg)-6)//2),pg[6:]))
    R['full_edge_cap'].append({'trial':i,'state':state,'count':count,'ticks_per_bit':int.from_bytes(h[4:6],'little'),'deltas_ticks':deltas,'truncated':True})
   else:R['full_edge_cap'].append({'trial':i,'state':state,'count':count,'truncated':False})
  except Exception as e:R['full_edge_cap'].append({'trial':i,'error':clean(str(e))})
  save()
 renew(s);snap(l,'after_edge_cap')
 R['status']='complete'
except Exception as e:R['status']='failed';R['error']=clean(type(e).__name__+': '+str(e))
finally:
 if s is not None:
  try:baseline(s,l,wait=True)
  except Exception as e:R['release_error']=clean(str(e))
  s.close()
 if stopped:
  try:
   with (ROOT/'build/runtime_controller.log').open('a',encoding='utf-8') as out,(ROOT/'build/runtime_controller.err').open('a',encoding='utf-8') as err:
    pr=subprocess.Popen([sys.executable,'-u','tools/adaptive_link.py','--port',args.port,'--start-bus','48000','--start-usb','500000'],cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
   end=time.monotonic()+120;R['reconnected']=False
   while time.monotonic()<end:
    st=read_json(ROOT/'build/adaptive_state.json')
    if st.get('pid')==pr.pid and st.get('status')=='active' and len(st.get('nodes',[]))==3:R['reconnected']=True;R['rates']=[st['usb_baud'],st['bus_baud']];break
    if pr.poll() is not None:break
    time.sleep(1)
   if not R['reconnected']:R['status']='restore_failed'
  except Exception as e:R['status']='restore_failed';R['reconnect_error']=clean(str(e))
 R['summary']={'echo_sent':sum(x['sent'] for x in R['blocks']),'echo_ok':sum(x['ok'] for x in R['blocks']),'recovered':sum(x['recovered'] for x in R['blocks']),'decoded_exact':sum(x.get('kind')=='decoded' and x.get('matched',False) for x in R['captures']),'raw_exact':sum(x.get('kind')=='raw' and x.get('matched',False) for x in R['captures']),'edge_cap':sum(x.get('truncated',False) for x in R['full_edge_cap']),'min_stack':min((x['stack'] for z in R['snapshots'] for x in z['rows'] if x['node']==3),default=0)}
 save()
print(json.dumps({k:R.get(k) for k in ('status','summary','reconnected','error','reconnect_error')}))
