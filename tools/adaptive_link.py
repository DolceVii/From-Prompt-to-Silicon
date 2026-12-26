"""Adaptive host session: verified fast rates, health checks, and safe rollback.
The controller holds the USB port while running; stop it before firmware updates.
"""
import argparse,collections,json,os,pathlib,random,struct,time,serial
from updater import Link,make_frame
from mailbox_io import read_json,write_json,unlink,retry_io
from speed_probe import BUS_RATE,USB_RATE,echo,check
from rtc_time import rtc_state_request,rtc_buffer_request,rtc_stack_request,rtc_init_now,rtc_recovery_request
RENEW=0x23
RELEASE=0x24
BUS_RATES=(56000,48000,36000,24000,12000)
USB_RATES=(1000000,500000,250000)
ROOT=pathlib.Path(__file__).resolve().parents[1]
STATE=ROOT/'build'/'adaptive_state.json'
STOP=ROOT/'build'/'adaptive_stop'

def state(**values):
    STATE.parent.mkdir(exist_ok=True);data={'pid':os.getpid(),'updated_at':time.strftime('%Y-%m-%dT%H:%M:%S%z'),**values}
    try:write_json(STATE,data)
    except PermissionError as e:print('State temporarily unavailable:',e,flush=True)

def send(s,op,uid=bytes(11),payload=b''):
    s.write(make_frame(op,uid,payload));s.flush()

def baseline(s,l,wait=True):
    try:send(s,RELEASE)
    except serial.SerialException:pass
    if wait:time.sleep(12.6)
    s.baudrate=250000;l.decoder.buf.clear();s.reset_input_buffer()

def check_with_retries(link,uid,count,size,timeout,seed,allow_raw=False):
    rng=random.Random(seed);passed=raw=recovered=0;started=time.monotonic()
    for _ in range(count):
        payload=rng.randbytes(size);ok=echo(link,uid,payload,timeout)
        if not ok:
            raw+=1
            for attempt in range(2):
                time.sleep(rng.uniform(.005,.025));ok=echo(link,uid,payload,timeout)
                if ok:recovered+=1;break
        passed+=ok
        if not allow_raw and raw>max(3,count//3):break
    return {'ok':passed,'sent':count,'raw_losses':raw,'recovered':recovered,'seconds':round(time.monotonic()-started,3),'payload_bytes':size}

def quality_ok(result,allow_raw=False):
    return result['ok']==result['sent'] and (allow_raw or result['raw_losses']<=max(2,result['sent']//5))

def link_action(rolling,raw_rolling,ui,bi):
    # Recovered BUS first-attempt losses alone are not evidence that a slower
    # rate is better: controlled measurements under peer load showed the reverse.
    # Preserve the measured raw-loss counter, but only failed delivery triggers
    # a BUS rate change. USB policy is unchanged.
    final={k:sum(rolling[k])>=2 for k in ('usb','bus')}
    raw={k:len(raw_rolling[k])>=20 and sum(raw_rolling[k])>=3 and sum(raw_rolling[k])*10>=len(raw_rolling[k]) for k in ('usb','bus')}
    if (final['usb'] or raw['usb']) and ui+1<len(USB_RATES):return 'usb'
    if final['bus'] and bi+1<len(BUS_RATES):return 'bus'
    if any(final.values()):return 'requalify'
    return 'continue'

def configure(s,l,gateway,remote,bus_baud,usb_baud):
    found=l.discover(3)
    if not all(found.get(u.hex())=='application' for u in [gateway]+remote):raise RuntimeError('Baseline discovery failed: '+str(found))
    send(s,BUS_RATE,payload=struct.pack('<H',round(16000000/bus_baud)));time.sleep(.35)
    div=16000000//(8*usb_baud)-1;send(s,USB_RATE,gateway,bytes([div]));ack=False
    for op,src,p in l.listen(time.monotonic()+.06):
        if op==USB_RATE|0x80 and src==gateway and p==bytes([div]):ack=True;break
    time.sleep(.15);s.baudrate=usb_baud;l.decoder.buf.clear();s.reset_input_buffer()
    if not ack:return False,False
    local=check_with_retries(l,gateway,20,64,.1,501,usb_baud==USB_RATES[-1]);remote_checks=[check_with_retries(l,u,12,48,.25,510+n,True) for n,u in enumerate(remote)]
    print('Qualification',usb_baud,bus_baud,local,remote_checks,flush=True)
    return quality_ok(local,usb_baud==USB_RATES[-1]),all(quality_ok(x,True) for x in remote_checks)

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

def peer_request(link,uid,payload):
    for _ in range(3):
        send(link.serial,0x43,uid,payload)
        for op,src,data in link.listen(time.monotonic()+.5):
            if op==0xc3 and src==uid and len(data) in (31,35):
                status,active,waiting,rate,period,sent,completed,failed,prob,cycles,rtt,served=struct.unpack('<BBBBHHHHHHHH',data[:20])
                return {'uid':uid.hex(),'status':status,'active':active,'waiting':waiting,'rate_kbit':rate,'period_ms':period,'sent':sent,'completed':completed,'failed':failed,'probability_permille':prob,'worker_cycles':cycles,'roundtrip_ms':rtt,'served':served,'worker_uid':data[20:31].hex(),'retries':int.from_bytes(data[31:33],'little') if len(data)==35 else None,'worker_executions':int.from_bytes(data[33:35],'little') if len(data)==35 else None}
    raise TimeoutError('No valid peer status')

def describe_request(link,uid):
    def request(op,payload=b''):
        for _ in range(3):
            send(link.serial,op,uid,payload)
            for kind,src,data in link.listen(time.monotonic()+.5):
                if kind==(op|0x80) and src==uid:return data
        raise TimeoutError('No valid descriptor response')
    raw=request(0x50)
    if len(raw)!=18:raise ValueError('Invalid capability summary')
    status,schema,mcu,count,major,minor,flags,reserved,app_flash,sram,static,stack,ticks=struct.unpack('<8B5H',raw)
    if status or schema!=1 or count>16 or not ticks:raise ValueError('Unsupported capability schema')
    node={'uid':uid.hex(),'status':0,'schema':schema,'mcu':{1:'ATmega328P',2:'ATmega328PB'}.get(mcu,str(mcu)),'firmware_protocol':f'{major}.{minor}','bus_active':bool(flags&1),'usb_active':bool(flags&2),'app_flash_limit':app_flash,'sram_total':sram,'static_ram':static,'stack_gap_snapshot':stack,'bus_baud':round(16000000/ticks),'resources':[]}
    for i in range(count):
        raw=request(0x51,bytes([i]));
        if len(raw)<12:raise ValueError('Invalid resource descriptor')
        status,index,rid,kind,rf,opcode,actions,a,b,n=struct.unpack('<7BHHB',raw[:12])
        if status or index!=i or len(raw)!=12+n:raise ValueError('Invalid resource page')
        node['resources'].append({'id':rid,'kind':kind,'name':raw[12:].decode('ascii'),'available':bool(rf&1),'ready':bool(rf&2),'active':bool(rf&4),'opcode':opcode,'actions':actions,'parameter0':a,'parameter1':b})
    return node

def service_requests(link,allowed):
    folder=ROOT/'build'/'requests';out=ROOT/'build'/'responses'
    folder.mkdir(exist_ok=True);out.mkdir(exist_ok=True)
    for p in list(folder.glob('*.json'))[:3]:
        result={}; claimed=p.with_suffix('.work')
        try:retry_io(lambda:os.replace(p,claimed))
        except (FileNotFoundError,PermissionError):continue
        try:
            req=read_json(claimed);uid=bytes.fromhex(req['uid'])
            if uid not in allowed:raise ValueError('Unknown UID')
            if req.get('type')=='describe':
                result=describe_request(link,uid)
            elif req.get('type','').startswith('sm-'):
                import nlp_shared_mem as mem
                cmd=req['type'];ticket=random.randrange(65536)
                if cmd=='sm-info':result=mem.info(link.serial,link,uid,ticket)
                elif cmd=='sm-open':result=mem.open_pool(link.serial,link,uid,ticket,int(req['proposal']))
                elif cmd=='sm-read':result=mem.read(link.serial,link,uid,ticket,int(req['epoch']),int(req['block']),int(req['offset']),int(req['length']))
                elif cmd=='sm-cas':result=mem.cas(link.serial,link,uid,ticket,int(req['epoch']),int(req['block']),int(req['version']),bytes.fromhex(req['data_hex']),int(req['offset']))
                elif cmd=='sm-copy':
                    remote=bytes.fromhex(req['remote'])
                    if remote not in allowed or remote==uid:raise ValueError('Unknown/invalid memory owner')
                    result=mem.start_copy(link.serial,link,uid,remote,int(req['remote_epoch']),int(req['remote_block']),int(req['block']),int(req['epoch']),int(req['version']))
                elif cmd=='sm-job-status':result=mem.job_status(link.serial,link,uid)
                else:raise ValueError('Unknown memory command')
                if isinstance(result.get('data'),bytes):result['data_hex']=result.pop('data').hex()
            elif req.get('type')=='rtc-status':
                result=rtc_state_request(link,uid)
            elif req.get('type')=='rtc-buffer':
                result=rtc_buffer_request(link,uid)
            elif req.get('type')=='rtc-stack':
                result=rtc_stack_request(link,uid)
            elif req.get('type')=='rtc-recovery':
                result=rtc_recovery_request(link,uid)
            elif req.get('type')=='rtc-init':
                if uid!=allowed[0] or req.get('confirm') is not True:raise ValueError('RTC initialization requires explicit confirmation and a local USB RTC gateway')
                result=rtc_init_now(link,uid)
            elif req.get('type')=='peer':
                payload=bytes.fromhex(req['payload']);action=payload[0] if payload else -1
                if (action,len(payload)) not in ((0,1),(1,15),(2,1)):raise ValueError('Invalid peer request')
                if action==1 and (payload[1:12] not in allowed or payload[1:12]==uid):raise ValueError('Invalid worker UID')
                result=peer_request(link,uid,payload)
            elif req.get('type')=='ml':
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
        dest=out/p.name
        # Claimed requests cannot be picked up twice even if cleanup or reply fails.
        try:write_json(dest,result)
        except PermissionError as e:print('Mailbox reply temporarily unavailable:',e,flush=True)
        finally:
            try:unlink(claimed)
            except PermissionError as e:print('Mailbox cleanup temporarily unavailable:',e,flush=True)

def auto_nodes(s,l,gateway,remote):
    found=l.discover(4);apps=[bytes.fromhex(k) for k,v in found.items() if v=='application']
    if gateway is None:
        for candidate in apps:
            # Same-rate USB command is accepted only by the node physically connected to USB.
            payload=bytes([7]);send(s,USB_RATE,candidate,payload);ack=False
            for op,src,p in l.listen(time.monotonic()+.2):
                if op==USB_RATE|0x80 and src==candidate and p==payload:ack=True;break
            if ack:
                gateway=candidate;time.sleep(.15);send(s,RELEASE);time.sleep(.6);l.decoder.buf.clear();s.reset_input_buffer();break
        if gateway is None:raise RuntimeError('No local USB gateway identified')
    if gateway not in apps:raise RuntimeError('Gateway application not discovered')
    if remote is None:remote=[u for u in apps if u!=gateway]
    if gateway in remote or len(set(remote))!=len(remote):raise ValueError('Invalid remote list')
    return gateway,remote

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--port',required=True);p.add_argument('--gateway');p.add_argument('--remote',nargs='*');p.add_argument('--duration',type=int,default=0);p.add_argument('--start-bus',type=int,choices=BUS_RATES,default=48000);p.add_argument('--start-usb',type=int,choices=USB_RATES,default=500000);args=p.parse_args()
    gateway=bytes.fromhex(args.gateway) if args.gateway else None;remote=[bytes.fromhex(x) for x in args.remote] if args.remote is not None else None;bi=BUS_RATES.index(args.start_bus);ui=USB_RATES.index(args.start_usb);started=time.monotonic();rng=random.Random(0x4e4c50)
    state(status='starting',port=args.port);STOP.unlink(missing_ok=True)
    with serial.Serial(args.port,250000,timeout=.015,write_timeout=1) as s:
        time.sleep(2);l=Link(s);qualified=False;ml_advice=[];requalification_failures=0;recoveries=0
        # Counters survive every renegotiation during this process. A separate
        # session ID distinguishes process restart from a legitimate counter reset.
        session_id=os.urandom(8).hex();total_good=collections.Counter();total_bad=collections.Counter();total_raw=collections.Counter();total_recovered=collections.Counter();generation=0
        try:
            gateway,remote=auto_nodes(s,l,gateway,remote);print('Auto-discovered gateway:',gateway.hex(),'remote:',[u.hex() for u in remote],flush=True)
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
                try:uok,bok=configure(s,l,gateway,remote,bus,usb)
                except (RuntimeError,TimeoutError) as e:
                    print('Qualification error',str(e),flush=True);uok=bok=False
                if not uok or not bok:
                    state(status='downgrading',port=args.port,usb_baud=usb,bus_baud=bus,usb_ok=uok,bus_ok=bok)
                    baseline(s,l)
                    if not uok and ui+1<len(USB_RATES):ui+=1
                    elif not bok and bi+1<len(BUS_RATES):bi+=1
                    else:
                        requalification_failures+=1
                        state(status='recovering',port=args.port,usb_baud=250000,bus_baud=12000,attempt=requalification_failures)
                        delay=min(10,2**min(requalification_failures,3))
                        until=time.monotonic()+delay
                        while not STOP.exists() and time.monotonic()<until:time.sleep(.25)
                    continue
                generation+=1;qualified=True;requalification_failures=0;good=collections.Counter();bad=collections.Counter();raw_losses=collections.Counter();recovered=collections.Counter();rolling={'usb':collections.deque(maxlen=50),'bus':collections.deque(maxlen=50)};raw_rolling={'usb':collections.deque(maxlen=50),'bus':collections.deque(maxlen=50)}
                while not STOP.exists() and (not args.duration or time.monotonic()-started<args.duration):
                    send(s,RENEW);time.sleep(.025)
                    service_requests(l,[gateway]+remote)
                    for k,u in [('usb',gateway)]+[('bus',u) for u in remote]:
                        payload=rng.randbytes(48);ok=echo(l,u,payload,.25);first=ok;raw_rolling[k].append(not first);raw_losses[k]+=not first;total_raw[k]+=not first
                        if not first:
                            for attempt in range(2):
                                time.sleep(rng.uniform(.005,.025));ok=echo(l,u,payload,.25)
                                if ok:recovered[k]+=1;total_recovered[k]+=1;break
                        rolling[k].append(not ok);good[k]+=ok;bad[k]+=not ok;total_good[k]+=ok;total_bad[k]+=not ok
                    state(status='active',port=args.port,usb_baud=usb,bus_baud=bus,received=dict(good),lost=dict(bad),raw_losses=dict(raw_losses),recovered=dict(recovered),ml_advice=ml_advice,requalifications=recoveries,session_id=session_id,generation=generation,total_received=dict(total_good),total_lost=dict(total_bad),total_raw_losses=dict(total_raw),total_recovered=dict(total_recovered),nodes=[u.hex() for u in [gateway]+remote])
                    action=link_action(rolling,raw_rolling,ui,bi)
                    if action!='continue':
                        state(status='downgrading',port=args.port,usb_baud=usb,bus_baud=bus,received=dict(good),lost=dict(bad),raw_losses=dict(raw_losses),recovered=dict(recovered),action=action)
                        print('Link action',action,dict(bad),'raw',dict(raw_losses),'recovered',dict(recovered),flush=True)
                        baseline(s,l)
                        if action=='usb':ui+=1
                        elif action=='bus':bi+=1
                        else:recoveries+=1
                        qualified=False;break
                    time.sleep(1.0)
                if qualified:break
        finally:
            state(status='stopping',port=args.port);baseline(s,l);found=l.discover(3);state(status='stopped',port=args.port,usb_baud=250000,bus_baud=12000,nodes=found);STOP.unlink(missing_ok=True)
if __name__=='__main__':main()
