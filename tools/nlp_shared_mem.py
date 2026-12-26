"""NLP-BUS distributed volatile memory: UID-owned blocks, epoch and CAS.
Use only with memory-capable firmware. This is not arbitrary SRAM access."""
import struct,time,secrets
from updater import make_frame
def send(s,op,uid,payload):
    s.write(make_frame(op,uid,payload));s.flush()
SM_REQ=0x70
SM_JOB_CTL=0x72
OK=0;BAD_EPOCH=1;BAD_RANGE=2;CONFLICT=3;EXHAUSTED=4;OUTCOME_UNKNOWN=8;TX_MISMATCH=9 # status 8 host-only, never a firmware success
def request(s,l,owner,action,ticket,body=b'',retries=3,*,operation=None,legacy=False):
    """Runtime transaction correlation, not cryptographic authentication.
    Legacy is explicit for migration/recovery only; never downgrade a mutation.
    """
    if not 0<=action<=3 or not 0<=ticket<=65535 or len(owner)!=11:raise ValueError('Invalid shared memory transaction')
    operation=(secrets.randbits(32) or 1) if operation is None else operation
    if not 1<=operation<=0xffffffff:raise ValueError('Invalid operation identity')
    code=action if legacy else action|0x80
    payload=bytes([code])+bytes(11)+struct.pack('<H',ticket)+body+(b'' if legacy else struct.pack('<I',operation))
    for attempt in range(1,retries+1):
        send(s,SM_REQ,owner,payload)
        for opcode,uid,p in l.listen(time.monotonic()+.5):
            if opcode!=0xf0 or uid!=owner or len(p)<24 or p[0]!=code or p[2:4]!=struct.pack('<H',ticket) or p[4:15]!=owner:continue
            count=p[23]
            if len(p)!=24+count+(0 if legacy else 5):continue
            if count>32:continue
            if not legacy and (int.from_bytes(p[24+count:28+count],'little')!=operation or p[28+count]>1):continue
            if p[1]!=OK and count:continue
            expected=2 if action==0 else body[6] if action==2 and len(body)==7 else 0
            if p[1]==OK and count!=expected:continue
            return {'status':p[1],'ticket':ticket,'epoch':int.from_bytes(p[15:19],'little'),'version':int.from_bytes(p[19:23],'little'),'data':p[24:24+count],'attempts':attempt,'wire_version':1 if legacy else 2,'operation_id':None if legacy else operation,'replayed':False if legacy else bool(p[28+count])}
    raise TimeoutError('No matching memory response (legacy fallback is not automatic)')
def info(s,l,u,ticket,*,legacy=False):return request(s,l,u,0,ticket,legacy=legacy)
def open_pool(s,l,u,ticket,proposed,*,legacy=False):return request(s,l,u,1,ticket,struct.pack('<I',proposed),legacy=legacy)
def read(s,l,u,ticket,epoch,block,offset=0,length=32,*,legacy=False):
    r=request(s,l,u,2,ticket,struct.pack('<IBBB',epoch,block,offset,length),legacy=legacy)
    if r['status']==OK and (r['epoch']!=epoch or len(r['data'])!=length):raise ValueError('Memory read context mismatch')
    return r
def cas(s,l,u,ticket,epoch,block,version,data,offset=0,*,legacy=False,operation=None):
    # Repeating the same expected version cannot commit twice. v2 can replay
    # a matching last-commit ACK; if the cache is displaced, read-back alone
    # verifies state, not the identity of the writer.
    payload=struct.pack('<IBBBI',epoch,block,offset,len(data),version)+data
    operation=(secrets.randbits(32) or 1) if operation is None else operation
    try:r=request(s,l,u,3,ticket,payload,legacy=legacy,operation=operation)
    except TimeoutError:r={'status':None,'attempts':3,'epoch':epoch}
    if r['status']==OK:
        if r['epoch']!=epoch or version==0xffffffff or r['version']!=version+1:raise ValueError('CAS ACK context mismatch')
        return r
    if r['status'] is None or (r['status']==CONFLICT and r.get('attempts',1)>1 and r.get('version')==version+1):
        q=read(s,l,u,ticket^0x8000,epoch,block,offset,len(data),legacy=legacy)
        if q['status']==OK and q['version']==version+1 and q['data']==data:
            return {**q,'status':OUTCOME_UNKNOWN,'wire_status':r['status'],'ack_reconciled':False,'state_verified':True,'operation_verified':False,'ticket':ticket,'readback_operation_id':q.get('operation_id'),'operation_id':None if legacy else operation}
        if r['status'] is None:raise TimeoutError('CAS outcome uncertain; read-back did not establish requested result')
    return r
def start_body(remote,remote_epoch,remote_block,local_block,local_epoch,expected_local_version,operation_id):
    assert len(remote)==11
    return bytes([1])+remote+struct.pack('<IBBIII',remote_epoch,remote_block,local_block,local_epoch,expected_local_version,operation_id)
def job_request(s,l,owner,body,retries=3,*,query=None,legacy=False):
    query=(secrets.randbits(32) or 1) if query is None else query
    if not 1<=query<=0xffffffff:raise ValueError('Invalid job query identity')
    payload=body if legacy else body+struct.pack('<I',query)
    for _ in range(retries):
        send(s,SM_JOB_CTL,owner,payload)
        for opcode,uid,p in l.listen(time.monotonic()+.5):
            if opcode!=0xf2 or uid!=owner or len(p)!=(18 if legacy else 22):continue
            if not legacy and int.from_bytes(p[18:22],'little')!=query:continue
            status,state,error,attempt,ticket,lv,rv,operation=struct.unpack('<4BHIII',p[:18])
            return {'status':status,'state':state,'error':error,'attempts':attempt,'ticket':ticket,'local_version':lv,'remote_version':rv,'operation_id':operation,'query_id':None if legacy else query}
    raise TimeoutError('No matching memory job response')
def start_copy(s,l,owner,remote,remote_epoch,remote_block,local_block,local_epoch,expected):
    # Query the previous ticket first. If the start ACK is lost, accept only
    # a status response with the next ticket, not an arbitrary prior success.
    before=job_status(s,l,owner)
    if before['status']!=OK or before['state']==1:raise RuntimeError('Memory copy owner busy or unavailable')
    target=(before['ticket']+1)&65535
    operation_id=secrets.randbits(32) or 1
    while operation_id==before['operation_id']:operation_id=secrets.randbits(32) or 1
    body=start_body(remote,remote_epoch,remote_block,local_block,local_epoch,expected,operation_id)
    for attempt in range(1,4):
        try:
            r=job_request(s,l,owner,body,retries=1)
            if r['status']==OK and r['ticket']==target and r['operation_id']==operation_id and r['state'] in (1,2,3):
                return {**r,'ack_reconciled':False,'start_attempts':attempt}
            if r['status']!=OK and r['ticket']==before['ticket'] and r['state']!=1:return r
        except TimeoutError:pass
        observed=job_status(s,l,owner)
        if observed['status']==OK and observed['ticket']==target and observed['operation_id']==operation_id and observed['state'] in (1,2,3):
            return {**observed,'ack_reconciled':True,'start_attempts':attempt}
        if observed['status']!=OK or observed['ticket']!=before['ticket'] or observed['operation_id']!=before['operation_id'] or observed['state']==1:
            raise RuntimeError('Memory copy outcome ambiguous; not retried')
    raise TimeoutError('Memory copy start not accepted after confirmed idle checks')
def job_status(s,l,owner):return job_request(s,l,owner,b'\0\1')

def wait_job(accepted,status_query,*,initial_quiet=.100,interval=.100,timeout=4.5):
    """Wait for one accepted copy, without replaying a mutation or flooding
    status queries while the owner is exchanging its first peer frames."""
    if accepted['status']!=OK or accepted['state'] not in (1,2,3) or not accepted.get('operation_id'):
        raise RuntimeError('No unambiguous accepted memory copy')
    expected=(accepted['ticket'],accepted['operation_id'])
    if accepted['state'] in (2,3):return accepted
    if initial_quiet<0 or interval<0 or timeout<=0:raise ValueError('Invalid polling schedule')
    end=time.monotonic()+timeout
    time.sleep(min(initial_quiet,timeout))
    while time.monotonic()<end:
        r=status_query()
        if r['status']!=OK or (r['ticket'],r['operation_id'])!=expected or r['state'] not in (1,2,3):
            raise RuntimeError('Memory copy identity changed while waiting; no mutation replayed')
        if r['state'] in (2,3):return r
        time.sleep(min(interval,max(0,end-time.monotonic())))
    raise TimeoutError('Memory copy terminal state not observed; query status without replaying')
def wait_copy(s,l,owner,accepted,**kwargs):
    return wait_job(accepted,lambda:job_status(s,l,owner),**kwargs)
