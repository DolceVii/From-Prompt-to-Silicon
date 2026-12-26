from pathlib import Path
import json,binascii,itertools
from verify_research_data import decode_edges
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E07_E08_Validation_20261226.json').read_text(encoding='utf-8'))
assert len(d['ota'])==3 and sum(x['pages_verified'] for x in d['ota'])==621
m=d['membership']; assert m['summary']['final_active_nodes']==3 and m['summary']['counters_retained']
assert m['summary']['healthy_node_terminal_losses']==0 and m['summary']['retained_rate']==48000
assert any(x['status']=='degraded' and x['missing_count']==1 for x in m['states'])
q=d['queue_lease'];b=q['burst'];assert b['matched_before_baseline']+b['unmatched_at_observation_end']==b['offered']
assert b['renew_sent']==0 and all(11950<=v['bus_baud']<=12050 for v in q['baseline_after'].values())
assert all(x['lease_reverts']>=1 for x in q['diagnostic_delta'].values())
assert all(x>=200 for x in d['stack_after'])
for z in d['raw_edge_regression']:
 f=bytes.fromhex(z['frame_hex'])
 assert f[0]==0xd5 and f[3:14]==bytes(11) and len(f)==f[1]+4
 assert f[14:-2]==z['word'].encode() and binascii.crc_hqx(f[1:-2],0xffff)==int.from_bytes(f[-2:],'little')
 assert list(itertools.accumulate(z['deltas_ticks']))==z['edges_ticks'] and len(z['edges_ticks'])==z['count']
 assert decode_edges(z['edges_ticks'],z['ticks_per_bit'])==f
print('v26: OTA 621 pages; E07 membership; E08 lease and queue counters; independent edge decode',len(d['raw_edge_regression']))
