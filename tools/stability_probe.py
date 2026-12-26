"""Read-only health sampling through the live controller. Never opens serial itself."""
import argparse,json,os,pathlib,subprocess,sys,time
from mailbox_io import read_json
ROOT=pathlib.Path(__file__).resolve().parents[1]

def state():return read_json(ROOT/'build/adaptive_state.json')
def cmd(uid,action):return json.loads(subprocess.check_output([sys.executable,str(ROOT/'tools/nlpctl.py'),'--uid',uid,action],text=True,timeout=45))
def sample():
    s=state();row={'time':time.time(),'monotonic':time.monotonic(),'controller':s,'nodes':{}}
    if s.get('status')!='active':return row
    for uid in s['nodes']:
        d=cmd(uid,'describe');g=cmd(uid,'status');p=cmd(uid,'peer-status');lcd=next(x for x in d['resources'] if x['name']=='lcd.16x2');n={'descriptor':d,'gpio':g,'peer':p,'stack':cmd(uid,'rtc-stack')}; n['rtc']=cmd(uid,'rtc-status');n['observed_monotonic']=time.monotonic()
        if lcd['parameter0'] in (1,2):n['lcd']=cmd(uid,'lcd-status')
        row['nodes'][uid]=n
    return row

def counter_deltas(values):
    """16-bit counters wrap. A backwards jump larger than half-range is suspicious."""
    deltas=[(b-a)&0xffff for a,b in zip(values,values[1:])]
    return sum(deltas), any(d>32767 for d in deltas)

def uptime_continuous(sequence):
    if not all('rtc' in x and 'local_ms' in x['rtc'] and 'observed_monotonic' in x for x in sequence):return False
    for a,b in zip(sequence,sequence[1:]):
        expected=(b['observed_monotonic']-a['observed_monotonic'])*1000
        delta=(b['rtc']['local_ms']-a['rtc']['local_ms'])&0xffffffff
        if expected<=0 or abs(delta-expected)>max(5000,expected*.20):return False
    return True

def summarize(rows,seconds,*,stack_min=500,max_host_final_losses=0,require_rtc=False):
    valid=[r for r in rows if len(r.get('nodes',{}))==3 and r.get('controller',{}).get('status')=='active']
    errors=[r.get('error',r.get('controller',{}).get('status')) for r in rows if r not in valid]
    if len(valid)<2:return {'status':'insufficient_data','samples':len(rows),'valid':len(valid),'errors':errors,'screened_pass':False}
    first,last=valid[0],valid[-1]
    expected=set(first['nodes'])
    if any(set(r['nodes'])!=expected for r in valid):return {'status':'node_set_changed','samples':len(rows),'valid':len(valid),'errors':errors,'screened_pass':False}
    summary={'status':'complete','samples':len(rows),'valid':len(valid),'duration_s':round(last.get('monotonic',last['time'])-first.get('monotonic',first['time']),1),'requested_duration_s':seconds,'errors':errors,'nodes':{},'resets_detected':0,'min_stack_gap':2048,'bus_rates':sorted(set(r['controller'].get('bus_baud',0) for r in valid)),'usb_rates':sorted(set(r['controller'].get('usb_baud',0) for r in valid)),'controller_pids':sorted(set(r['controller'].get('pid',0) for r in valid))}
    for uid in first['nodes']:
        sequence=[r['nodes'][uid] for r in valid]
        n={}
        reset=False
        for key in ('sent','completed','failed','retries'):
            total,backward=counter_deltas([x['peer'][key] for x in sequence])
            n[('retry' if key=='retries' else key)+'_delta']=total
            reset|=backward
        # A stack snapshot is not the measured high-water mark. Missing
        # measurement or an implausible uptime discontinuity fails closed.
        watermark_complete=all('stack' in x and 'untouched_watermark' in x['stack'] for x in sequence)
        gap=min(x['stack']['untouched_watermark'] for x in sequence) if watermark_complete else 0
        uptime_ok=uptime_continuous(sequence)
        reset|=not uptime_ok
        n.update(reset_detected=reset,uptime_continuous=uptime_ok,stack_watermark_complete=watermark_complete,min_stack_gap=gap,
                 rtc_qualified_all=all(x.get('rtc',{}).get('quality') in (1,2) for x in sequence),peer_active_all=all(x['peer']['active']==1 for x in sequence),gpio_active_all=all(x['gpio']['mode']==2 for x in sequence))
        summary['resets_detected']+=int(reset)
        summary['min_stack_gap']=min(summary['min_stack_gap'],gap)
        if 'lcd' in sequence[0]:
            lcd=[x.get('lcd',{}) for x in sequence]
            n['lcd_ready_all']=all(x.get('ready')==1 and x.get('clock')==1 and x.get('error')==0 for x in lcd)
            n['lcd_failed_samples']=sum(x.get('ready')!=1 or x.get('error')!=0 for x in lcd)
            n['lcd_updates_delta']=counter_deltas([x['updates'] for x in lcd])[0] if all('updates' in x for x in lcd) else None
            n['lcd_error_samples']=[{'time':r['time'],'error':x.get('error'),'twi_status':x.get('twi_status'),'retries':x.get('retries')} for r,x in zip(valid,lcd) if x.get('ready')!=1 or x.get('error')!=0]
        summary['nodes'][uid]=n
    summary['last_controller']=last['controller']
    # A missing or reset counter must never silently become zero losses.
    controllers=[r['controller'] for r in valid]
    sessions={c.get('session_id') for c in controllers}
    totals=[c.get('total_lost') for c in controllers]
    complete=bool(len(sessions)==1 and None not in sessions and all(isinstance(t,dict) and {'usb','bus'}<=t.keys() and all(isinstance(v,int) and v>=0 for v in t.values()) for t in totals))
    if complete:
        complete=all(all(b.get(k,0)>=a.get(k,0) for k in a) for a,b in zip(totals,totals[1:]))
    summary['host_loss_counters_continuous']=complete
    summary['observed_final_losses_max']=max((sum(c.get('lost',{}).values()) for c in controllers),default=0)
    summary['host_final_losses_delta']=sum(totals[-1].values())-sum(totals[0].values()) if complete else None
    for field in ('total_received','total_raw_losses','total_recovered'):
        values=[c.get(field) for c in controllers]
        if complete and all(isinstance(v,dict) and all(isinstance(n,int) and n>=0 for n in v.values()) for v in values) and all(all(b.get(k,0)>=a[k] for k in a) for a,b in zip(values,values[1:])):
            summary[field+'_delta']={k:values[-1].get(k,0)-values[0].get(k,0) for k in set(values[-1])|set(values[0])}
        else:summary[field+'_delta']=None
    summary['acceptance_limits']={'max_host_final_losses':max_host_final_losses,'min_stack_gap':stack_min,'require_rtc':require_rtc}
    summary['peer_fail_ratio']=sum(n['failed_delta'] for n in summary['nodes'].values())/max(1,sum(n['sent_delta'] for n in summary['nodes'].values()))
    summary['screened_pass']=summary['duration_s']>=seconds*.95 and summary['resets_detected']==0 and len(valid)>=.9*len(rows) and summary['peer_fail_ratio']<=.005 and summary['min_stack_gap']>=stack_min and complete and summary['host_final_losses_delta']<=max_host_final_losses and all(n['peer_active_all'] and n['gpio_active_all'] and n.get('lcd_ready_all',True) and (n.get('lcd_updates_delta',1) or 0)>0 and (not require_rtc or n['rtc_qualified_all']) for n in summary['nodes'].values())
    return summary

def final_sample_due(sample_started,deadline):
    # The sampled counter interval begins when a sample starts, not when it finishes.
    return sample_started>=deadline

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--minutes',type=float,default=30);p.add_argument('--interval',type=int,default=60);p.add_argument('--output',required=True);p.add_argument('--stack-min',type=int,default=500);p.add_argument('--max-host-final-losses',type=int,default=0);p.add_argument('--require-rtc',action='store_true');a=p.parse_args();
    if a.stack_min<=0 or a.max_host_final_losses<0:p.error('Invalid acceptance limits')
    out=pathlib.Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);start=time.monotonic();end=start+a.minutes*60;rows=[]
    while True:
        t=time.monotonic()
        try:row=sample()
        except Exception as e:row={'time':time.time(),'error':str(e)}
        rows.append(row)
        with out.open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
        print('sample',len(rows),'nodes',len(row.get('nodes',{})),'status',row.get('controller',{}).get('status',row.get('error')),flush=True)
        if final_sample_due(t,end):break
        time.sleep(max(0,min(end-time.monotonic(),a.interval-(time.monotonic()-t))))
    summary=summarize(rows,a.minutes*60,stack_min=a.stack_min,max_host_final_losses=a.max_host_final_losses,require_rtc=a.require_rtc);out.with_suffix('.summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
