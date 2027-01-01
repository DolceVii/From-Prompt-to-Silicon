"""Local command client using the adaptive controller mailbox."""
import argparse,json,os,pathlib,time,uuid,datetime,struct
from mailbox_io import read_json,write_json,unlink,retry_io
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--uid',required=True);p.add_argument('command',choices=['status','on','off','blink','stop','lcd-status','lcd-config','lcd-text','lcd-clock','lcd-rtc-header','predict','peer-start','peer-status','peer-stop','describe','rtc-status','rtc-buffer','rtc-stack','rtc-recovery','link-queue','rtc-init','sm-info','sm-open','sm-read','sm-cas','sm-copy','sm-job-status']);p.add_argument('--interval-ms',type=int,default=500);p.add_argument('--lcd-kind',choices=['parallel','i2c'],default='i2c');p.add_argument('--address',type=lambda x:int(x,0),default=0);p.add_argument('--line1',default='');p.add_argument('--line2',default='');p.add_argument('--rate-kbit',type=int,default=48);p.add_argument('--worker');p.add_argument('--confirm-rtc-set',action='store_true',help='Explicit one-shot RTC UTC calendar initialization');p.add_argument('--epoch',type=lambda x:int(x,0),default=0);p.add_argument('--proposal',type=lambda x:int(x,0),default=0);p.add_argument('--block',type=int,default=0);p.add_argument('--offset',type=int,default=0);p.add_argument('--length',type=int,default=32);p.add_argument('--version',type=lambda x:int(x,0),default=0);p.add_argument('--data-hex',default='');p.add_argument('--remote-epoch',type=lambda x:int(x,0),default=0);p.add_argument('--remote-block',type=int,default=0);p.add_argument('--wait-copy',action='store_true',help='Wait for the accepted copy without replaying the mutation');a=p.parse_args()
    if a.wait_copy and a.command!='sm-copy':p.error('--wait-copy requires sm-copy')
    uid=bytes.fromhex(a.uid);assert len(uid)==11,'UID length must be 11 bytes'
    if a.command=='describe':
        request={'uid':a.uid,'type':'describe'}
    elif a.command.startswith('sm-'):
        request={'uid':a.uid,'type':a.command}
        if a.command=='sm-open':
            import secrets
            proposal=a.proposal or (secrets.randbits(32) or 1)
            if not 1<=proposal<=0xffffffff:raise ValueError('Invalid epoch proposal')
            request['proposal']=proposal
        elif a.command in ('sm-read','sm-cas','sm-copy'):
            if not 1<=a.epoch<=0xffffffff or not 0<=a.block<2 or not 0<=a.version<=0xffffffff:raise ValueError('Invalid shared memory epoch, block or version')
            request.update(epoch=a.epoch,block=a.block,version=a.version)
            if a.command=='sm-read':
                if not 0<=a.offset<32 or not 1<=a.length<=32-a.offset:raise ValueError('Invalid shared memory range')
                request.update(offset=a.offset,length=a.length)
            elif a.command=='sm-cas':
                data=bytes.fromhex(a.data_hex)
                if not 0<=a.offset<32 or not 1<=len(data)<=32-a.offset:raise ValueError('Invalid shared memory write range')
                request.update(offset=a.offset,data_hex=data.hex())
            else:
                if not a.worker or len(bytes.fromhex(a.worker))!=11 or bytes.fromhex(a.worker)==uid or not 1<=a.remote_epoch<=0xffffffff or not 0<=a.remote_block<2:raise ValueError('Invalid remote owner/epoch/block')
                request.update(remote=a.worker,remote_epoch=a.remote_epoch,remote_block=a.remote_block)
    elif a.command=='link-queue':request={'uid':a.uid,'type':'link-queue'}
    elif a.command.startswith('rtc-'):
        if a.command=='rtc-init' and not a.confirm_rtc_set:raise ValueError('rtc-init requires --confirm-rtc-set')
        request={'uid':a.uid,'type':a.command}
        if a.command=='rtc-init':request['confirm']=True
    elif a.command.startswith('peer-'):
        if a.command=='peer-status':payload=bytes([0])
        elif a.command=='peer-stop':payload=bytes([2])
        else:
            if not a.worker:raise ValueError('Provide worker UID')
            worker=bytes.fromhex(a.worker)
            if len(worker)!=11 or worker==uid or not 12<=a.rate_kbit<=100 or not 500<=a.interval_ms<=10000:raise ValueError('Invalid peer task parameters')
            payload=bytes([1])+worker+bytes([a.rate_kbit])+struct.pack('<H',a.interval_ms)
        request={'uid':a.uid,'type':'peer','payload':payload.hex()}
    elif a.command=='predict':
        if not 12<=a.rate_kbit<=100:raise ValueError('Rate must be 12-100 kbit/s')
        request={'uid':a.uid,'type':'ml','rate':a.rate_kbit}
    elif a.command.startswith('lcd-'):
        if a.command=='lcd-status':payload=bytes([0])
        elif a.command=='lcd-config':payload=bytes([1,1 if a.lcd_kind=='parallel' else 2,a.address])
        elif a.command=='lcd-text':payload=bytes([2])+a.line1.encode('ascii')[:16].ljust(16)+a.line2.encode('ascii')[:16].ljust(16)
        elif a.command=='lcd-rtc-header':
            title=a.line1.encode('ascii')
            if len(title)>16 or any(c<32 or c>126 for c in title):raise ValueError('LCD header must be at most 16 printable ASCII characters')
            if a.line2:p.error('lcd-rtc-header uses the second line for RTC')
            payload=bytes([4])+title.ljust(16)
        else:
            t=datetime.datetime.now();payload=bytes([3,t.day,t.month,t.year-2000,t.hour,t.minute,t.second])
        request={'uid':a.uid,'type':'lcd','payload':payload.hex()}
    else:
        action,arg={'status':(0,0),'on':(1,1),'off':(1,0),'blink':(2,a.interval_ms),'stop':(3,0)}[a.command]
        if action==2 and not 20<=arg<=10000:raise ValueError('Interval must be 20-10000 ms')
        request={'uid':a.uid,'action':action,'arg':arg}
    state=ROOT/'build/adaptive_state.json';deadline=time.monotonic()+35
    while True:
        active=read_json(state);age=time.time()-state.stat().st_mtime
        if active.get('status') in ('active','degraded') and age<=10:
            if a.uid.lower() in active.get('missing_nodes',[]):raise RuntimeError('Expected node absent; awaiting baseline rediscovery')
            if not isinstance(active.get('session_id'),str) or not active['session_id']:raise RuntimeError('Adaptive controller session identity unavailable; no request queued')
            break
        if active.get('status') not in ('starting','qualifying','downgrading','recovering') or age>30 or time.monotonic()>=deadline:raise RuntimeError('Adaptive controller is not active')
        time.sleep(.25)
    def mailbox(command,timeout=12):
        req=ROOT/'build/requests';res=ROOT/'build/responses';req.mkdir(exist_ok=True);res.mkdir(exist_ok=True)
        name=uuid.uuid4().hex;dest=req/(name+'.json');reply=res/(name+'.json')
        deadline=time.monotonic()+timeout
        envelope={**command,'_mailbox_session':active['session_id'],'_mailbox_deadline':deadline}
        write_json(dest,envelope)
        def received():
            result=read_json(reply);unlink(reply);return result
        while time.monotonic()<deadline:
            if reply.exists():return received()
            time.sleep(.1)
        # Atomic unlink competes with the controller's atomic claim. If it
        # succeeds, this request cannot be executed. Otherwise it may already
        # be in progress; never imply that the operation was cancelled.
        if reply.exists():return received()
        try:
            retry_io(lambda:dest.unlink())
        except FileNotFoundError:
            if reply.exists():return received()
            raise TimeoutError('Mailbox command timed out after claim or removal; outcome unknown, do not replay a mutation without verifying state')
        except OSError as e:
            raise TimeoutError('Mailbox command timed out; cancellation could not be verified, outcome unknown') from e
        raise TimeoutError('Controller mailbox command timed out before claim; queued request cancelled')
    result=mailbox(request)
    if a.wait_copy and result.get('status')==0:
        from nlp_shared_mem import wait_job
        result=wait_job(result,lambda:mailbox({'uid':a.uid,'type':'sm-job-status'},timeout=4),timeout=8)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
