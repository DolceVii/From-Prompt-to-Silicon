from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parents[1];D=R/'docs';d=json.loads((D/'NLP_BUS_v28_Final_150min_20261226.json').read_text(encoding='utf-8'));s=d['summary'];r=d['samples'];m=d['memory_checks']
assert s['screened_pass'] and s['duration_s']==9000 and len(r)==s['samples']==s['valid']==151
assert r[0]['elapsed_s']==0 and abs(r[-1]['elapsed_s']-9000)<1
assert all(58<=b['elapsed_s']-a['elapsed_s']<=62 for a,b in zip(r,r[1:]))
assert s['host_final_losses_delta']==s['resets_detected']==s['peer_failed']==0
assert all(x['host_terminal']==0 and x['bus_baud']==48000 and x['usb_baud']==500000 for x in r)
assert sum(r[-1]['host_received'].values())==s['host_received']==23652 and r[-1]['host_recovered']==s['host_recovered']==280
assert sum(x['peer_completed'] for x in r[-1]['nodes'].values())==s['peer_completed']==16962
assert min(n['stack_watermark_B'] for x in r for n in x['nodes'].values())==286
assert all(n['rtc_quality']==(1 if k=='Node1' else 2) and n['peer_active']==1 and (n['lcd_ready'] is None or n['lcd_ready']==1 and n['lcd_error']==0) for x in r for k,n in x['nodes'].items())
assert len(m)==31 and s['memory_checks']==4*len(m)==124 and len(m[0]['blocks'])==4 and all(x['match'] and x['blocks']==m[0]['blocks'] for x in m)
assert all(len(b['sha256'])==64 for b in m[0]['blocks'].values())
for f,h in d['firmware_sha256'].items():assert hashlib.sha256((R/f).read_bytes()).hexdigest()==h
print('v28 150min: 151 snapshots, 23652 host, 16962 peer, 124 matched SRAM checks, six unchanged HEX verified')
