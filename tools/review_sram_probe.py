
"""Physical E11/E13 on the user's existing three-node testbed.
Temporary pool contents are restored byte for byte, using ordinary CAS.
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
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',required=True);parser.add_argument('--revision',type=int,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--mode',choices=['identity-and-matched','followup','optimized','review','review-dual'],default='identity-and-matched');parser.add_argument('--confirm-temporary-writes',action='store_true');args=parser.parse_args()
if not args.confirm_temporary_writes:parser.error('Explicit permission for temporary pool writes and peer counter restart is required')
P=args.output;P.parent.mkdir(parents=True,exist_ok=True)
meta={i:read_json(ROOT/f'private/node{i}/installed.json') for i in (1,2,3)}
uid={i:bytes.fromhex(m['uid']) for i,m in meta.items()}
assert all(m['app_version']==args.revision for m in meta.values())
R={'status':'running','scope':'Actual 3 nodes; owner-serialized volatile SRAM, extended transaction identities, known host-observation ACK loss only; matched useful copy, CPU inference, contention. No physical loss injection.','identity':[],'copy_pairs':[],'contention':[],'cpu_trials':[],'raw_captures':[]}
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
class CountedSerial:
 def __init__(self,s):self.real=s;self.bytes=0;self.frames=0
 def write(self,b):self.bytes+=len(b);self.frames+=1;return self.real.write(b)
 def __getattr__(self,k):return getattr(self.real,k)
class CountedLink:
 def __init__(self,l):self.real=l;self.serial=CountedSerial(l.serial);self.rx_bytes=0;self.rx_frames=0
 def listen(self,d):
  for op,u,p in self.real.listen(d):
   if op in (0xf0,0xf2):self.rx_bytes+=16+len(p);self.rx_frames+=1
   yield op,u,p
 def counts(self):return {'host_tx_bytes':self.serial.bytes,'host_tx_frames':self.serial.frames,'observed_mem_rx_bytes':self.rx_bytes,'observed_mem_rx_frames':self.rx_frames}
def test_identity(l,ep):
 for n in (1,2):
  renew(l.serial);old=get(l,n,0,ep[n]);data=bytes((i*17+n)&255 for i in range(32));oid=opid()
  # Make data distinct from current state even if prior test content coincides.
  if data==old['data']:data=bytes(x^0x80 for x in data)
  gate=DropAck(l,uid[n],oid)
  r=mem.cas(l.serial,gate,uid[n],ticket(),ep[n],0,old['version'],data,operation=oid)
  assert gate.dropped==1 and r['status']==0 and r['replayed'] and r['attempts']>=2 and r['version']==old['version']+1
  same=mem.cas(l.serial,l,uid[n],ticket(),ep[n],0,old['version'],data,operation=oid);assert same['status']==0 and same['replayed'] and same['version']==r['version']
  wrong=mem.cas(l.serial,l,uid[n],ticket(),ep[n],0,old['version'],bytes([data[0]^1])+data[1:],operation=oid);assert wrong['status']==mem.TX_MISMATCH
  stale=mem.cas(l.serial,l,uid[n],ticket(),ep[n],0,old['version'],data,operation=opid());assert stale['status']==mem.CONFLICT
  bad=mem.cas(l.serial,l,uid[n],ticket(),ep[n]^1 or 2,0,r['version'],data);assert bad['status']==mem.BAD_EPOCH
  q=get(l,n,0,ep[n]);assert q['data']==data and q['version']==old['version']+1
  R['identity'].append({'node':n,'kind':'cas_exact_replay','dropped_actual_ack':gate.dropped,'attempts':r['attempts'],'replayed_ack':r['replayed'],'duplicate_status':same['status'],'changed_payload_status':wrong['status'],'stale_version_status':stale['status'],'wrong_epoch_status':bad['status'],'version_delta':q['version']-old['version'],'exact_bytes':True});save()
 # Displace the last-commit cache with a different committed write before retry.
 n=1;renew(l.serial);a=get(l,n,0,ep[n]);b=get(l,n,1,ep[n]);wanted=bytes(x^0x5a for x in a['data']);other=bytes(x^0xa5 for x in b['data']);oid=opid()
 def interpose():
  x=mem.cas(l.serial,l,uid[n],ticket(),ep[n],1,b['version'],other)
  assert x['status']==0 and x['version']==b['version']+1
 gate=DropAck(l,uid[n],oid,interpose)
 r=mem.cas(l.serial,gate,uid[n],ticket(),ep[n],0,a['version'],wanted,operation=oid)
 q=get(l,n,0,ep[n]);assert gate.dropped==1 and r['status']==mem.OUTCOME_UNKNOWN and r['state_verified'] and not r['operation_verified'] and q['data']==wanted and q['version']==a['version']+1
 R['identity'].append({'node':n,'kind':'cas_cache_displaced','dropped_actual_ack':1,'status':r['status'],'wire_status':r['wire_status'],'state_verified':r['state_verified'],'operation_verified':r['operation_verified'],'version_delta':q['version']-a['version']});save()
 # Peer copy operation identity includes exact original body. Query nonce protects status matching.
 renew(l.serial);dest=1;src=2;source=get(l,src,0,ep[src]);old=get(l,dest,0,ep[dest]);oid=opid()
 body=mem.start_body(uid[src],ep[src],0,0,ep[dest],old['version'],oid)
 r=mem.job_request(l.serial,l,uid[dest],body);assert r['status']==0 and r['operation_id']==oid
 done=await_job(l,dest,oid);assert done['state']==2 and done['local_version']==old['version']+1
 again=mem.job_request(l.serial,l,uid[dest],body);assert again['status']==0 and again['operation_id']==oid and again['ticket']==done['ticket'] and again['local_version']==done['local_version']
 bad=mem.job_request(l.serial,l,uid[dest],mem.start_body(uid[src],ep[src],1,0,ep[dest],old['version'],oid));assert bad['status']==mem.TX_MISMATCH
 q=get(l,dest,0,ep[dest]);assert q['data']==source['data'] and q['version']==old['version']+1
 R['identity'].append({'node':dest,'kind':'peer_duplicate_changed_body','same_ticket':True,'replay_status':again['status'],'changed_body_status':bad['status'],'version_delta':q['version']-old['version'],'exact_bytes':True});save()
def matched_copies(l,ep,optimized=False):
 rng=random.Random(2813)
 for i in range(16 if args.mode=='review' else 8):
  dest=1+i%2;src=3-dest;block=(i//2)%2;payload=rng.randbytes(32);sentinel=bytes(x^0xff for x in payload)
  renew(l.serial);setblock(l,src,block,ep[src],payload)
  pair={'pair':i,'source':src,'destination':dest,'block':block,'useful_bytes':32,'order':['host','peer'] if i%2==0 else ['peer','host'],'payload_sha256':hashlib.sha256(payload).hexdigest(),'runs':[]}
  for mode in pair['order']:
   renew(l.serial);old=setblock(l,dest,block,ep[dest],sentinel);cl=CountedLink(l);t=time.monotonic()
   if mode=='host':
    r=get(cl,src,block,ep[src]);ack=mem.cas(cl.serial,cl,uid[dest],ticket(),ep[dest],block,old['version'],r['data']);assert ack['status']==0;attempts=ack['attempts']
   else:
    r=mem.start_copy(cl.serial,cl,uid[dest],uid[src],ep[src],block,block,ep[dest],old['version']);assert r['status']==0
    done=mem.wait_copy(cl.serial,cl,uid[dest],r) if optimized else await_job(cl,dest,r['operation_id']);assert done['state']==2 and done['local_version']==old['version']+1;attempts=done['attempts']
   v=get(cl,dest,block,ep[dest]);elapsed=(time.monotonic()-t)*1000;assert v['data']==payload and v['version']==old['version']+1
   pair['runs'].append({'mode':mode,'elapsed_ms':round(elapsed,3),'useful_goodput_Bps':round(32000/elapsed,3),'exact_bytes':True,'version_delta':1,'attempts':attempts,**cl.counts()})
  R['copy_pairs'].append(pair);save()
def contention(l,ep):
 rng=random.Random(2814)
 for i in range(24 if args.mode=='review' else 8):
  dest=1+i%2;src=3-dest;block=(i//2)%2;peerdata=rng.randbytes(32);hostdata=bytes(x^0xff for x in peerdata)
  renew(l.serial);setblock(l,src,block,ep[src],peerdata);base=get(l,dest,block,ep[dest]);oid=opid()
  body=mem.start_body(uid[src],ep[src],block,block,ep[dest],base['version'],oid)
  start=mem.job_request(l.serial,l,uid[dest],body);assert start['status']==0 and start['operation_id']==oid
  delay_ms=(0,30,100,300)[(i//2)%4] if args.mode=='review' else 0
  time.sleep(delay_ms/1000)
  h=mem.cas(l.serial,l,uid[dest],ticket(),ep[dest],block,base['version'],hostdata);done=await_job(l,dest,oid);q=get(l,dest,block,ep[dest])
  hostwin=h['status']==0;peerwin=done['state']==2
  assert hostwin!=peerwin and q['version']==base['version']+1
  if hostwin:assert done['error']==mem.CONFLICT and q['data']==hostdata
  else:assert h['status']==mem.CONFLICT and q['data']==peerdata
  R['contention'].append({'trial':i,'destination':dest,'block':block,'delay_ms':delay_ms,'winner':'host' if hostwin else 'peer','host_status':h['status'],'peer_state':done['state'],'peer_error':done['error'],'version_delta':1,'exact_winner_bytes':True});save()
def dual_copies(l,ep):
 rng=random.Random(2816);R['dual_copies']=[];R['observations']=[]
 def event(i,phase,**k):R['observations'].append({'trial':i,'phase':phase,**k});save()
 for i in range(16):
  event(i,'begin');renew(l.serial)
  # Both write destination block 1 while reading the other owner's immutable block 0.
  src={n:setblock(l,n,0,ep[n],rng.randbytes(32)) for n in (1,2)}
  before={n:get(l,n,1,ep[n]) for n in (1,2)}
  order=(1,2) if i%2==0 else (2,1);oids={n:opid() for n in order};start={}
  t=time.monotonic()
  for n in order:
   event(i,'dispatch',node=n)
   if args.mode=='review-dual':
    # Correlate lost start ACK with existing start_copy identity reconciliation.
    start[n]=mem.start_copy(l.serial,l,uid[n],uid[3-n],ep[3-n],0,1,ep[n],before[n]['version'])
    oids[n]=start[n]['operation_id']
   else:start[n]=mem.job_request(l.serial,l,uid[n],mem.start_body(uid[3-n],ep[3-n],0,1,ep[n],before[n]['version'],oids[n]))
   assert start[n]['status']==0 and start[n]['operation_id']==oids[n]
   event(i,'accepted',node=n,state=start[n]['state'],start_attempts=start[n].get('start_attempts'),ack_reconciled=start[n].get('ack_reconciled'))
  # First read-only status after second acceptance; qualified quiet polling.
  if args.mode=='review-dual':time.sleep(.10)
  event(i,'first_status',node=order[0])
  first_status=mem.job_status(l.serial,l,uid[order[0]])
  assert first_status['operation_id']==oids[order[0]]
  done={}
  for n in order:
   event(i,'wait',node=n)
   done[n]=mem.wait_copy(l.serial,l,uid[n],start[n],initial_quiet=.1,interval=.1) if args.mode=='review-dual' else await_job(l,n,oids[n])
   event(i,'terminal',node=n,state=done[n]['state'],attempts=done[n]['attempts'])
  row={'trial':i,'order':list(order),'accepted_states':{str(n):start[n]['state'] for n in order},'first_state_after_second_start':first_status['state'],'elapsed_ms':round((time.monotonic()-t)*1000,3),'nodes':{}}
  for n in order:
   q=get(l,n,1,ep[n]);d=done[n]
   row['nodes'][str(n)]={'state':d['state'],'error':d['error'],'attempts':d['attempts'],'version_delta':q['version']-before[n]['version'],'source_sha256':hashlib.sha256(src[3-n]['data']).hexdigest(),'destination_sha256':hashlib.sha256(q['data']).hexdigest(),'exact':q['data']==src[3-n]['data']}
  R['dual_copies'].append(row);save()
  assert all(x['state']==2 and x['version_delta']==1 and x['exact'] for x in row['nodes'].values()),'Dual-copy terminal or integrity failure'
  # Verify all existing periodic services and watermarks after each four pairs.
  if i%4==3:
   z=[]
   for n in (1,2,3):
    renew(l.serial);g=gpio_request(l,uid[n],0,0);p=peer_request(l,uid[n],b'\0');r=rtc_state_request(l,uid[n]);st=rtc_stack_request(l,uid[n]);lcd=lcd_request(l,uid[n],b'\0')
    row={'node':n,'gpio_mode':g['mode'],'peer_active':p['active'],'peer_failed':p['failed'],'quality':r['quality'],'stack_watermark_B':st['untouched_watermark'],'lcd_ready':lcd['ready']};z.append(row)
    assert row['gpio_mode']==2 and row['peer_active']==1 and row['stack_watermark_B']>=200 and row['quality']==(1 if n==1 else 2) and (n==1 or row['lcd_ready']==1)
   R.setdefault('health',[]).append(z);save()

def cpu(l,saved):
 # Node1 on local USB; Node2 worker. No extra permanent service.
 dest=1;worker=2
 for rate in (12,24,36,48,54,56,60,64):
  renew(l.serial)
  t=time.monotonic();a=ml_request(l,uid[dest],rate);lat1=(time.monotonic()-t)*1000
  t=time.monotonic();b=ml_request(l,uid[worker],rate);lat2=(time.monotonic()-t)*1000
  assert a['status']==b['status']==0
  t=time.monotonic();s=peer_request(l,uid[dest],bytes([1])+uid[worker]+bytes([rate])+struct.pack('<H',500));assert s['status']==0
  end=time.monotonic()+2.5
  while time.monotonic()<end:
   q=peer_request(l,uid[dest],b'\0')
   if q['completed']>=1:break
   time.sleep(.025)
  wall=(time.monotonic()-t)*1000;stop=peer_request(l,uid[dest],b'\2');assert stop['status']==0
  assert q['completed']==1 and q['sent']==1 and q['failed']==0 and q['probability_permille']==a['probability_permille']==b['probability_permille']
  R['cpu_trials'].append({'rate_kbit':rate,'probability_permille':a['probability_permille'],'local_cycles':a['cycles'],'host_remote_cycles':b['cycles'],'peer_worker_cycles':q['worker_cycles'],'local_host_rtt_ms':round(lat1,3),'host_remote_rtt_ms':round(lat2,3),'peer_dispatch_rtt_ms':q['roundtrip_ms'],'peer_observation_wall_ms':round(wall,3),'peer_jobs':q['completed'],'equal_result':True});save()
def restore_peer(l,saved):
 if saved['active']:
  r=peer_request(l,uid[1],bytes([1])+bytes.fromhex(saved['worker_uid'])+bytes([saved['rate_kbit']])+struct.pack('<H',saved['period_ms']));assert r['status']==0 and r['active']
 else:assert peer_request(l,uid[1],b'\2')['status']==0
 return True
stopped=False;s=None;l=None;snap=None;peersaved=None;peer_changed=False
try:
 st=read_json(ROOT/'build/adaptive_state.json');assert st['status']=='active' and len(st['nodes'])==3 and st['port'].upper()==args.port.upper()
 stop_adaptive_session(args.port);stopped=True
 s=serial.Serial(args.port,250000,timeout=.025,write_timeout=2);l=Link(s);time.sleep(2)
 found=l.discover(4);assert all(found.get(u.hex())=='application' for u in uid.values())
 snap=snapshot(l);ep={n:snap[str(n)]['epoch'] for n in (1,2)}
 peersaved=peer_request(l,uid[1],b'\0');assert peersaved['active']
 assert all(configure(s,l,uid[1],[uid[2],uid[3]],48000,500000,found=found));R['rates']=[500000,48000];save()
 if args.mode=='identity-and-matched':
  test_identity(l,ep);matched_copies(l,ep);contention(l,ep)
  peer_changed=True;cpu(l,peersaved);restore_peer(l,peersaved);peer_changed=False;R['peer_restored']=True;save()
  # Observe a true extended peer request without exposing its private UID.
  R['peer_packets']=[]
  for trial in range(3):
   try:
    renew(s);source=get(l,2,1,ep[2]);before=get(l,1,1,ep[1]);h=packet_status(packet_request(s,l,uid[3],b'\1\x70'));assert h['status']==0
    oid=opid();r=mem.job_request(s,l,uid[1],mem.start_body(uid[2],ep[2],1,1,ep[1],before['version'],oid));assert r['status']==0
    done=await_job(l,1,oid);assert done['state']==2;h,raw=read_packet(s,l,uid[3])
    expected=make_frame(0x70,uid[2],bytes([0x82])+uid[1]+struct.pack('<H',done['ticket'])+struct.pack('<IBBBI',ep[2],1,0,32,oid))
    q=get(l,1,1,ep[1]);assert q['data']==source['data'] and q['version']==before['version']+1
    row={'trial':trial,'exact':raw==expected and h.get('host_crc_ok')==True,'count':h.get('count'),'crc':h.get('host_crc_ok',False),'duration_ms':h.get('capture_duration_ms16'),'raw_private_hex':raw.hex()}
   except Exception as e:
    row={'trial':trial,'exact':False,'error':clean(str(e))}
    try:packet_request(s,l,uid[3],b'\3')
    except Exception:pass
   R['peer_packets'].append(row);save()
   if row['exact']:break
  for word in (b'CAS',b'PEER',b'SRAM'):
   renew(s)
   try:z=capture(s,l,uid[3],word)
   except Exception as e:z={'word':word.decode(),'exact_match':False,'error':clean(str(e))}
   R['raw_captures'].append(z);save()
 elif args.mode=='followup':
  R.update(poll_pairs=[],delay_contention=[])
  rng=random.Random(2815)
  for i in range(4):
   block=i%2;data=rng.randbytes(32);sentinel=bytes(x^255 for x in data)
   renew(s);source=setblock(l,2,block,ep[2],data)
   pair={'pair':i,'order':['fast_poll','quiet350'] if i%2==0 else ['quiet350','fast_poll'],'runs':[]}
   for mode in pair['order']:
    renew(s);old=setblock(l,1,block,ep[1],sentinel)
    armed=False
    for _ in range(3):
     h=packet_status(packet_request(s,l,uid[3],b'\1\x71'))
     if h['status']==0 and h['state']==1:armed=True;break
     time.sleep(.04)
    c0=rtc_state_request(l,uid[3])['local_ms'] if armed else 0
    oid=opid();t=time.monotonic()
    r=mem.job_request(s,l,uid[1],mem.start_body(uid[2],ep[2],block,block,ep[1],old['version'],oid));assert r['status']==0
    if mode=='quiet350':time.sleep(.35)
    d=await_job(l,1,oid);assert d['state']==2 and d['local_version']==old['version']+1
    elapsed=(time.monotonic()-t)*1000
    x=get(l,1,block,ep[1]);assert x['data']==data and x['version']==old['version']+1
    obs={'armed':armed,'exact':False}
    if armed:
     try:
      h,f=read_packet(s,l,uid[3]);p=bytes([0x82,0])+struct.pack('<H',d['ticket'])+uid[2]+struct.pack('<II',ep[2],source['version'])+bytes([32])+data+struct.pack('<I',oid)+bytes([0])
      expected=make_frame(0x71,uid[1],p)
      obs.update(exact=f==expected and bool(h.get('host_crc_ok')),count=h.get('count'),crc=bool(h.get('host_crc_ok')),start_after_sample_ms=(h['start_local_ms16']-(c0&65535))&65535,duration_ms=h.get('capture_duration_ms16'),raw_private_hex=f.hex())
     except Exception as e:obs['error']=clean(str(e))
     try:packet_request(s,l,uid[3],b'\3')
     except Exception:pass
    pair['runs'].append({'mode':mode,'attempts':d['attempts'],'elapsed_ms':round(elapsed,3),'exact_bytes':True,'version_delta':1,'observed_response':obs})
   R['poll_pairs'].append(pair);save()
  # The primary contention run had zero delay and 8/8 host wins. Vary
  # relative dispatch time, while keeping the original expected version.
  for i in range(8):
   dest=1+i%2;src=3-dest;block=i%2;delay_ms=(0,100,300,650)[i//2]
   peerdata=rng.randbytes(32);hostdata=bytes(x^255 for x in peerdata)
   renew(s);setblock(l,src,block,ep[src],peerdata);base=get(l,dest,block,ep[dest]);oid=opid()
   start=mem.job_request(s,l,uid[dest],mem.start_body(uid[src],ep[src],block,block,ep[dest],base['version'],oid));assert start['status']==0
   time.sleep(delay_ms/1000);h=mem.cas(s,l,uid[dest],ticket(),ep[dest],block,base['version'],hostdata)
   done=await_job(l,dest,oid);q=get(l,dest,block,ep[dest]);hostwin=h['status']==0;peerwin=done['state']==2
   assert hostwin!=peerwin and q['version']==base['version']+1
   assert (hostwin and done['error']==mem.CONFLICT and q['data']==hostdata) or (peerwin and h['status']==mem.CONFLICT and q['data']==peerdata)
   R['delay_contention'].append({'trial':i,'destination':dest,'delay_ms':delay_ms,'winner':'host' if hostwin else 'peer','host_status':h['status'],'peer_state':done['state'],'peer_error':done['error'],'version_delta':1,'exact_winner_bytes':True});save()
  for i in range(3):
   renew(s)
   try:z=capture(s,l,uid[3],b'SRAM')
   except Exception as e:z={'word':'SRAM','exact_match':False,'error':clean(str(e))}
   R['raw_captures'].append(z);save()
   if z.get('exact_match'):break
 elif args.mode=='review-dual':
  R['preregistered']={'dual_copy_pairs':16,'change':'Use existing start_copy identity reconciliation and wait_copy 100 ms quiet polling. Record exact phases; no mutation replay on uncertain status.'};save();dual_copies(l,ep)
 elif args.mode=='review':
  R['preregistered']={'matched_pairs':16,'contention_trials':24,'dual_copy_pairs':16,'delay_ms':[0,30,100,300],'stop':'First integrity/terminal/service failure; restore original bytes without rewinding versions; no RTC reset or firmware changes.'};save()
  matched_copies(l,ep,optimized=True);contention(l,ep);dual_copies(l,ep)
 else:
  matched_copies(l,ep,optimized=True)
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
    if peer_changed and peersaved:R['peer_restored']=restore_peer(l,peersaved)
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
