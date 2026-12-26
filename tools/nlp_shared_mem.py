"""NLP-BUS distributed volatile memory: UID-owned blocks, epoch and CAS.
Use only with memory-capable firmware. This is not arbitrary SRAM access."""
import struct,time,secrets
from updater import make_frame
def send(s,op,uid,payload):
    s.write(make_frame(op,uid,payload));s.flush()
SM_REQ=0x70
SM_JOB_CTL=0x72
OK=0;BAD_EPOCH=1;BAD_RANGE=2;CONFLICT=3;EXHAUSTED=4;OUTCOME_UNKNOWN=8 # host-only, never a firmware success
def request(s,l,owner,action,ticket,body=b'',retries=3):
    body=bytes([action])+bytes(11)+struct.pack('<H',ticket)+body
    for attempt in range(1,retries+1):
        send(s,SM_REQ,owner,body)
        for opcode,uid,p in l.listen(time.monotonic()+.5):
            if opcode!=0xf0 or uid!=owner or len(p)<24 or p[0]!=action or p[2:4]!=struct.pack('<H',ticket) or p[4:15]!=owner:continue
            if len(p)!=24+p[23]:raise ValueError('Memory response length mismatch')
            return {'status':p[1],'ticket':ticket,'epoch':int.from_bytes(p[15:19],'little'),'version':int.from_bytes(p[19:23],'little'),'data':p[24:],'attempts':attempt}
    raise TimeoutError('No valid memory owner response')
def info(s,l,u,ticket):return request(s,l,u,0,ticket)
def open_pool(s,l,u,ticket,proposed):return request(s,l,u,1,ticket,struct.pack('<I',proposed))
def read(s,l,u,ticket,epoch,block,offset=0,length=32):return request(s,l,u,2,ticket,struct.pack('<IBBB',epoch,block,offset,length))
def cas(s,l,u,ticket,epoch,block,version,data,offset=0):
    # Repeating the same expected version cannot commit twice.
    # A missing ACK followed by a conflict is reconciled with read-back.
    payload=struct.pack('<IBBBI',epoch,block,offset,len(data),version)+data
    try:r=request(s,l,u,3,ticket,payload)
    except TimeoutError:r={'status':None,'attempts':3,'epoch':epoch}
    if r['status']==OK:return r
    if r['status'] is None or (r['status']==CONFLICT and r.get('attempts',1)>1 and r.get('version')==version+1):
        q=read(s,l,u,ticket^0x8000,epoch,block,offset,len(data))
        if q['status']==OK and q['version']==version+1 and q['data']==data:
            return {**q,'status':OUTCOME_UNKNOWN,'wire_status':r['status'],'ack_reconciled':False,'state_verified':True,'operation_verified':False,'ticket':ticket}
        if r['status'] is None:raise TimeoutError('CAS outcome uncertain; read-back did not establish requested result')
    return r
def start_body(remote,remote_epoch,remote_block,local_block,local_epoch,expected_local_version,operation_id):
    assert len(remote)==11
    return bytes([1])+remote+struct.pack('<IBBIII',remote_epoch,remote_block,local_block,local_epoch,expected_local_version,operation_id)
def job_request(s,l,owner,body,retries=3):
    for _ in range(retries):
        send(s,SM_JOB_CTL,owner,body)
        for opcode,uid,p in l.listen(time.monotonic()+.5):
            if opcode==0xf2 and uid==owner and len(p)==18:
                status,state,error,attempt,ticket,lv,rv,operation=struct.unpack('<4BHIII',p)
                return {'status':status,'state':state,'error':error,'attempts':attempt,'ticket':ticket,'local_version':lv,'remote_version':rv,'operation_id':operation}
    raise TimeoutError('No valid memory job response')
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
