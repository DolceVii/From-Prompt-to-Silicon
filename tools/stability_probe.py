"""Read-only health sampling through the live controller. Never opens serial itself."""
import argparse,json,os,pathlib,subprocess,sys,time
from mailbox_io import read_json
ROOT=pathlib.Path(__file__).resolve().parents[1]

def state():return read_json(ROOT/'build/adaptive_state.json')
def cmd(uid,action):return json.loads(subprocess.check_output([sys.executable,str(ROOT/'tools/nlpctl.py'),'--uid',uid,action],text=True,timeout=45))
def sample():
    s=state();row={'time':time.time(),'controller':s,'nodes':{}}
    if s.get('status')!='active':return row
    for uid in s['nodes']:
        d=cmd(uid,'describe');g=cmd(uid,'status');p=cmd(uid,'peer-status');lcd=next(x for x in d['resources'] if x['name']=='lcd.16x2');n={'descriptor':d,'gpio':g,'peer':p}
        if lcd['parameter0'] in (1,2):n['lcd']=cmd(uid,'lcd-status')
        row['nodes'][uid]=n
    return row

def counter_deltas(values):
    """16-bit counters wrap. A backwards jump larger than half-range is suspicious."""
    deltas=[(b-a)&0xffff for a,b in zip(values,values[1:])]
    return sum(deltas), any(d>32767 for d in deltas)

def summarize(rows,seconds):
    valid=[r for r in rows if len(r.get('nodes',{}))==3]
    errors=[r.get('error',r.get('controller',{}).get('status')) for r in rows if len(r.get('nodes',{}))!=3]
    if len(valid)<2:return {'status':'insufficient_data','samples':len(rows),'valid':len(valid),'errors':errors}
    first,last=valid[0],valid[-1]
    expected=set(first['nodes'])
    if any(set(r['nodes'])!=expected for r in valid):return {'status':'node_set_changed','samples':len(rows),'valid':len(valid),'errors':errors,'screened_pass':False}
    summary={'status':'complete','samples':len(rows),'valid':len(valid),'duration_s':round(last['time']-first['time'],1),'requested_duration_s':seconds,'errors':errors,'nodes':{},'resets_detected':0,'min_stack_gap':2048,'bus_rates':sorted(set(r['controller'].get('bus_baud',0) for r in valid)),'usb_rates':sorted(set(r['controller'].get('usb_baud',0) for r in valid)),'controller_pids':sorted(set(r['controller'].get('pid',0) for r in valid))}
    for uid in first['nodes']:
        sequence=[r['nodes'][uid] for r in valid]
        n={}
        reset=False
        for key in ('sent','completed','failed','retries'):
            total,backward=counter_deltas([x['peer'][key] for x in sequence])
            n[('retry' if key=='retries' else key)+'_delta']=total
            reset|=backward
        gap=min(x['descriptor']['stack_gap_snapshot'] for x in sequence)
        n.update(reset_detected=reset,min_stack_gap=gap,peer_active_all=all(x['peer']['active']==1 for x in sequence),gpio_active_all=all(x['gpio']['mode']==2 for x in sequence))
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
    summary['observed_final_losses_max']=max(sum(r['controller'].get('lost',{}).values()) for r in valid)
    summary['peer_fail_ratio']=sum(n['failed_delta'] for n in summary['nodes'].values())/max(1,sum(n['sent_delta'] for n in summary['nodes'].values()))
    summary['screened_pass']=summary['duration_s']>=seconds*.95 and summary['resets_detected']==0 and len(valid)>=.9*len(rows) and summary['peer_fail_ratio']<=.005 and summary['min_stack_gap']>=500 and all(n['peer_active_all'] and n['gpio_active_all'] and n.get('lcd_ready_all',True) and (n.get('lcd_updates_delta',1) or 0)>0 for n in summary['nodes'].values())
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--minutes',type=float,default=30);p.add_argument('--interval',type=int,default=60);p.add_argument('--output',required=True);a=p.parse_args();out=pathlib.Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);start=time.monotonic();end=start+a.minutes*60;rows=[]
    while True:
        t=time.monotonic()
        try:row=sample()
        except Exception as e:row={'time':time.time(),'error':str(e)}
        rows.append(row)
        with out.open('a',encoding='utf-8') as f:f.write(json.dumps(row)+'\n')
        print('sample',len(rows),'nodes',len(row.get('nodes',{})),'status',row.get('controller',{}).get('status',row.get('error')),flush=True)
        if time.monotonic()>=end:break
        time.sleep(max(0,min(end-time.monotonic(),a.interval-(time.monotonic()-t))))
    summary=summarize(rows,a.minutes*60);out.with_suffix('.summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2),flush=True)
if __name__=='__main__':main()
