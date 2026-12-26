"""Capability-driven structured tool interface for an external AI agent.
No model provider dependency; never invents or assumes a node's peripherals.
"""
import argparse,json,pathlib,subprocess,sys,time
ROOT=pathlib.Path(__file__).resolve().parents[1]

def state():
    p=ROOT/'build/adaptive_state.json';s=json.loads(p.read_text(encoding='utf-8'))
    if s.get('status') not in ('active','degraded') or time.time()-p.stat().st_mtime>15:raise RuntimeError('Adaptive link is not active')
    return s

def invoke(uid,command,*extra):
    r=json.loads(subprocess.check_output([sys.executable,str(ROOT/'tools/nlpctl.py'),'--uid',uid,command,*map(str,extra)],text=True));
    if r.get('status')!=0:raise RuntimeError(str(r))
    return r

def inventory():
    s=state();return {'schema':1,'port':s['port'],'usb_baud':s['usb_baud'],'bus_baud':s['bus_baud'],'degraded':bool(s.get('degraded')),'missing_nodes':s.get('missing_nodes',[]),'expected_nodes':s.get('expected_nodes',s['nodes']),'nodes':[invoke(uid,'describe') for uid in s['nodes']]}

# Action ordering is defined by the resource's protocol action bitmask.
ACTIONS={'gpio.d4':['status','set','blink','stop'],'lcd.16x2':['status','configure','text','clock'],'ml.link':['predict'],'peer.task':['status','start','stop'],'rtc.time':['status'],'mem.shared':['info','open','read','cas']}

def resolve(inv,req):
    name=req['resource'];action=req['action'];choices=ACTIONS.get(name,[])
    if action not in choices:raise ValueError('Unknown resource action')
    matches=[]
    for node in inv['nodes']:
        if req.get('uid') and node['uid']!=req['uid']:continue
        for resource in node['resources']:
            if resource['name']!=name or not resource['available'] or not resource['actions']&(1<<choices.index(action)):continue
            if req.get('parameter0') is not None and resource['parameter0']!=req['parameter0']:continue
            if action not in ('status','configure') and not resource['ready']:continue
            matches.append((node,resource))
    if name=='rtc.time' and action=='status' and not req.get('uid') and req.get('parameter0') is None:
        physical=[x for x in matches if x[1].get('parameter1')==1]
        if len(physical)==1:return physical[0]
    if len(matches)!=1:raise ValueError('Select exactly one compatible resource; candidates: '+str([x[0]['uid'] for x in matches]))
    return matches[0]

def call(req):
    inv=inventory();node,res=resolve(inv,req);uid=node['uid'];name=req['resource'];action=req['action']
    if name=='gpio.d4':
        if action=='set':
            if req.get('value') not in (0,1):raise ValueError('value must be 0 or 1')
            return invoke(uid,'on' if req['value'] else 'off')
        if action=='blink':return invoke(uid,'blink','--interval-ms',int(req['interval_ms']))
        return invoke(uid,action)
    if name=='lcd.16x2':
        if action=='text':return invoke(uid,'lcd-text','--line1',req['line1'],'--line2',req['line2'])
        if action=='configure':
            if req.get('kind') not in ('i2c','parallel'):raise ValueError('Explicit LCD hardware kind is required')
            return invoke(uid,'lcd-config','--lcd-kind',req['kind'],'--address',int(req.get('address',0)))
        return invoke(uid,'lcd-'+action)
    if name=='ml.link':return invoke(uid,'predict','--rate-kbit',int(req['rate_kbit']))
    if name=='rtc.time':return invoke(uid,'rtc-status')
    if name=='mem.shared':
        if action=='info':return invoke(uid,'sm-info')
        if action=='open':
            args=['--proposal',int(req['proposal'])] if 'proposal' in req else []
            return invoke(uid,'sm-open',*args)
        args=['--epoch',int(req['epoch']),'--block',int(req['block']),'--offset',int(req.get('offset',0))]
        if action=='read':return invoke(uid,'sm-read',*args,'--length',int(req.get('length',32)))
        if action=='cas':return invoke(uid,'sm-cas',*args,'--version',int(req['version']),'--data-hex',req['data_hex'])

    if name=='peer.task':
        if action=='start':return invoke(uid,'peer-start','--worker',req['worker'],'--rate-kbit',int(req['rate_kbit']),'--interval-ms',int(req['interval_ms']))
        return invoke(uid,'peer-'+action)
    raise ValueError('Unsupported resource')

def schema():
    return {'tools':[{'type':'function','name':'nlp_inventory','description':'Discover actual node resources and readiness','parameters':{'type':'object','properties':{},'additionalProperties':False}},{'type':'function','name':'nlp_call','description':'Invoke a typed action on a discovered resource. Query inventory first; supply UID when ambiguous. Never assume a peripheral is connected.','parameters':{'type':'object','properties':{'uid':{'type':'string'},'parameter0':{'type':'integer'},'resource':{'type':'string','enum':list(ACTIONS)},'action':{'type':'string'},'value':{'type':'integer','enum':[0,1]},'interval_ms':{'type':'integer'},'rate_kbit':{'type':'integer'},'kind':{'type':'string','enum':['parallel','i2c']},'address':{'type':'integer'},'line1':{'type':'string'},'line2':{'type':'string'},'worker':{'type':'string'},'epoch':{'type':'integer','minimum':1,'maximum':4294967295},'proposal':{'type':'integer','minimum':1,'maximum':4294967295},'block':{'type':'integer','minimum':0,'maximum':1},'offset':{'type':'integer','minimum':0,'maximum':31},'length':{'type':'integer','minimum':1,'maximum':32},'version':{'type':'integer','minimum':0,'maximum':4294967295},'data_hex':{'type':'string'}},'required':['resource','action'],'additionalProperties':False}}],'actions':ACTIONS}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True);sub.add_parser('inventory');sub.add_parser('schema');c=sub.add_parser('call');c.add_argument('--json',required=True);a=p.parse_args();out=inventory() if a.command=='inventory' else schema() if a.command=='schema' else call(json.loads(a.json));print(json.dumps(out,indent=2,ensure_ascii=True))
if __name__=='__main__':main()
