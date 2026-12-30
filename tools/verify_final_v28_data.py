"""Independent recomputation from the public v28 sample series, not summary flags."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[1];D=R/'docs'
# The MCU serializes peer and LCD update counters as unsigned 16-bit values.
# Uptime is a separate unsigned 32-bit millisecond counter.
COUNTER16_MOD=1<<16

def checked_delta(values,mod=None):
 if mod is not None:
  assert all(isinstance(v,int) and 0<=v<mod for v in values),'Counter outside wire width'
 total=0
 for a,b in zip(values,values[1:]):
  if mod is not None:
   delta=(b-a)%mod
   assert delta<mod//2,'Counter backwards or reset'
  else:
   assert b>=a,'Host counter backwards'
   delta=b-a
  total+=delta
 return total

def verify(d=None):
 if d is None:d=json.loads((D/'NLP_BUS_v28_Final_150min_20261226.json').read_text(encoding='utf-8'))
 s=d['summary'];r=d['samples'];m=d['memory_checks']
 assert d['public_sample_schema']==2 and len(r)==s['samples']==s['valid']==151
 assert r[0]['elapsed_s']==0 and abs(r[-1]['elapsed_s']-9000)<1
 assert all(58<=b['elapsed_s']-a['elapsed_s']<=62 for a,b in zip(r,r[1:]))
 assert len({x['session_alias'] for x in r})==len({x['process_alias'] for x in r})==1
 assert all(x['controller_active'] and x['bus_baud']==48000 and x['usb_baud']==500000 and set(x['nodes'])=={'Node1','Node2','Node3'} for x in r)
 host={}
 for f in ('total_received','total_lost','total_raw_losses','total_recovered'):
  host[f]={k:checked_delta([x['host_counters'][f].get(k,0) for x in r]) for k in ('bus','usb')}
  assert all(x>=0 for x in host[f].values())
 assert host['total_lost']=={'bus':0,'usb':0} and host['total_raw_losses']==host['total_recovered']
 assert sum(host['total_received'].values())==s['host_received']==23652
 assert sum(host['total_recovered'].values())==s['host_recovered']==280
 assert all(x['host_received']==x['host_counters']['total_received'] and x['host_recovered']==sum(x['host_counters']['total_recovered'].values()) and x['host_terminal']==sum(x['host_counters']['total_lost'].values()) for x in r)
 peer={}
 for name in ('Node1','Node2','Node3'):
  ns=[x['nodes'][name] for x in r]
  for a,b in zip(ns,ns[1:]):
   expected=(b['observed_elapsed_s']-a['observed_elapsed_s'])*1000
   delta=(b['uptime_ms32']-a['uptime_ms32'])&0xffffffff
   assert expected>0 and abs(delta-expected)<=max(5000,expected*.20),'Uptime discontinuity'
  peer[name]={k:checked_delta([n['peer_counters'][k] for n in ns],COUNTER16_MOD) for k in ('sent','completed','failed','retries')}
  assert peer[name]['failed']==0 and peer[name]['completed']==s['nodes'][name]['completed_delta']
  assert all(n['gpio_mode']==2 and n['peer_active']==1 and n['rtc_quality']==(1 if name=='Node1' else 2) for n in ns)
  if name!='Node1':
   assert all(n['lcd_ready']==1 and n['lcd_error']==0 and n['lcd_clock']==1 for n in ns)
   assert checked_delta([n['lcd_updates'] for n in ns],COUNTER16_MOD)==s['nodes'][name]['lcd_updates_delta']
  assert min(n['stack_watermark_B'] for n in ns)==s['nodes'][name]['min_stack_gap']>=200
 assert sum(x['completed'] for x in peer.values())==s['peer_completed']==16962
 assert s['resets_detected']==0 and s['peer_failed']==0 and s['host_final_losses_delta']==0
 assert min(n['stack_watermark_B'] for x in r for n in x['nodes'].values())==286
 assert len(m)==31 and s['memory_checks']==4*len(m)==124 and len(m[0]['blocks'])==4 and all(x['match'] and x['blocks']==m[0]['blocks'] for x in m)
 assert all(len(b['sha256'])==64 for b in m[0]['blocks'].values())
 # Historical v28 evidence is bound to the archived release manifest, not future application HEX.
 current=json.loads((R/'docs/NLP_BUS_Release_Manifest.json').read_text(encoding='utf-8'))
 historical=R/'docs/NLP_BUS_v28_Release_Manifest_20261226.json'
 old=json.loads(historical.read_text(encoding='utf-8')) if historical.exists() else current
 assert old['revision']=='app-v28' and d['firmware_sha256']==old['firmware_sha256']
 for f,h in current['firmware_sha256'].items():assert hashlib.sha256((R/f).read_bytes()).hexdigest()==h
 for f,h in old['firmware_sha256'].items():
  if f.startswith('firmware/stage1_'):assert current['firmware_sha256'][f]==h
 return {'host':host,'peer':peer,'samples':len(r)}

if __name__=='__main__':
 verify()
 print('v28 150min: independent 151 snapshots, host counters, uptime, 16-bit peer/LCD counters, GPIO, RTC, stack, SRAM, archived v28 manifest and current 6 HEX verified')
