
"""Physical E11/E13 on the user's existing three-node testbed.
Temporary pool contents are restored byte for byte, using ordinary CAS; no peer reconfiguration.
No calendar, Stage0/1, or physical line fault changes. The output and snapshot contain private data and must not be published verbatim.
"""
from pathlib import Path
import sys,time,json,subprocess,secrets,struct,random,hashlib,statistics,contextlib,argparse
ROOT=Path.home()/'Documents/NLP-BUS'
sys.path.insert(0,str(ROOT/'tools'))
import serial,nlp_shared_mem as mem
from updater import Link,make_frame,stop_adaptive_session
from adaptive_link import configure,baseline,send,RENEW,peer_request,gpio_request,lcd_request,ml_request
from rtc_time import rtc_state_request,rtc_stack_request
from nlp_trace import capture
from nlp_packet_trace import packet_request,packet_status,read_packet
from mailbox_io import read_json,write_json
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',required=True);parser.add_argument('--revision',type=int,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--identity-only',action='store_true');parser.add_argument('--confirm-temporary-writes',action='store_true');args=parser.parse_args()
if not args.confirm_temporary_writes:parser.error('Explicit permission for temporary pool writes is required')
P=args.output;P.parent.mkdir(parents=True,exist_ok=True)
meta={i:read_json(ROOT/f'private/node{i}/installed.json') for i in (1,2,3)}
uid={i:bytes.fromhex(m['uid']) for i,m in meta.items()}
assert all(m['app_version']==args.revision for m in meta.values())
R={'status':'running','scope':'E21 actual nodes; matched CAS, one positive ACK deliberately hidden from host, not physical line fault; identical operation protocol and verification.','pairs':[],'health':[]}
def clean(t):
 for i,u in uid.items():t=t.replace(u.hex(),f'Node{i}').replace(u.hex().upper(),f'Node{i}')
 return t
def save():write_json(P,R)
def ticket():return secrets.randbelow(65536)
def opid():return secrets.randbits(32) or 1
def renew(s):send(s,RENEW);time.sleep(.055)
def get(l,n,b,epoch):
 q=mem.read(l.serial,l,uid[n],ticket(),epoch,b);assert q['status']==0 and q['epoch']==epoch and len(q['data'])==32
 return q
def setblock(l,n,b,epoch,data):
 q=get(l,n,b,epoch)
 if q['data']==data:return q
 r=mem.cas(l.serial,l,uid[n],ticket(),epoch,b,q['version'],data);assert r['status']==0 and r['version']==q['version']+1
 v=get(l,n,b,epoch);assert v['data']==data and v['version']==r['version'];return v
def snapshot(l):
 snap={}
 for n in (1,2):
  r=mem.info(l.serial,l,uid[n],ticket());assert r['status']==0 and r['wire_version']==2 and r['data']==bytes([2,32]) and r['epoch']
  ep=r['epoch'];snap[str(n)]={'epoch':ep,'blocks':[]}
  for b in (0,1):
   q=get(l,n,b,ep);snap[str(n)]['blocks'].append({'version':q['version'],'data_hex':q['data'].hex()})
 write_json(P.with_suffix('.snapshot.json'),snap)
 return snap
def restore(l,snap):
 out=[]
 for n in (1,2):
  e=snap[str(n)]['epoch']
  for b,x in enumerate(snap[str(n)]['blocks']):
   z=setblock(l,n,b,e,bytes.fromhex(x['data_hex']));assert z['data'].hex()==x['data_hex']
   out.append({'node':n,'block':b,'exact_bytes':True,'same_epoch':True,'version_before':x['version'],'version_after':z['version']})
 return out
def await_job(l,n,operation,limit=4.5):
 end=time.monotonic()+limit
 while time.monotonic()<end:
  r=mem.job_status(l.serial,l,uid[n])
  if r['operation_id']!=operation:raise RuntimeError('Unexpected job identity')
  if r['state'] in (2,3):return r
  time.sleep(.025)
 raise TimeoutError('Job did not reach terminal state')
class DropAck:
 """Host observation injection: hide one positively decoded real matching CAS ACK."""
 def __init__(self,l,owner,oid,interpose=None):self.real=l;self.owner=owner;self.oid=oid;self.dropped=0;self.interpose=interpose
 def listen(self,deadline):
  for opcode,u,p in self.real.listen(deadline):
   if not self.dropped and opcode==0xf0 and u==self.owner and len(p)>=29 and p[0]==0x83 and p[1]==0 and int.from_bytes(p[-5:-1],'little')==self.oid:
    self.dropped=1
    if self.interpose:self.interpose()
    continue
   yield opcode,u,p
stopped=False;s=None;l=None;snap=None;peersaved=None
try:
 st=read_json(ROOT/'build/adaptive_state.json');assert st['status']=='active' and len(st['nodes'])==3 and st['port'].upper()==args.port.upper()
 stop_adaptive_session(args.port);stopped=True
 s=serial.Serial(args.port,250000,timeout=.025,write_timeout=2);l=Link(s);time.sleep(2)
 found=l.discover(4);assert all(found.get(u.hex())=='application' for u in uid.values())
 snap=snapshot(l);ep={n:snap[str(n)]['epoch'] for n in (1,2)}
 peersaved=peer_request(l,uid[1],b'\0');assert peersaved['active']
 assert all(configure(s,l,uid[1],[uid[2],uid[3]],48000,500000,found=found));R['rates']=[500000,48000];save()

 if args.identity_only:
  R['scope']='E21b physical matched retries, change operation identity only; real first successful ACK hidden from host, not a physical bus fault.'
  R['design']={'seed':2820,'fault_pairs':16,'payload_bytes':32,'order':'AB/BA, alternate owners and blocks','baseline':'retry same expected version and ticket with new operation ID','treatment':'retry same expected version, ticket and operation ID','fault':'drop first positively decoded matching successful CAS ACK at host listener, not on physical wire','primary':'confirmed status OK vs conflict; independently verify exact bytes and version for both arms','stop':'first unintended timeout, mismatch, missing injected ACK, health or integrity failure; restore original bytes','rates':[500000,48000]}
  save();rng=random.Random(2820)
  for i in range(16):
   n=1+i%2;b=(i//2)%2;order=['new_id','same_id'] if (i//2)%2==0 else ['same_id','new_id']
   data=rng.randbytes(32);sentinel=bytes(x^255 for x in data)
   pair={'pair':i,'node':n,'block':b,'fault':True,'order':order,'payload_sha256':hashlib.sha256(data).hexdigest(),'runs':[]};R['pairs'].append(pair);save()
   for mode in order:
    renew(s);old=setblock(l,n,b,ep[n],sentinel);oid=opid();tk=ticket();gate=DropAck(l,uid[n],oid)
    payload=struct.pack('<IBBBI',ep[n],b,0,32,old['version'])+data
    t=time.monotonic()
    try:
     mem.request(s,gate,uid[n],3,tk,payload,retries=1,operation=oid)
     raise RuntimeError('Expected injected first ACK timeout')
    except TimeoutError:pass
    assert gate.dropped==1
    second_id=oid if mode=='same_id' else ((oid+1)&0xffffffff or 1)
    result=mem.request(s,l,uid[n],3,tk,payload,retries=1,operation=second_id)
    elapsed=round((time.monotonic()-t)*1000,3)
    observed=get(l,n,b,ep[n])
    row={'mode':mode,'dropped_ack':gate.dropped,'confirmed':result['status']==0,'status':result['status'],'attempts':2,'replayed_ack':result['replayed'],'elapsed_ms':elapsed,'version_delta':observed['version']-old['version'],'exact_bytes':observed['data']==data}
    pair['runs'].append(row);save()
    assert row['exact_bytes'] and row['version_delta']==1 and row['status']==(0 if mode=='same_id' else mem.CONFLICT) and row['replayed_ack']==(mode=='same_id'),row
   if i%4==3:
    zz=[]
    for node in (1,2,3):
     renew(s);rs=rtc_state_request(l,uid[node]);st=rtc_stack_request(l,uid[node]);g=gpio_request(l,uid[node],0,0);d=lcd_request(l,uid[node],b'\0')
     h={'node':node,'quality':rs['quality'],'watermark_B':st['untouched_watermark'],'gpio_mode':g['mode'],'lcd_ready':d['ready']};zz.append(h)
     assert h['quality']==(1 if node==1 else 2) and h['watermark_B']>=200 and h['gpio_mode']==2 and (node==1 or h['lcd_ready']==1),h
    R['health'].append(zz);save()
 else:
  R['design']={'seed':2819,'fault_pairs':16,'sham_pairs':8,'payload_bytes':32,'order':'AB/BA within groups; alternate owners and blocks','baseline':'one request, no retry','treatment':'normal CAS with matching operation ID and retry','fault':'drop first positively decoded matching successful CAS ACK at host listener, not on physical wire','primary':'confirmed status OK within protocol; independently read back bytes and version for both arms','stop':'first unintended timeout, mismatch, missing injected ACK, health or integrity failure; restore original bytes','rates':[500000,48000]}
  save()
  rng=random.Random(2819)
  for i in range(24):
   n=1+i%2;b=(i//2)%2;fault=(i%3!=2);order=['single','recovery'] if (i//2)%2==0 else ['recovery','single']
   data=rng.randbytes(32);sentinel=bytes(x^255 for x in data)
   pair={'pair':i,'node':n,'block':b,'fault':fault,'order':order,'payload_sha256':hashlib.sha256(data).hexdigest(),'runs':[]};R['pairs'].append(pair);save()
   for mode in order:
    renew(s);old=setblock(l,n,b,ep[n],sentinel);oid=opid();tk=ticket();gate=DropAck(l,uid[n],oid) if fault else l
    t=time.monotonic();result=None
    try:
     if mode=='single':
      payload=struct.pack('<IBBBI',ep[n],b,0,32,old['version'])+data
      result=mem.request(s,gate,uid[n],3,tk,payload,retries=1,operation=oid)
     else:result=mem.cas(s,gate,uid[n],tk,ep[n],b,old['version'],data,operation=oid)
    except TimeoutError:
     if mode!='single' or not fault:raise
    elapsed=round((time.monotonic()-t)*1000,3)
    observed=get(l,n,b,ep[n]);dropped=gate.dropped if fault else 0
    row={'mode':mode,'dropped_ack':dropped,'confirmed':bool(result and result['status']==0),'status':None if result is None else result['status'],'attempts':1 if result is None else result['attempts'],'replayed_ack':False if result is None else result['replayed'],'elapsed_ms':elapsed,'version_delta':observed['version']-old['version'],'exact_bytes':observed['data']==data}
    pair['runs'].append(row);save()
    assert row['exact_bytes'] and row['version_delta']==1 and dropped==int(fault),row
    assert row['confirmed']==(not fault or mode=='recovery'),row
    if mode=='recovery' and fault:assert row['replayed_ack'],row
   if i%4==3:
    zz=[]
    for node in (1,2,3):
     renew(s);rs=rtc_state_request(l,uid[node]);st=rtc_stack_request(l,uid[node]);g=gpio_request(l,uid[node],0,0);d=lcd_request(l,uid[node],b'\0')
     h={'node':node,'quality':rs['quality'],'watermark_B':st['untouched_watermark'],'gpio_mode':g['mode'],'lcd_ready':d['ready']};zz.append(h)
     assert h['quality']==(1 if node==1 else 2) and h['watermark_B']>=200 and h['gpio_mode']==2 and (node==1 or h['lcd_ready']==1),h
    R['health'].append(zz);save()
 R['status']='complete'
except Exception as e:R['status']='failed';R['error']=clean(type(e).__name__+': '+str(e))
finally:
 if s is not None:
  if snap:
   try:
    # Active fast lease may have expired after a failure. Return baseline before restoration;
    # if already baseline, baseline() remains safe. Reopen serial after lease release.
    baseline(s,l,wait=True);s.baudrate=250000;l.decoder.buf.clear();s.reset_input_buffer()
    found=l.discover(4);assert all(found.get(u.hex())=='application' for u in uid.values())
    R['restored_pool']=restore(l,snap)
   except Exception as e:R['status']='restore_failed';R['restore_error']=clean(str(e))
  else:
   try:baseline(s,l,wait=True)
   except Exception:pass
  s.close()
 if stopped:
  try:
   with (ROOT/'build/runtime_controller.log').open('a',encoding='utf-8') as out,(ROOT/'build/runtime_controller.err').open('a',encoding='utf-8') as err:
    pr=subprocess.Popen([sys.executable,'-u','tools/adaptive_link.py','--port',args.port,'--start-bus','48000','--start-usb','500000'],cwd=ROOT,stdout=out,stderr=err,creationflags=subprocess.CREATE_NO_WINDOW)
   end=time.monotonic()+120;R['reconnected']=False
   while time.monotonic()<end:
    st=read_json(ROOT/'build/adaptive_state.json')
    if st.get('pid')==pr.pid and st.get('status')=='active' and len(st.get('nodes',[]))==3:R['reconnected']=True;R['post_rates']=[st['usb_baud'],st['bus_baud']];break
    if pr.poll() is not None:break
    time.sleep(1)
   if not R['reconnected']:R['status']='restore_failed'
  except Exception as e:R['status']='restore_failed';R['reconnect_error']=clean(str(e))
 save()
print(json.dumps({k:R.get(k) for k in ('status','reconnected','error','restore_error','reconnect_error','peer_restored')}))
