"""Operator-only bench CLI for v31: no OTA, no keys, no automatic wiring/identity inference."""
import argparse,hashlib,hmac,json,pathlib,re,sys,time
from periodic_host import PeriodicClient,lcd_spec,led_spec,rtc_spec
from nlp_batch import BatchIO

def contract(path):
 c=json.loads(pathlib.Path(path).read_text(encoding='utf-8'))
 if set(c)!= {'schema','gateway','nodes'} or c['schema']!=1 or type(c['gateway']) is not int or c['gateway'] not in (1,2,3) or set(c['nodes'])!= {'1','2','3'}:raise ValueError('Expected external three-node identity contract')
 hashes=[]
 for n in ('1','2','3'):
  x=c['nodes'][n]
  if set(x)!= {'mcu','uid_sha256'} or x['mcu'] not in ('atmega328p','atmega328pb') or not re.fullmatch('[0-9a-f]{64}',x['uid_sha256']):raise ValueError('Invalid identity contract')
  hashes.append(x['uid_sha256'])
 if len(set(hashes))!=3:raise ValueError('Non-unique identity digest')
 return c

def run(raw,c,target,action,*,wiring=False,active=False,ttl=180,period=500,anchor=None,seconds=22,verified_rtc=False,allow_metadata=False):
 from nlp_compact_usb import CompactLink
 from nlp_safe_session import GuardedSession
 from nlp_agent import Agent
 g=c['gateway'];link=CompactLink(raw);guard=None
 def verify(n,uid,mcu,phy):
  x=c['nodes'][str(n)]
  if not hmac.compare_digest(hashlib.sha256(bytes.fromhex(uid)).hexdigest(),x['uid_sha256']) or mcu!=x['mcu'] or phy!=8000:raise RuntimeError('Identity/MCU/PHY mismatch')
 try:
  d=link.establish(timeout=8,expected_gateway=g);verify(g,d.uid,d.mcu,d.phy_bps)
  if d.api!=0x900 or d.features not in (0xfffff,0x2fffff,0x6fffff,0xafffff,0xefffff):raise RuntimeError('Unexpected gateway profile')
  guard=GuardedSession(link,g,allowed_nodes=(target,),allow_write=active,verified_wiring=wiring,allow_metadata=allow_metadata)
  # Discovery is observation only, even when active permission applies solely to the selected target.
  found=Agent(connection=guard).discover(seconds=seconds)
  if found['bridge']!=g or found['warnings'] or {x['node'] for x in found['nodes']}!={1,2,3}:raise RuntimeError('Incomplete network identity')
  for n in found['nodes']:verify(n['node'],n['uid'],n['mcu'],n['phy_bps'])
  if action in ('metadata-on','metadata-off'):
   from nlp_metadata_peer import configure_metadata
   return {'metadata_enabled':configure_metadata(BatchIO(guard,target,g),target,g,action=='metadata-on',operator_authorized=allow_metadata)}
  client=PeriodicClient(BatchIO(guard,target,g),gateway=g,verified_identity=True,verified_wiring=wiring,allow_active=active)
  if action=='status':return client.status()
  if action=='stop':return client.stop()
  if action=='led':return client.led(4,period,ttl)
  if action=='rtc':return client.rtc(0x27,0x68,ttl,verified_rtc=verified_rtc)
  if action=='lcd':
   if anchor is None:
    t=time.localtime();anchor=t.tm_hour*3600+t.tm_min*60+t.tm_sec
   return client.lcd(0x27,anchor,ttl)
  raise ValueError('Unknown action')
 finally:
  if guard is not None:guard.close()
  else:link.close()

def main(argv=None,*,serial_factory=None,sleep=time.sleep):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--host-root',required=True,type=pathlib.Path);p.add_argument('--contract',required=True);p.add_argument('--port',required=True);p.add_argument('--node',required=True,type=int,choices=(1,2,3));p.add_argument('--verified-wiring',action='store_true');p.add_argument('--allow-active',action='store_true');p.add_argument('--ttl',type=int,default=180);p.add_argument('--half-period-ms',type=int,default=500);p.add_argument('--anchor',type=int);p.add_argument('--verified-rtc',action='store_true');p.add_argument('--allow-metadata',action='store_true');p.add_argument('--seconds',type=int,default=22);p.add_argument('action',choices=('status','led','lcd','rtc','stop','metadata-on','metadata-off'));a=p.parse_args(argv);c=contract(a.contract)
 if a.action in ('metadata-on','metadata-off') and not a.allow_metadata:p.error('Explicit --allow-metadata required')
 if a.action in ('led','lcd','rtc','stop') and not(a.allow_active and a.verified_wiring):p.error('Active command requires explicit scope and wiring')
 if a.action=='led':led_spec(4,a.half_period_ms,a.ttl)
 if a.action=='lcd':lcd_spec(0x27,a.anchor if a.anchor is not None else 0,a.ttl)
 if a.action=='rtc':rtc_spec(0x27,0x68,a.ttl,verified_rtc=a.verified_rtc)
 if not 3<=a.seconds<=120:p.error('Discovery 3..120 s')
 if not (a.host_root/'nlp_compact_usb.py').is_file():p.error('Verified v28 host source required')
 sys.path.append(str(a.host_root.resolve()))
 if serial_factory is None:
  import serial
  serial_factory=serial.Serial
 raw=serial_factory(port=None,baudrate=115200,timeout=.25,write_timeout=2);raw.dtr=False;raw.rts=False;raw.port=a.port
 try:
  raw.open();sleep(2);raw.reset_input_buffer();r=run(raw,c,a.node,a.action,wiring=a.verified_wiring,active=a.allow_active,ttl=a.ttl,period=a.half_period_ms,anchor=a.anchor,seconds=a.seconds,verified_rtc=a.verified_rtc,allow_metadata=a.allow_metadata);print(json.dumps({'node':a.node,'action':a.action,'status':r},indent=2));return r
 finally:
  if getattr(raw,'is_open',True):raw.close()
if __name__=='__main__':
 try:main()
 except Exception as e:
  print(json.dumps({'event':'V31_BENCH_ERROR','type':type(e).__name__,'detail':'Inspect locally; do not blindly retry active command'}),file=sys.stderr);sys.exit(1)
