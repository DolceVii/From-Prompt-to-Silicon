
"""Preregistered E14: runtime TinyML vs deterministic recent-history rule.
Matched physical blocks, online host challenger trained only on first traversal.
"""
from pathlib import Path
import sys,time,json,subprocess,random,hashlib,csv,math,statistics,argparse
ROOT=Path.home()/'Documents/NLP-BUS'
sys.path.insert(0,str(ROOT/'tools'))
import serial
from updater import Link,stop_adaptive_session
from adaptive_link import configure,baseline,send,RENEW,peer_request,gpio_request,lcd_request,ml_request,describe_request
from rtc_time import rtc_state_request,rtc_stack_request
from queue_diagnostics import queue_diag_request
from nlp_trace import capture
from speed_probe import echo
from mailbox_io import read_json,write_json
parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',required=True);parser.add_argument('--revision',type=int,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--mode',choices=['primary','stress','review'],default='primary');parser.add_argument('--prior',type=Path);parser.add_argument('--confirm-rate-changes',action='store_true');args=parser.parse_args()
if not args.confirm_rate_changes:parser.error('Explicit permission to stop/restart controller and change qualified rates required')
if args.mode=='stress' and args.prior is None:parser.error('Stress requires completed primary result as --prior')
P=args.output;P.parent.mkdir(parents=True,exist_ok=True)
meta={i:read_json(ROOT/f'private/node{i}/installed.json') for i in (1,2,3)}
uid={i:bytes.fromhex(m['uid']) for i,m in meta.items()}
assert all(m['app_version']==args.revision for m in meta.values())
rates=[12,24,36,48];rng=random.Random(2814);rng.shuffle(rates)
# Two traversals, each four rates; two paired repetitions per rate, balanced AB/BA.
plan=[]
for traversal,order in enumerate((rates,list(reversed(rates)))):
 for rate in order:
  first=rng.randrange(2)
  pairs=[]
  for j in range(2):
   pair=len(plan)*2+j;arm=['ml','rule'] if (first+j)%2==0 else ['rule','ml']
   pairs.append({'pair':pair,'order':arm,'payload_seed':rng.randrange(2**32),'warmup_seed':rng.randrange(2**32),'split':'adapt' if traversal==0 else 'heldout'})
  plan.append({'session':len(plan),'rate_kbit':rate,'pairs':pairs})
if args.mode=='stress':
 rates=[48];rng=random.Random(28140)
 plan=[{'session':0,'rate_kbit':48,'pairs':[{'pair':i,'order':['ml','rule'] if i%2==0 else ['rule','ml'],'payload_seed':rng.randrange(2**32),'warmup_seed':rng.randrange(2**32),'split':'stress_holdout'} for i in range(8)]}]
if args.mode=='review':
 # Both strata specified before observation. At 48k, burst history can drive rule hold.
 # At 52k, frozen ML may hold even if the previous eight transmissions succeed.
 rates=[48,52];rng=random.Random(28142)
 plan=[]
 for session,(rate,slots,n) in enumerate(((48,40,12),(52,150,8))):
  plan.append({'session':session,'rate_kbit':rate,'slot_ms':slots,'pairs':[{'pair':len(plan)*100+i,'order':['ml','rule'] if i%2==0 else ['rule','ml'],'payload_seed':rng.randrange(2**32),'warmup_seed':rng.randrange(2**32),'split':'review_heldout'} for i in range(n)]})
train={}
with (ROOT/'ml/link_measurements.csv').open() as f:
 for row in csv.DictReader(f):
  if row['split']=='train':train[int(row['rate_kbit'])]=(int(row['ok']),int(row['total']))
prior={rate:(1+8*train[rate][0]/train[rate][1],1+8*(1-train[rate][0]/train[rate][1])) for rate in rates}
post={(rate,n):list(prior[rate]) for rate in rates for n in (2,3)}
if args.mode=='stress':
 main=read_json(args.prior);main=main.get('primary',main);assert main['status']=='complete' and main['reconnected']
 post={(48,n):list(main['online_posterior_frozen']['48_Node'+str(n)]) for n in (2,3)}
SLOT=.040 if args.mode=='stress' else .200;PAYLOAD=48;ATTEMPT_TIMEOUT=.35;ARM_N=24;WARM_N=8
prereg={'revision':'app-v'+str(args.revision),'seed':28140 if args.mode=='stress' else 2814,'schedule':plan,'slot_ms':round(SLOT*1000),'payload_bytes':48,'warmup_per_pair':8,'logical_requests_per_arm':24,'retry_limit':2,'attempt_timeout_ms':350,
 'ml_policy':'Frozen on-device rate-only probability; hold 22 ms if p_success < 0.98, else 0.',
 'rule_policy':'Deterministic hold 22 ms iff at least one of the shared 8 immediately preceding warmup attempts failed, else 0. Forecast uses train counts + shared warmup, Laplace smoothing.',
 'challenger':'Host beta-binomial rate/node, 8 effective prior samples from original train only; update only after each completed paired adapt block; freeze entirely for heldout traversal, no future leakage. No deployment.',
 'train_counts':{str(k):list(v) for k,v in train.items()},'training_csv_sha256':hashlib.sha256((ROOT/'ml/link_measurements.csv').read_bytes()).hexdigest(),
 'stop_rule':'Unexpected terminal loss, failed qualification, loss of RTC/service, or watermark<200 stops this run; preserve incomplete trial, restore baseline and controller. Recovered first losses measured.',
 'diagnostic_boundary':'Renew before each read-only snapshot node. Preserve each unqualified RTC sample; pause at boundary and retry at most 3 times (1.5s between), stop on persistent or structural mismatch. Prior incomplete run retained separately.',
 'rtc_peer_led_lcd':'Active. Same physical arrangement, no pause or calendar write. Same offered slots, payload, node order within paired arms. Same shared preceding warmup for both.'}
if args.mode=='review':
 prereg.update(seed=28142,slot_ms=None,per_session_slots_ms=[40,150],max_pairs=20,analysis='Report every attempted pair including same decisions; conditional contrast only in discordant pairs (decision from pre-arm data). No hold is the zero-delay policy arm. Beta forecast is a separate frozen prediction baseline; not a treatment. No causal claim for same-action pairs. At 52k qualification required; stop and restore on terminal failure, no firmware change.',challenger='Prior frozen from original training counts only; no review-session updates or deployment.')
if args.mode=='stress':prereg.update(challenger='Frozen before separate 48k stress from primary adaptation traversal; no stress updates or deployment.',frozen_before_stress={str(n):post[(48,n)] for n in (2,3)},exploratory='8 pairs at nominal 25 logical requests/s (1200 useful B/s offered). Sequential actual offered and overrun measured, not claimed fixed throughput.')
write_json(P.with_suffix('.preregistered.json'),prereg)
R={'status':'running','preregistered':prereg,'sessions':[],'pairs':[],'raw_captures':[]}
def save():write_json(P,R)
save()
def clean(t):
 for i,u in uid.items():t=t.replace(u.hex(),f'Node{i}').replace(u.hex().upper(),f'Node{i}')
 return t
def renew(s):send(s,RENEW);time.sleep(.065)
def get_snap(l,rate,phase):
 out=[]
 for n,u in uid.items():
  for attempt in range(1,4):
   renew(l.serial)
   g=gpio_request(l,u,0,0);p=peer_request(l,u,b'\0');r=rtc_state_request(l,u);lcd=lcd_request(l,u,b'\0');st=rtc_stack_request(l,u)
   row={'node':n,'quality':r['quality'],'peer_completed':p['completed'],'peer_failed':p['failed'],'peer_active':p['active'],'gpio_mode':g['mode'],'lcd_ready':lcd['ready'],'stack':st['untouched_watermark'],'bus_baud':describe_request(l,u)['bus_baud']}
   R.setdefault('snapshot_observations',[]).append({'phase':phase,'rate_kbit':rate,'attempt':attempt,**row});save()
   if not (g['mode']==2 and p['active'] and (n==1 or lcd['ready']) and st['untouched_watermark']>=200 and abs(row['bus_baud']-rate*1000)<=2000):
    raise RuntimeError('Snapshot structural condition failed: '+str(row))
   if r['quality']==(1 if n==1 else 2):out.append(row);break
   # Pause workload at the diagnostic boundary; record the unqualified sample.
   # A transient clock lock failure is not hidden or treated as a good sample.
   if attempt==3:raise RuntimeError('Persistent RTC quality mismatch: '+str(row))
   time.sleep(1.5)
 return out
def payloads(seed,count):
 rg=random.Random(seed);return [rg.randbytes(PAYLOAD) for _ in range(count)]
def trials(l,rows,payloads_list,hold_ms,forecasts=None):
 start=time.monotonic()
 for j,p in enumerate(payloads_list):
  n=2+j%2;planned=start+j*SLOT
  time.sleep(max(0,planned+hold_ms/1000-time.monotonic()))
  t=time.monotonic();first=echo(l,uid[n],p,ATTEMPT_TIMEOUT);first_elapsed=(time.monotonic()-t)*1000;ok=first;retries=0
  if not ok:
   for _ in range(2):
    time.sleep(.018);retries+=1;ok=echo(l,uid[n],p,ATTEMPT_TIMEOUT)
    if ok:break
  end=time.monotonic()
  row={'seq':j,'node':n,'payload_bytes':len(p),'payload_sha256':hashlib.sha256(p).hexdigest(),'first_ok':bool(first),'final_ok':bool(ok),'retries':retries,'first_rtt_ms':round(first_elapsed,3),'rtt_ms':round((end-t)*1000,3),'slot_latency_ms':round((end-planned)*1000,3),'slot_late_ms':round(max(0,(t-planned)*1000-hold_ms),3),'hold_ms':hold_ms}
  if forecasts:row.update(forecasts[n])
  rows.append(row)
  if not ok:save();raise RuntimeError('Terminal echo failure, preserved and stopped')
  # Persist every 8 events so a partial block remains visible.
  if (j+1)%8==0:save()
 end=time.monotonic()
 time.sleep(max(0,start+len(payloads_list)*SLOT-end))
 elapsed=time.monotonic()-start
 return {'duration_s':round(elapsed,6),'offered':len(rows),'first_losses':sum(not x['first_ok'] for x in rows),'final_losses':sum(not x['final_ok'] for x in rows),'retries':sum(x['retries'] for x in rows),'delivered':sum(x['final_ok'] for x in rows),'goodput_Bps':round(sum(x['final_ok']*x['payload_bytes'] for x in rows)/elapsed,3),'offered_rps':round(len(rows)/elapsed,4),'overruns':sum(x['slot_late_ms']>5 for x in rows)}
stopped=False;s=None;l=None
try:
 st=read_json(ROOT/'build/adaptive_state.json');assert st['status']=='active' and len(st['nodes'])==3 and st['port'].upper()==args.port.upper()
 stop_adaptive_session(args.port);stopped=True;s=serial.Serial(args.port,250000,timeout=.025,write_timeout=2);l=Link(s);time.sleep(2)
 for session in plan:
  rate=session['rate_kbit']
  if args.mode=='review':SLOT=session['slot_ms']/1000
  if session['session']>0:baseline(s,l,wait=True)
  found=l.discover(4);assert all(found.get(u.hex())=='application' for u in uid.values())
  ss={'session':session['session'],'rate_kbit':rate,'qualification':'running','split':session['pairs'][0]['split']};R['sessions'].append(ss);save()
  report={};uok,bok=configure(s,l,uid[1],[uid[2],uid[3]],rate*1000,500000,found=found,report=report)
  ss['qualification']='pass' if uok and bok else 'fail';ss['qualified_nodes']=2 if bok else sum(report.get('remote',{}).values());save()
  if not uok or not bok:raise RuntimeError('Rate qualification failed at '+str(rate))
  renew(s);ss['before']=get_snap(l,rate,'before_session_'+str(session['session']))
  votes={}
  for n in (2,3):
   q=ml_request(l,uid[n],rate);assert q['status']==0 and q['model']==1
   votes[n]={'p_model':q['probability_permille']/1000,'cycles':q['cycles'],'recommendation':q['recommended_kbit']}
  ss['votes']={str(n):v for n,v in votes.items()};save()
  for p in session['pairs']:
   # Shared warmup known before either arm. Both arms receive identical history and payloads.
   renew(s);pair={'pair':p['pair'],'session':session['session'],'rate_kbit':rate,'split':p['split'],'order':p['order'],'warmup':[],'arms':[],'status':'running'}
   R['pairs'].append(pair);save()
   pair['warmup_summary']=trials(l,pair['warmup'],payloads(p['warmup_seed'],WARM_N),0)
   hist=sum(x['first_ok'] for x in pair['warmup']);ok,ntrain=train[rate]
   prob_rule=(ok+hist+1)/(ntrain+WARM_N+2)
   forecasts={n:{'p_model':votes[n]['p_model'],'p_rule':prob_rule,'p_online':post[(rate,n)][0]/sum(post[(rate,n)])} for n in (2,3)}
   pair['forecast_before_arms']={str(n):v for n,v in forecasts.items()}
   holds={'ml':22 if min(votes[n]['p_model'] for n in (2,3))<.98 else 0,'rule':22 if hist<WARM_N else 0}
   pair['holds_ms']=holds
   for arm in p['order']:
    renew(s);row={'arm':arm,'status':'running','trials':[]};pair['arms'].append(row);save()
    row['summary']=trials(l,row['trials'],payloads(p['payload_seed'],ARM_N),holds[arm],forecasts)
    row['status']='complete';save()
   # Strict chronological split. Update only after both arms of adapt pair.
   if p['split']=='adapt':
    for z in pair['warmup']+[x for a in pair['arms'] for x in a['trials']]:
     post[(rate,z['node'])][0 if z['first_ok'] else 1]+=1
   pair['status']='complete';save()
  renew(s);ss['after']=get_snap(l,rate,'after_session_'+str(session['session']));ss['status']='complete';save()
 R['online_posterior_frozen']={str(rate)+'_Node'+str(n):post[(rate,n)] for rate in rates for n in (2,3)}
 # Finish at known 48k; capture safe broadcasts (not assay traffic) and restore controller.
 baseline(s,l,wait=True);found=l.discover(4);assert all(configure(s,l,uid[1],[uid[2],uid[3]],48000,500000,found=found))
 for word in ((b'LOAD',b'RULE',b'ML') if args.mode in ('stress','review') else (b'ML',b'RULE',b'BETA')):
  for trial in range(2):
   renew(s)
   try:z=capture(s,l,uid[3],word)
   except Exception as e:z={'word':word.decode(),'exact_match':False,'error':clean(str(e))}
   z['trial']=trial;R['raw_captures'].append(z);save()
   if z.get('exact_match'):break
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
    if st.get('pid')==pr.pid and st.get('status')=='active' and len(st.get('nodes',[]))==3:R['reconnected']=True;R['post_rates']=[st['usb_baud'],st['bus_baud']];break
    if pr.poll() is not None:break
    time.sleep(1)
   if not R['reconnected']:R['status']='restore_failed'
  except Exception as e:R['status']='restore_failed';R['reconnect_error']=clean(str(e))
 save()
print(json.dumps({k:R.get(k) for k in ('status','reconnected','error','release_error','reconnect_error')}))
