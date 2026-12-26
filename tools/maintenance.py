"""Experimental host maintenance lease coordinator; no hardware access on import.
Use with one existing exclusive Link at recovery rate, known app inventory.
"""
import secrets,struct,time
try:
    from .updater import make_frame
except ImportError:
    from updater import make_frame
OP=0x6c
TTL_MS=20000
RENEW_S=5
def control(link,uid,action,token=0,ttl=0,*,timeout=.65,retries=4):
    payload=bytes([action]) if action==0 else struct.pack('<BHH',action,token,ttl)
    frame=make_frame(OP,uid,payload)
    for i in range(retries):
        link.serial.write(frame);link.serial.flush()
        for op,src,p in link.listen(time.monotonic()+timeout):
            if op!=OP|0x80 or src!=uid or len(p)!=6:continue
            status,active,owner,remaining=struct.unpack('<BBHH',p)
            if status:raise RuntimeError('maintenance command refused: '+str(status))
            return dict(active=bool(active),token=owner,remaining_ms=remaining)
        if i+1<retries:time.sleep(.02*(i+1))
    raise TimeoutError('no verified maintenance reply')
class Maintenance:
    def __init__(self,link,nodes,token=None,*,control_fn=control,clock=time.monotonic,sleep=time.sleep):
        self.link=link;self.nodes=list(dict.fromkeys(nodes));self.token=token or secrets.randbelow(65535)+1
        self.control=control_fn;self.clock=clock;self.sleep=sleep;self.held=[];self.next=0
        if not self.nodes or any(len(u)!=11 for u in self.nodes):raise ValueError('known app node list required')
    def _acquire(self,uid):
        r=self.control(self.link,uid,1,self.token,TTL_MS)
        if not r['active'] or r['token']!=self.token or r['remaining_ms']<10000:raise RuntimeError('unverified maintenance lease')
        if uid not in self.held:self.held.append(uid)
    def __enter__(self):
        try:
            for uid in self.nodes:self._acquire(uid)
            # Finish with fresh leases and allow any already queued frame to drain.
            self.renew(force=True);self.sleep(.30)
        except Exception:
            self.release();raise
        return self
    def renew(self,force=False):
        if not force and self.clock()<self.next:return
        started=self.clock()
        for uid in list(self.held):self._acquire(uid)
        self.next=started+RENEW_S
    def exclude_boot_target(self,uid):
        # Before BEGIN target is leased; while flashing it cannot answer app op.
        if uid in self.held:self.held.remove(uid)
    def reacquire_after_run(self,uid):
        if uid not in self.nodes: self.nodes.append(uid)
        self._acquire(uid);self.renew(force=True)
    def release(self):
        failures=[]
        for uid in list(self.held):
            try:
                r=self.control(self.link,uid,2,self.token,0)
                if r['active']:raise RuntimeError('release not confirmed')
            except Exception:failures.append(uid)
        self.held.clear()
        # If explicit release cannot be verified, firmware TTL remains bounded.
        return failures
    def __exit__(self,kind,value,tb):
        failures=self.release()
        if failures and kind is None:raise RuntimeError('maintenance release unverified; lease expires automatically')
        return False
    def require(self,*args,timeout=3,retries=5,**kwargs):
        # Maintain between bounded attempts; never run two readers on serial.
        # A long one-shot wait would exceed the firmware TTL.
        if not 0<timeout<=10:raise ValueError('maintenance request timeout exceeds safe bounded slice')
        for _ in range(retries):
            self.renew()
            try:return self.link.require(*args,timeout=timeout,retries=1,**kwargs)
            except TimeoutError:continue
        raise TimeoutError('maintenance OTA request no verified ACK')
def auto_inventory(link,uid,expected=()):
    """Confirm observed bus members; no claimed discovery of silent hardware."""
    found={}
    for _ in range(3):found.update(link.discover(2))
    expect=set(expected)|{uid}
    missing=expect-{bytes.fromhex(k) for k in found}
    if missing:raise RuntimeError('Known node missing in discovery; no firmware write performed')
    apps=[bytes.fromhex(k) for k,v in found.items() if v=='application']
    gateway=None
    for candidate in apps:
        frame=make_frame(0x22,candidate,b'\x07')
        link.serial.write(frame);link.serial.flush()
        for op,src,p in link.listen(time.monotonic()+.4):
            if op==0xa2 and src==candidate and p==b'\x07':
                gateway=candidate;break
        if gateway is not None:
            time.sleep(.15);link.serial.write(make_frame(0x24,bytes(11)));link.serial.flush()
            time.sleep(.6);link.decoder.buf.clear();link.serial.reset_input_buffer();break
    if gateway is None:raise RuntimeError('No application USB gateway; for authenticated local recovery use explicit --legacy-quiet')
    # Read-only support check before acquiring a lease/performing a firmware write.
    for node in apps:control(link,node,0)
    return gateway,apps,found
def snapshot_target(link,uid):
    try:
        from .adaptive_link import gpio_request,peer_request,lcd_request
        from .rtc_time import rtc_buffer_request
    except ImportError:
        from adaptive_link import gpio_request,peer_request,lcd_request
        from rtc_time import rtc_buffer_request
    gpio=gpio_request(link,uid,0,0);peer=peer_request(link,uid,b'\x00')
    lcd=lcd_request(link,uid,b'\x00')
    if any(v.get('status') for v in (gpio,peer,lcd)):raise RuntimeError('Target service snapshot unavailable')
    state={'gpio':gpio,'peer':peer,'lcd':lcd}
    if lcd.get('kind') in (1,2) and not lcd.get('clock'):
        state['buffer']=rtc_buffer_request(link,uid)
    return state
def restore_target(link,uid,state):
    if state is None:return
    import datetime
    try:
        from .adaptive_link import gpio_request,peer_request,lcd_request
    except ImportError:
        from adaptive_link import gpio_request,peer_request,lcd_request
    g=state['gpio'];p=state['peer'];lcd=state['lcd']
    if g['mode']==2:
        if gpio_request(link,uid,2,g['interval_ms'])['status']:raise RuntimeError('GPIO restore failed')
    elif g['mode']==1:
        if gpio_request(link,uid,1,g['value'])['status']:raise RuntimeError('GPIO restore failed')
    if lcd['kind'] in (1,2):
        if lcd_request(link,uid,bytes([1,lcd['kind'],lcd['address']]))['status']:raise RuntimeError('LCD configure restore failed')
        if lcd['clock']:
            now=datetime.datetime.now();payload=bytes([3,now.day,now.month,now.year-2000,now.hour,now.minute,now.second])
        else:
            lines=state['buffer']['lines']
            if len(lines)!=2 or any(len(s)!=16 for s in lines):raise RuntimeError('LCD buffer snapshot invalid')
            payload=b'\x02'+''.join(lines).encode('ascii')
        if lcd_request(link,uid,payload)['status']:raise RuntimeError('LCD content restore failed')
    if p['active']:
        payload=b'\x01'+bytes.fromhex(p['worker_uid'])+bytes([p['rate_kbit']])+struct.pack('<H',p['period_ms'])
        if not peer_request(link,uid,payload)['active']:raise RuntimeError('Peer restore failed')
def run_coordinated_upload(link,uid,manifest,image,key,run,expected=(),progress=print):
    """Authenticated OTA with verified maintenance acquisition and fail-safe TTL.
    A directly attached gateway in Stage0 cannot forward renewal, so remote
    leases may safely expire; local USB transfer does not require the bus.
    """
    try:
        from .updater import BEGIN,PAGE,FINISH,RUN,make_page,finish_then_run
    except ImportError:
        from updater import BEGIN,PAGE,FINISH,RUN,make_page,finish_then_run
    gateway,apps,found=auto_inventory(link,uid,expected)
    target_state=snapshot_target(link,uid) if uid in apps and run else None
    local=(uid==gateway)
    with Maintenance(link,apps) as m:
        m.renew(force=True);m.exclude_boot_target(uid)
        require=link.require if local else m.require
        require(BEGIN,uid,manifest,timeout=.35,retries=100)
        total=len(image)//128
        for i in range(total):
            require(PAGE,uid,make_page(key,manifest,i,image[128*i:128*(i+1)]),index=i,timeout=3,retries=5)
            progress(f'{i+1}/{total}')
        if not local:m.renew(force=True)
        outcome=finish_then_run(link,require,uid,run,finish_timeout=30 if local else 10)
        if run:
            time.sleep(2);m.reacquire_after_run(uid)
        elif local:
            # Local gateway stays in boot by user request. Remaining leases
            # cannot be explicitly released through it; bounded TTL expires.
            m.held.clear()
    if run:restore_target(link,uid,target_state)
    return {'route':'local USB' if local else 'remote NLP-BUS','runtime_restored':bool(run and target_state is not None),'target_previously_boot':found.get(uid.hex())=='boot',**outcome}
