"""Summarize the v28 post-review experiments from released de-identified rows."""
from pathlib import Path
import json,statistics,math,itertools
D=Path(__file__).resolve().parents[1]/'docs'
F=D/'NLP_BUS_Review_Validation_20261226.json'
def summarize(d):
 a=d['sram_initial'];b=d['sram_retest'];m=d['ml']
 sr={'matched_pairs':len(a['copy_pairs']),'matched_transfers':sum(len(z['runs']) for z in a['copy_pairs']),
 'host_median_ms':statistics.median(r['elapsed_ms'] for z in a['copy_pairs'] for r in z['runs'] if r['mode']=='host'),
 'peer_median_ms':statistics.median(r['elapsed_ms'] for z in a['copy_pairs'] for r in z['runs'] if r['mode']=='peer'),
 'contentions':len(a['contention']),'host_wins':sum(z['winner']=='host' for z in a['contention']),'peer_wins':sum(z['winner']=='peer' for z in a['contention']),
 'initial_double_pairs':len(a['dual_copies']),'initial_overlap_observed':sum(z['first_state_after_second_start']==1 for z in a['dual_copies']),
 'retest_double_pairs':len(b['dual_copies']),'retest_double_transfers':sum(len(z['nodes']) for z in b['dual_copies']),
 'retest_overlap_observed':sum(z['first_state_after_second_start']==1 for z in b['dual_copies'])}
 assert all(r['exact_bytes'] and r['version_delta']==1 for z in a['copy_pairs'] for r in z['runs'])
 assert all(z['version_delta']==1 and z['exact_winner_bytes'] and ((z['winner']=='host' and z['host_status']==0 and z['peer_state']==3 and z['peer_error']==3) or (z['winner']=='peer' and z['host_status']==3 and z['peer_state']==2)) for z in a['contention'])
 assert all(n['exact'] and n['source_sha256']==n['destination_sha256'] and n['version_delta']==1 and n['state']==2 for v in (a,b) for z in v['dual_copies'] for n in z['nodes'].values())
 assert all(z['exact_bytes'] and z['same_epoch'] for v in (a,b) for z in v['restored_pool']) and a['reconnected'] and b['reconnected']
 assert a['status']=='failed' and b['status']=='complete'
 def group(pairs):
  out={}
  for k in ('ml','rule'):
   arms=[a for z in pairs for a in z['arms'] if a['arm']==k and a['status']=='complete'];rows=[r for a in arms for r in a['trials']]
   dur=sum(a['summary']['duration_s'] for a in arms)
   out[k]={'requests':len(rows),'first_losses':sum(not r['first_ok'] for r in rows),'final_losses':sum(not r['final_ok'] for r in rows),'retries':sum(r['retries'] for r in rows),'median_rtt_ms':statistics.median(r['rtt_ms'] for r in rows) if rows else None,'median_slot_ms':statistics.median(r['slot_latency_ms'] for r in rows) if rows else None,'goodput_Bps':sum(r['payload_bytes']*r['final_ok'] for r in rows)/dur if dur else None}
  return out
 complete=[z for z in m['pairs'] if z['status']=='complete'];discord=[z for z in complete if z['holds_ms']['ml']!=z['holds_ms']['rule']]
 for z in complete:
  assert len(z['arms'])==2 and all(len(a['trials'])==24 for a in z['arms'])
  a,b=z['arms'];assert [(r['node'],r['payload_sha256']) for r in a['trials']]==[(r['node'],r['payload_sha256']) for r in b['trials']]
  assert all(r['hold_ms']==z['holds_ms'][a['arm']] for a in z['arms'] for r in a['trials'])
  assert z['holds_ms']['rule']==(22 if any(not r['first_ok'] for r in z['warmup']) else 0)
  assert z['holds_ms']['ml']==(22 if min(x['p_model'] for x in z['forecast_before_arms'].values())<.98 else 0)
 def test(v):
  # Exact sign randomization on paired first-loss count differences.
  diffs=[]
  for z in v:
   a={a['arm']:sum(not r['first_ok'] for r in a['trials']) for a in z['arms']}
   diffs.append(a['ml']-a['rule'])
  observed=abs(sum(diffs));nz=[x for x in diffs if x]
  pp=sum(abs(sum(x*y for x,y in zip(nz,signs)))>=observed for signs in itertools.product((-1,1),repeat=len(nz)))/(2**len(nz))
  return {'paired_first_loss_differences':diffs,'two_sided_sign_randomization_p':pp}
 rows=[r for z in complete for a in z['arms'] for r in a['trials']]
 scores={k:(sum((r[k]-int(r['first_ok']))**2 for r in rows)/len(rows) if rows else None) for k in ('p_model','p_rule','p_online')}
 ml={'status':m['status'],'pairs_complete':len(complete),'pairs_discordant':len(discord),'pairs_same':len(complete)-len(discord),'all':group(complete),'discordant':group(discord),'by_rate':{str(r):{'pairs':len([z for z in complete if z['rate_kbit']==r]),'discordant':len([z for z in discord if z['rate_kbit']==r]),'all':group([z for z in complete if z['rate_kbit']==r])} for r in (48,52)},'discordant_test':test(discord),'brier_all_complete_arms':scores,'captures_exact':sum(z.get('exact_match',False) for z in m['raw_captures']),'captures_attempted':len(m['raw_captures'])}
 return {'sram':sr,'ml':ml}
if __name__=='__main__':
 d=json.loads(F.read_text(encoding='utf-8'));print(json.dumps(summarize(d),indent=2))

