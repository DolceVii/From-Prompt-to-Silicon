"""Adaptive host session: verified fast rates, health checks, and safe rollback.
The controller holds the USB port while running; stop it before firmware updates.
"""
import argparse,collections,json,os,pathlib,random,struct,time,serial
from updater import Link,make_frame
from speed_probe import BUS_RATE,USB_RATE,echo,check
RENEW=0x23
RELEASE=0x24
BUS_RATES=(56000,48000,36000,24000,12000)
USB_RATES=(1000000,500000,250000)
ROOT=pathlib.Path(__file__).resolve().parents[1]
STATE=ROOT/'build'/'adaptive_state.json'
STOP=ROOT/'build'/'adaptive_stop'

def state(**values):
    STATE.parent.mkdir(exist_ok=True);data={'pid':os.getpid(),'updated_at':time.strftime('%Y-%m-%dT%H:%M:%S%z'),**values}
    temp=STATE.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2),encoding='utf-8');os.replace(temp,STATE)

def send(s,op,uid=bytes(11),payload=b''):
    s.write(make_frame(op,uid,payload));s.flush()

def baseline(s,l,wait=True):
    try:send(s,RELEASE)
    except serial.SerialException:pass
    if wait:time.sleep(12.6)
    s.baudrate=250000;l.decoder.buf.clear();s.reset_input_buffer()

def configure(s,l,gateway,remote,bus_baud,usb_baud):
    found=l.discover(3)
    if not all(found.get(u.hex())=='application' for u in [gateway]+remote):raise RuntimeError('Baseline discovery failed: '+str(found))
    send(s,BUS_RATE,payload=struct.pack('<H',round(16000000/bus_baud)));time.sleep(.35)
    div=16000000//(8*usb_baud)-1;send(s,USB_RATE,gateway,bytes([div]));ack=False
    for op,src,p in l.listen(time.monotonic()+.06):
        if op==USB_RATE|0x80 and src==gateway and p==bytes([div]):ack=True;break
    time.sleep(.15);s.baudrate=usb_baud;l.decoder.buf.clear();s.reset_input_buffer()
    if not ack:return False,False
    local=check(l,gateway,20,64,.1,501);remote_checks=[check(l,u,12,48,.25,510+n) for n,u in enumerate(remote)]
    print('Qualification',usb_baud,bus_baud,local,remote_checks,flush=True)
    return local['ok']==local['sent'],all(x['ok']==x['sent'] for x in remote_checks)

def gpio_request(link,uid,action,arg):
    payload=struct.pack('<BBH',action,4,arg)
    for _ in range(3):
        send(link.serial,0x30,uid,payload)
        for op,src,data in link.listen(time.monotonic()+.5):
            if op==0xb0 and src==uid and len(data)==8:
                status,pin,mode,value,period,edges=struct.unpack('<BBBBHH',data)
                return {'uid':uid.hex(),'status':status,'pin':pin,'mode':mode,'value':value,'interval_ms':period,'edges':edges}
    raise TimeoutError('No valid GPIO response')

def lcd_request(link,uid,payload):
    for _ in range(3):
        send(link.serial,0x31,uid,payload)
        for op,src,data in link.listen(time.monotonic()+.5):
            if op==0xb1 and src==uid and len(data) in (14,16):
                status,kind,ready,address,error,clock,updates,day,month,year,hour,minute,second=struct.unpack('<BBBBBBHBBBBBB',data[:14])
                return {'uid':uid.hex(),'status':status,'kind':kind,'ready':ready,'address':address,'error':error,'clock':clock,'updates':updates,'date':[day,month,2000+year],'time':[hour,minute,second],'twi_status':data[14] if len(data)==16 else None,'retries':data[15] if len(data)==16 else None}
    raise TimeoutError('No valid LCD response')

def ml_request(link,uid,rate):
    for _ in range(3):
        send(link.serial,0x40,uid,bytes([rate]))
        for op,src,data in link.listen(time.monotonic()+.5):
            if op==0xc0 and src==uid and len(data)==8:
                status,r,permille,recommend,model,cycles=struct.unpack('<BBHBBH',data)
                if r==rate:return {'uid':uid.hex(),'status':status,'rate_kbit':r,'probability_permille':permille,'recommended_kbit':recommend,'model':model,'cycles':cycles,'elapsed_us':cycles/16}
    raise TimeoutError('No valid TinyML response')

def service_requests(link,allowed):
    folder=ROOT/'build'/'requests';out=ROOT/'build'/'responses'
    folder.mkdir(exist_ok=True);out.mkdir(exist_ok=True)
    for p in list(folder.glob('*.json'))[:3]:
        result={}
        try:
            req=json.loads(p.read_text(encoding='utf-8'));uid=bytes.fromhex(req['uid'])
            if uid not in allowed:raise ValueError('Unknown UID')
            if req.get('type')=='ml':
                rate=int(req['rate']);
                if not 12<=rate<=100:raise ValueError('Rate must be 12-100 kbit/s')
                result=ml_request(link,uid,rate)
            elif req.get('type')=='lcd':
                payload=bytes.fromhex(req['payload']);action=payload[0] if payload else -1
                if (action,len(payload)) not in ((0,1),(1,3),(2,33),(3,7)):raise ValueError('Invalid LCD request')
                result=lcd_request(link,uid,payload)
            else:
                action=int(req['action']);arg=int(req['arg'])
                if action not in (0,1,2,3) or not 0<=arg<=10000:raise ValueError('Invalid GPIO request')
                result=gpio_request(link,uid,action,arg)
        except Exception as e:result={'error':str(e)}
        dest=out/p.name;temp=dest.with_suffix('.tmp');temp.write_text(json.dumps(result),encoding='utf-8');os.replace(temp,dest);p.unlink()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',required=True);p.add_argument('--gateway',required=True);p.add_argument('--remote',required=True,nargs='+');p.add_argument('--duration',type=int,default=0);p.add_argument('--start-bus',type=int,choices=BUS_RATES,default=48000);p.add_argument('--start-usb',type=int,choices=USB_RATES,default=500000);args=p.parse_args()
    gateway=bytes.fromhex(args.gateway);remote=[bytes.fromhex(x) for x in args.remote];bi=BUS_RATES.index(args.start_bus);ui=USB_RATES.index(args.start_usb);started=time.monotonic();rng=random.Random(0x4e4c50)
    state(status='starting',port=args.port);STOP.unlink(missing_ok=True)
    with serial.Serial(args.port,250000,timeout=.015,write_timeout=1) as s:
        time.sleep(2);l=Link(s);qualified=False;ml_advice=[]
        try:
            # Each node runs its own inference; use the most conservative advice only.
            # A missing model never disables the measured-link qualification.
            found=l.discover(3)
            for u in [gateway]+remote:
                if found.get(u.hex())=='application':
                    try:
                        vote=ml_request(l,u,48)
                        if vote['status']==0:ml_advice.append(vote)
                    except TimeoutError:pass
            if ml_advice and args.start_bus<=48000:
                limit=min(v['recommended_kbit'] for v in ml_advice)*1000
                while bi+1<len(BUS_RATES) and BUS_RATES[bi]>limit:bi+=1
            print('On-device TinyML advice',ml_advice,flush=True)
            while not STOP.exists() and (not args.duration or time.monotonic()-started<args.duration):
                usb=USB_RATES[ui];bus=BUS_RATES[bi];state(status='qualifying',port=args.port,usb_baud=usb,bus_baud=bus)
                uok,bok=configure(s,l,gateway,remote,bus,usb)
                if not uok or not bok:
                    state(status='downgrading',port=args.port,usb_baud=usb,bus_baud=bus,usb_ok=uok,bus_ok=bok)
                    baseline(s,l)
                    if not uok and ui+1<len(USB_RATES):ui+=1
                    elif not bok and bi+1<len(BUS_RATES):bi+=1
                    else:raise RuntimeError('Recovery rate failed qualification')
                    continue
                qualified=True;good=collections.Counter();bad=collections.Counter();rolling={'usb':collections.deque(maxlen=50),'bus':collections.deque(maxlen=50)}
                while not STOP.exists() and (not args.duration or time.monotonic()-started<args.duration):
                    send(s,RENEW);time.sleep(.025)
                    service_requests(l,[gateway]+remote)
                    for k,u in [('usb',gateway)]+[('bus',u) for u in remote]:
                        ok=echo(l,u,rng.randbytes(48),.25);rolling[k].append(not ok);good[k]+=ok;bad[k]+=not ok
                        if not ok:
                            ok2=echo(l,u,rng.randbytes(48),.25);rolling[k].append(not ok2);good[k]+=ok2;bad[k]+=not ok2
                    state(status='active',port=args.port,usb_baud=usb,bus_baud=bus,received=dict(good),lost=dict(bad),ml_advice=ml_advice)
                    if sum(rolling['usb'])>=2 or sum(rolling['bus'])>=2:
                        state(status='downgrading',port=args.port,usb_baud=usb,bus_baud=bus,received=dict(good),lost=dict(bad));print('Loss threshold reached',dict(bad),flush=True)
                        baseline(s,l)
                        if sum(rolling['usb'])>=2 and ui+1<len(USB_RATES):ui+=1
                        elif sum(rolling['bus'])>=2 and bi+1<len(BUS_RATES):bi+=1
                        else:raise RuntimeError('Persistent errors at lowest speed')
                        qualified=False;break
                    time.sleep(1.0)
                if qualified:break
        finally:
            state(status='stopping',port=args.port);baseline(s,l);found=l.discover(3);state(status='stopped',port=args.port,usb_baud=250000,bus_baud=12000,nodes=found);STOP.unlink(missing_ok=True)
if __name__=='__main__':main()
