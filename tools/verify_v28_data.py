
"""Offline verification of actual E11/E13 data and paired arithmetic."""
import json,binascii,hashlib,statistics,math,itertools
from pathlib import Path
from verify_research_data import decode_edges
D=Path(__file__).resolve().parents[1]/'docs'
d=json.loads((D/'NLP_BUS_E11_E13_Validation_20261226.json').read_text(encoding='utf-8'))
assert len(d['ota'])==3 and sum(x['pages_verified'] for x in d['ota'])==621
rows=d['identity'];assert len(rows)==4
for z in rows[:2]:
 assert z['dropped_actual_ack']==1 and z['attempts']>=2 and z['replayed_ack'] and z['version_delta']==1 and z['changed_payload_status']==9 and z['stale_version_status']==3 and z['wrong_epoch_status']==1 and z['exact_bytes']
assert rows[2]['status']==8 and rows[2]['state_verified'] and not rows[2]['operation_verified'] and rows[2]['version_delta']==1
assert rows[3]['replay_status']==0 and rows[3]['changed_body_status']==9 and rows[3]['same_ticket'] and rows[3]['version_delta']==1
for key,summary in [('copy_pairs','copy_summary'),('optimized_copy_pairs','optimized_copy_summary')]:
 assert len(d[key])==8
 for mode in ('host','peer'):
  r=[x for p in d[key] for x in p['runs'] if x['mode']==mode]
  assert len(r)==8 and all(x['exact_bytes'] and x['version_delta']==1 for x in r)
  vals=[x['elapsed_ms'] for x in r];s=d[summary][mode]
  assert round(statistics.median(vals),3)==s['latency_ms']['median']
  assert abs(round(32*len(r)*1000/sum(vals),3)-s['aggregate_useful_goodput_Bps'])<=.001
  assert sum(x['host_tx_bytes'] for x in r)==s['host_tx_bytes']
for a,b in zip(d['copy_pairs'],d['optimized_copy_pairs']):
 assert a['payload_sha256']==b['payload_sha256'] and a['order']==b['order'] and a['source']==b['source'] and a['block']==b['block']
for key in ('contention','delayed_contention'):
 assert len(d[key])==8
 for x in d[key]:
  assert x['version_delta']==1 and x['exact_winner_bytes']
  assert (x['winner']=='host' and x['host_status']==0 and x['peer_error']==3) or (x['winner']=='peer' and x['host_status']==3 and x['peer_state']==2)
assert len(d['cpu_trials'])==8 and all(x['equal_result'] and x['peer_jobs']==1 for x in d['cpu_trials'])
assert len(d['poll_followup'])==4
for mode in ('fast_poll','quiet350'):
 rows=[x for p in d['poll_followup'] for x in p['runs'] if x['mode']==mode]
 assert d['poll_summary'][mode]['attempts']==[x['attempts'] for x in rows]
 assert all('raw_private_hex' not in x['observed_response'] for x in rows)
for x in d['raw_captures']+d['raw_repeat']:
 if not x.get('exact_match'):continue
 f=bytes.fromhex(x['frame_hex']);assert f[0]==0xd5 and f[3:14]==bytes(11) and len(f)==f[1]+4 and binascii.crc_hqx(f[1:-2],0xffff)==int.from_bytes(f[-2:],'little')
 assert decode_edges(x['edges_ticks'],x['ticks_per_bit'])==f and list(itertools.accumulate(x['deltas_ticks']))==x['edges_ticks']
assert all('raw_private_hex' not in x for x in d['peer_packet_metadata'])
for key in ('restored_pool','followup_restored_pool','optimized_restored_pool'):assert len(d[key])==4 and all(x['exact_bytes'] for x in d[key])
assert d['short_stability']['screened_pass'] and d['short_stability']['host_final_losses_delta']==0
assert d['cli_wait']['status']=='complete' and d['cli_wait']['restored_exact']
assert d['python_tests']==77
print('E11/E13: identity, exact copies, contention, matched workload, polling and actual traces verified')
