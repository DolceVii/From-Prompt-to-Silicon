"""Local command client using the adaptive controller mailbox."""
import argparse,json,os,pathlib,time,uuid,datetime
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--uid',required=True);p.add_argument('command',choices=['status','on','off','blink','stop','lcd-status','lcd-config','lcd-text','lcd-clock','predict']);p.add_argument('--interval-ms',type=int,default=500);p.add_argument('--lcd-kind',choices=['parallel','i2c'],default='i2c');p.add_argument('--address',type=lambda x:int(x,0),default=0);p.add_argument('--line1',default='');p.add_argument('--line2',default='');p.add_argument('--rate-kbit',type=int,default=48);a=p.parse_args()
    uid=bytes.fromhex(a.uid);assert len(uid)==11,'UID length must be 11 bytes'
    if a.command=='predict':
        if not 12<=a.rate_kbit<=100:raise ValueError('Rate must be 12-100 kbit/s')
        request={'uid':a.uid,'type':'ml','rate':a.rate_kbit}
    elif a.command.startswith('lcd-'):
        if a.command=='lcd-status':payload=bytes([0])
        elif a.command=='lcd-config':payload=bytes([1,1 if a.lcd_kind=='parallel' else 2,a.address])
        elif a.command=='lcd-text':payload=bytes([2])+a.line1.encode('ascii')[:16].ljust(16)+a.line2.encode('ascii')[:16].ljust(16)
        else:
            t=datetime.datetime.now();payload=bytes([3,t.day,t.month,t.year-2000,t.hour,t.minute,t.second])
        request={'uid':a.uid,'type':'lcd','payload':payload.hex()}
    else:
        action,arg={'status':(0,0),'on':(1,1),'off':(1,0),'blink':(2,a.interval_ms),'stop':(3,0)}[a.command]
        if action==2 and not 20<=arg<=10000:raise ValueError('Interval must be 20–10000 ms')
        request={'uid':a.uid,'action':action,'arg':arg}
    state=ROOT/'build/adaptive_state.json';active=json.loads(state.read_text(encoding='utf-8'))
    if active.get('status')!='active' or time.time()-state.stat().st_mtime>10:raise RuntimeError('Adaptive controller is not active')
    req=ROOT/'build/requests';res=ROOT/'build/responses';req.mkdir(exist_ok=True);res.mkdir(exist_ok=True)
    name=uuid.uuid4().hex;temp=req/(name+'.tmp');dest=req/(name+'.json');reply=res/(name+'.json')
    temp.write_text(json.dumps(request),encoding='utf-8');os.replace(temp,dest)
    deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        if reply.exists():
            result=json.loads(reply.read_text(encoding='utf-8'));reply.unlink();print(json.dumps(result,indent=2));return
        time.sleep(.1)
    dest.unlink(missing_ok=True);raise TimeoutError('GPIO command timed out')
if __name__=='__main__':main()
