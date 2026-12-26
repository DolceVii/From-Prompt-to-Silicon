
"""Reproduce E14 paired policy and held-out forecast metrics from actual data."""
import argparse,hashlib,math,random,json,statistics,itertools,pathlib,collections
def need(test,msg):
    if not test:raise ValueError(msg)
def quantile(v,p):return sorted(v)[math.ceil(len(v)*p)-1]
def median(v):return statistics.median(v)
def score(p,y):
    # Brier uses unclipped p. Log loss clips for finite scoring of fixed-point 0/1.
    q=min(.999,max(.001,p))
    return (p-y)**2,-(y*math.log(q)+(1-y)*math.log(1-q))
def mean(v):return statistics.fmean(v)
def paired_stats(vals):
    # Exact sign randomisation over paired blocks, exploratory, not individual-packet IID.
    vals=list(vals);obs=mean(vals);n=len(vals)
    signs=(mean(x*s for x,s in zip(vals,z)) for z in itertools.product((-1,1),repeat=n))
    p=sum(abs(x)>=abs(obs)-1e-12 for x in signs)/(2**n)
    rng=random.Random(1414);boot=sorted(mean(rng.choice(vals) for _ in vals) for _ in range(3000))
    return {'n':n,'mean_difference':obs,'median_difference':median(vals),'randomization_p_two_sided':p,'bootstrap95':[boot[74],boot[2924]],'values':vals}
def plan_payloads(seed,n,size):
    r=random.Random(seed);return [hashlib.sha256(r.randbytes(size)).hexdigest() for _ in range(n)]
def validate(d):
    pr=d['preregistered'];need(d['status']=='complete' and d['reconnected'],'Complete run and restored controller')
    schedule=pr['schedule'];expected=[(ss,p) for ss in schedule for p in ss['pairs']]
    need(len(schedule)==8 and len(expected)==16 and len(d['pairs'])==16,'32 matched blocks')
    need(len(d['sessions'])==8 and all(x['qualification']=='pass' and x['status']=='complete' for x in d['sessions']),'8 qualified sessions')
    counts={int(k):tuple(v) for k,v in pr['train_counts'].items()}
    rates=sorted({x['rate_kbit'] for x in schedule})
    post={(rate,n):[1+8*counts[rate][0]/counts[rate][1],1+8*(1-counts[rate][0]/counts[rate][1])] for rate in rates for n in (2,3)}
    sessions={x['session']:x for x in d['sessions']}
    for p,(ss,pl) in zip(d['pairs'],expected):
        rate=p['rate_kbit'];need(p['pair']==pl['pair'] and p['session']==ss['session'] and rate==ss['rate_kbit'] and p['split']==pl['split'] and p['order']==pl['order'] and p['status']=='complete','Preregistered pair/order/rate')
        warm=p['warmup'];need(len(warm)==pr['warmup_per_pair'] and [x['payload_sha256'] for x in warm]==plan_payloads(pl['warmup_seed'],len(warm),pr['payload_bytes']),'Warmup actual sequence')
        need(all(x['node']==2+j%2 and x['seq']==j and x['final_ok'] for j,x in enumerate(warm)),'Warmup delivery')
        ok,n=counts[rate];hist=sum(x['first_ok'] for x in warm);p_rule=(ok+hist+1)/(n+len(warm)+2)
        votes=sessions[p['session']]['votes'];need(all(0<=v['p_model']<=1 and v['cycles']>0 for v in votes.values()),'Actual on-device vote');forecasts={n:{'p_model':votes[str(n)]['p_model'],'p_rule':p_rule,'p_online':post[(rate,n)][0]/sum(post[(rate,n)])} for n in (2,3)}
        holds={'ml':22 if min(votes[str(n)]['p_model'] for n in (2,3))<.98 else 0,'rule':22 if hist<len(warm) else 0}
        need(p['holds_ms']==holds,'Hold decision uses shared prior')
        need(len(p['arms'])==2 and [a['arm'] for a in p['arms']]==pl['order'],'Paired arms')
        for arm in p['arms']:
            rows=arm['trials'];n=pr['logical_requests_per_arm'];need(arm['status']=='complete' and len(rows)==n and [x['payload_sha256'] for x in rows]==plan_payloads(pl['payload_seed'],n,pr['payload_bytes']),'Matched payloads')
            for j,x in enumerate(rows):
                need(x['seq']==j and x['node']==2+j%2 and x['payload_bytes']==pr['payload_bytes'] and x['hold_ms']==holds[arm['arm']],'Matched workload and hold')
                need(all(abs(x[k]-v)<1e-12 for k,v in forecasts[x['node']].items()),'Prediction from prior only')
                need(x['final_ok'] and 0<=x['retries']<=2 and (x['first_ok']==(x['retries']==0)) and x['slot_latency_ms']>=x['rtt_ms'],'Physical outcome fields')
            su=arm['summary'];need(su['offered']==len(rows) and su['first_losses']==sum(not x['first_ok'] for x in rows) and su['final_losses']==sum(not x['final_ok'] for x in rows) and su['retries']==sum(x['retries'] for x in rows),'Block aggregates')
            need(abs(su['goodput_Bps']-sum(x['payload_bytes']*x['final_ok'] for x in rows)/su['duration_s'])<.01,'Goodput recompute')
        if pl['split']=='adapt':
            for x in warm+[z for a in p['arms'] for z in a['trials']]:post[(rate,x['node'])][0 if x['first_ok'] else 1]+=1
    stored=d['online_posterior_frozen']
    need(all(all(abs(a-b)<1e-12 for a,b in zip(v,stored[str(rate)+'_Node'+str(n)])) for (rate,n),v in post.items()),'Heldout freeze')
    return post
def summarize(d):
    post=validate(d);pairs=d['pairs'];rates=sorted({p['rate_kbit'] for p in pairs})
    def arms_summary(pairs,arm):
        blocks=[next(a for a in p['arms'] if a['arm']==arm) for p in pairs]
        rows=[x for a in blocks for x in a['trials']];sec=sum(a['summary']['duration_s'] for a in blocks)
        return {'blocks':len(blocks),'requests':len(rows),'first_losses':sum(not x['first_ok'] for x in rows),'final_losses':sum(not x['final_ok'] for x in rows),'retries':sum(x['retries'] for x in rows),'median_rtt_ms':median([x['rtt_ms'] for x in rows]),'p95_rtt_ms':quantile([x['rtt_ms'] for x in rows],.95),'median_slot_latency_ms':median([x['slot_latency_ms'] for x in rows]),'goodput_Bps':sum(x['payload_bytes']*x['final_ok'] for x in rows)/sec,'offered_rps':len(rows)/sec,'held_requests':sum(x['hold_ms']>0 for x in rows),'overruns':sum(x['slot_late_ms']>5 for x in rows)}
    arms={a:arms_summary(pairs,a) for a in ('ml','rule')}
    byrate={str(rate):{a:arms_summary([p for p in pairs if p['rate_kbit']==rate],a) for a in ('ml','rule')} for rate in rates}
    comparisons={}
    for metric in ('first_losses','final_losses','median_rtt_ms','median_slot_latency_ms','goodput_Bps','offered_rps'):
        comparisons[metric]=paired_stats([arms_summary([p],'ml')[metric]-arms_summary([p],'rule')[metric] for p in pairs])
    predictions={}
    for split in ('adapt','heldout'):
        ps=[p for p in pairs if p['split']==split];rows=[x for p in ps for a in p['arms'] for x in a['trials']]
        vals={}
        for name in ('model','rule','online'):
            scores=[score(x['p_'+name],int(x['first_ok'])) for x in rows]
            vals[name]={'n':len(scores),'first_losses':sum(not x['first_ok'] for x in rows),'brier':mean([s[0] for s in scores]),'log_loss_clipped':mean([s[1] for s in scores])}
        predictions[split]=vals
    hs=[p for p in pairs if p['split']=='heldout']
    forecast_pairs={}
    for other in ('rule','online'):
        vals=[]
        for p in hs:
            rows=[x for a in p['arms'] for x in a['trials']]
            vals.append(mean(score(x['p_model'],int(x['first_ok']))[0]-score(x['p_'+other],int(x['first_ok']))[0] for x in rows))
        forecast_pairs[other]=paired_stats(vals)
    return {'arms':arms,'by_rate':byrate,'different_action_pairs':sum(p['holds_ms']['ml']!=p['holds_ms']['rule'] for p in pairs),'same_action_pairs':sum(p['holds_ms']['ml']==p['holds_ms']['rule'] for p in pairs),'paired_ml_minus_rule':comparisons,'prediction_scores':predictions,'heldout_paired_brier_model_minus':forecast_pairs,'predeclared_learning':'First 8 pairs adapt, final 8 held-out frozen; Brier unclipped, log loss clipped 0.001/0.999. Outcomes on same actual trials.','requalification_sessions':len(d['sessions']),'successful_blocks':2*len(pairs)}
def summarize_stress(d):
    pr=d['preregistered'];need(d['reconnected'],'Stress controller restored')
    planned=[p for ss in pr['schedule'] for p in ss['pairs']]
    need(len(planned)==8 and pr['slot_ms']==40,'Stress plan')
    counts={int(k):tuple(v) for k,v in pr['train_counts'].items()};prior=pr['frozen_before_stress']
    pairs=[];partial=[];allrows=[]
    for p,pl in zip(d['pairs'],planned):
        need(p['pair']==pl['pair'] and p['order']==pl['order'] and p['rate_kbit']==48,'Stress pair matched')
        warm=p['warmup'];need([x['payload_sha256'] for x in warm]==plan_payloads(pl['warmup_seed'],pr['warmup_per_pair'],pr['payload_bytes'])[:len(warm)],'Stress warmup sequence')
        if len(warm)!=pr['warmup_per_pair']:
            partial.append({'pair':p['pair'],'warmup_completed':len(warm),'arms':[]});continue
        hist=sum(x['first_ok'] for x in warm);train,n=counts[48];prob=(train+hist+1)/(n+len(warm)+2)
        for arm in p['arms']:
            rows=arm['trials'];need([x['payload_sha256'] for x in rows]==plan_payloads(pl['payload_seed'],pr['logical_requests_per_arm'],pr['payload_bytes'])[:len(rows)],'Stress payload prefix')
            for j,x in enumerate(rows):
                need(x['seq']==j and x['node']==2+j%2 and abs(x['p_rule']-prob)<1e-12,'Stress deterministic history')
                a,b=prior[str(x['node'])];need(abs(x['p_online']-a/(a+b))<1e-12,'Stress frozen challenger')
                need(x['hold_ms']==(22 if (hist<len(warm) and arm['arm']=='rule') or (x['p_model']<.98 and arm['arm']=='ml') else 0),'Stress hold')
                allrows.append(x)
        if p['status']=='complete':
            need(len(p['arms'])==2 and all(a['status']=='complete' and len(a['trials'])==pr['logical_requests_per_arm'] for a in p['arms']),'Complete stress paired blocks')
            pairs.append(p)
        else:partial.append({'pair':p['pair'],'warmup_completed':len(warm),'arms':[{'arm':a['arm'],'attempted':len(a['trials']),'terminal_losses':sum(not x['final_ok'] for x in a['trials'])} for a in p['arms']]})
    def a_summary(arm):
        blocks=[next(a for a in p['arms'] if a['arm']==arm) for p in pairs];rows=[x for a in blocks for x in a['trials']]
        if not rows:return None
        sec=sum(a['summary']['duration_s'] for a in blocks)
        return {'blocks':len(blocks),'requests':len(rows),'first_losses':sum(not x['first_ok'] for x in rows),'final_losses':sum(not x['final_ok'] for x in rows),'median_rtt_ms':median([x['rtt_ms'] for x in rows]),'median_slot_latency_ms':median([x['slot_latency_ms'] for x in rows]),'goodput_Bps':sum(x['payload_bytes']*x['final_ok'] for x in rows)/sec,'offered_rps':len(rows)/sec,'overruns':sum(x['slot_late_ms']>5 for x in rows)}
    preds={}
    paired_rows=[x for p in pairs for a in p['arms'] for x in a['trials']]
    for name in ('model','rule','online'):
        vals=[score(x['p_'+name],int(x['first_ok'])) for x in paired_rows]
        preds[name]={'n':len(vals),'brier':mean([x[0] for x in vals]) if vals else None,'log_loss_clipped':mean([x[1] for x in vals]) if vals else None}
    return {'status':d['status'],'completed_pairs':len(pairs),'partial':partial,'all_attempted_arm_requests':len(allrows),'all_terminal_losses':sum(not x['final_ok'] for x in allrows),'arms_complete_pairs_only':{a:a_summary(a) for a in ('ml','rule')},'different_action_pairs':sum(p['holds_ms']['ml']!=p['holds_ms']['rule'] for p in pairs),'prediction_scores_complete_pairs_only':preds}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=pathlib.Path);p.add_argument('--output',type=pathlib.Path);a=p.parse_args()
    d=json.loads(a.input.read_text(encoding='utf-8-sig'));r={'primary':summarize(d['primary']),'stress':summarize_stress(d['stress'])} if 'primary' in d else summarize(d)
    if a.output:a.output.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:print(json.dumps(r,ensure_ascii=False,indent=2))
