"""NLP-BUS OTA host, USB/UART and remote UID over the same gateway.
Only authenticated manifests/pages may write. Do not run until initial provisioning.
"""
import argparse, binascii, json, pathlib, struct, time
try:
    from .chaskey import mac
except ImportError:
    from chaskey import mac

SYNC=0xd5
INFO,BEGIN,PAGE,FINISH,RUN=1,2,3,4,5
APP,STAGE1=1,2
REGIONS={APP:(0,0x6780),STAGE1:(0x6800,0x6f80)}
UID_LEN=11
PAGE_BYTES=128
UART_BAUD=250000

def make_frame(op,uid,payload=b''):
    if len(uid)!=UID_LEN or not 1<=op<=255: raise ValueError('bad UID/op')
    body=bytes([op])+uid+payload
    if not 12<=len(body)<=158: raise ValueError('bad body length')
    data=bytes([len(body)])+body
    return bytes([SYNC])+data+struct.pack('<H',binascii.crc_hqx(data,0xffff))

class Decoder:
    def __init__(self):self.buf=bytearray()
    def feed(self,data):
        self.buf.extend(data);out=[]
        while True:
            i=self.buf.find(bytes([SYNC]))
            if i<0:self.buf.clear();break
            if i:del self.buf[:i]
            if len(self.buf)<2:break
            n=self.buf[1]
            if not 12<=n<=158:del self.buf[0];continue
            if len(self.buf)<n+4:break
            f=bytes(self.buf[:n+4])
            if binascii.crc_hqx(f[1:-2],0xffff)!=int.from_bytes(f[-2:],'little'):
                del self.buf[0];continue
            out.append((f[2],f[3:14],f[14:-2]));del self.buf[:n+4]
        return out

def parse_ihex(path,region):
    start,end=REGIONS[region]
    memory=bytearray(b'\xff'*(end-start));base=0;high=start;seen=set();eof=False
    for line in pathlib.Path(path).read_text(encoding='ascii').splitlines():
        if not line:continue
        if not line.startswith(':'):raise ValueError('not Intel HEX')
        b=bytes.fromhex(line[1:])
        if len(b)<5 or len(b)!=b[0]+5 or sum(b)&255:raise ValueError('Intel HEX checksum')
        n,addr,typ=b[0],int.from_bytes(b[1:3],'big'),b[3];data=b[4:-1]
        if eof:raise ValueError('record after EOF')
        if typ==0:
            addr+=base
            if addr<start or addr+n>end:raise ValueError('image outside region')
            for i,v in enumerate(data):
                if addr+i in seen:raise ValueError('overlapping HEX records')
                seen.add(addr+i);memory[addr-start+i]=v
            high=max(high,addr+n)
        elif typ==1:
            if n or addr:raise ValueError('bad EOF')
            eof=True
        elif typ==4:
            if n!=2:raise ValueError('bad address record')
            base=int.from_bytes(data,'big')<<16
        elif typ==2:
            if n!=2:raise ValueError('bad address record')
            base=int.from_bytes(data,'big')<<4
        elif typ in (3,5):
            if n!=4 or addr:raise ValueError('bad start address record')
            entry=(int.from_bytes(data[:2],'big')<<4)+int.from_bytes(data[2:],'big') if typ==3 else int.from_bytes(data,'big')
            if entry!=start:raise ValueError('unexpected entry address')
        else:raise ValueError(f'unsupported record {typ}')
    if not eof or high==start or start not in seen or memory[:2]==b'\xff\xff':
        raise ValueError('missing/reset vector erased')
    return bytes(memory),high-start

def make_manifest(key,uid,region,version,length,image):
    if len(key)!=16 or len(uid)!=11 or not 1<=version<=0xffffffff:raise ValueError('key/UID/version')
    start,end=REGIONS[region]
    if len(image)!=end-start or not 0<length<=len(image):raise ValueError('image region length')
    h=uid+struct.pack('<BIH',region,version,length)
    image_tag=mac(key,b'\xd0'+h+image)
    signed=h+image_tag
    return signed+mac(key,b'\xb0'+signed)

def make_page(key,manifest,index,page):
    if len(manifest)!=50 or len(page)!=128 or not 0<=index<=255:raise ValueError('bad page')
    ix=struct.pack('<H',index)
    return ix+page+mac(key,b'\xb1'+manifest[-16:]+ix+page)

class BootStatusError(RuntimeError):
    def __init__(self,src,status):
        self.src=src;self.status=status
        super().__init__(f'{src.hex()}: boot status {status}')

class UpdateOutcomeUnknown(RuntimeError):
    pass

class Link:
    def __init__(self,serial):
        self.serial=serial;self.decoder=Decoder()
    def listen(self,deadline):
        while time.monotonic()<deadline:
            for f in self.decoder.feed(self.serial.read(max(1,min(1024,self.serial.in_waiting)))):
                yield f
    def request(self,op,uid,payload=b'',index=0xffff,timeout=4,retries=5):
        packet=make_frame(op,uid,payload)
        for _ in range(retries):
            self.serial.write(packet);self.serial.flush()
            for typ,src,data in self.listen(time.monotonic()+timeout):
                if typ!=op|0x80 or (uid!=bytes(UID_LEN) and src!=uid) or len(data)!=3:continue
                if int.from_bytes(data[1:],'little')!=index:continue
                return src,data[0]
        raise TimeoutError(f'op {op} index {index}: no verified ACK')
    def require(self,*a,**kw):
        src,status=self.request(*a,**kw)
        if status:raise BootStatusError(src,status)
    def probe_application(self,uid,timeout=1,retries=5):
        # Directed read-only INFO. Application responses cannot be confused with
        # root INFO (status=0). This does not claim cryptographic image identity.
        for _ in range(retries):
            self.serial.write(make_frame(INFO,uid));self.serial.flush()
            for op,src,p in self.listen(time.monotonic()+timeout):
                if op==INFO|0x80 and src==uid and len(p)==3 and p[0]==0x10:return True
        return False

    def discover(self,seconds=4):
        found={}
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            self.serial.write(make_frame(INFO,bytes(UID_LEN)));self.serial.flush()
            for op,uid,p in self.listen(min(end,time.monotonic()+.75)):
                if op==INFO|0x80 and len(p)==3:found[uid.hex()]='application' if p[0]==0x10 else 'boot'
        return found

def finish_then_run(link,require,uid,run,*,finish_timeout=10):
    """No root change. Never assert verified when both decisive ACKs are absent."""
    finish_ack=False;run_ack=False;app_observed=False
    try:
        require(FINISH,uid,timeout=finish_timeout,retries=3)
        finish_ack=True
    except (TimeoutError,BootStatusError) as e:
        if isinstance(e,BootStatusError) and e.status!=5:raise
        if not run:
            raise UpdateOutcomeUnknown('FINISH ACK absent; target left in boot mode as requested') from e
    if run:
        try:
            require(RUN,uid,timeout=4,retries=2)
            run_ack=True
        except (TimeoutError,BootStatusError) as e:
            if isinstance(e,BootStatusError) and e.status!=1:raise
            app_observed=link.probe_application(uid)
            if not app_observed:
                raise UpdateOutcomeUnknown('RUN not acknowledged; application not confirmed') from e
        if not (finish_ack or run_ack):
            raise UpdateOutcomeUnknown('Application observed but both FINISH and RUN ACKs absent; exact image not independently verified')
    return {'finish_ack':finish_ack,'run_ack':run_ack,'application_observed_after_missing_run_ack':app_observed,'verified_via':'FINISH' if finish_ack else 'RUN_BOOT_VALID'}

def read_key(p):
    data=pathlib.Path(p).read_bytes()
    if len(data)==16:return data
    try:key=bytes.fromhex(data.decode().strip())
    except (ValueError,UnicodeDecodeError) as e:raise ValueError('key file must contain 16 bytes or hex') from e
    if len(key)!=16:raise ValueError('invalid key length')
    return key

def stop_adaptive_session(port):
    """Cooperatively release a running fast-session controller before OTA/discovery."""
    state=pathlib.Path(__file__).resolve().parents[1]/'build'/'adaptive_state.json'
    if not state.exists():return
    try:record=json.loads(state.read_text(encoding='utf-8'))
    except (OSError,ValueError):return
    if record.get('port','').upper()!=port.upper() or record.get('status')=='stopped':return
    if time.time()-state.stat().st_mtime>20:return
    (state.parent/'adaptive_stop').write_text('stop',encoding='utf-8')
    deadline=time.monotonic()+35
    while time.monotonic()<deadline:
        try:
            if json.loads(state.read_text(encoding='utf-8')).get('status')=='stopped':return
        except (OSError,ValueError):pass
        time.sleep(.25)
    raise RuntimeError('Adaptive controller did not release USB; wait for recovery or stop it first')

def make_manifest_checked(ledger_path,key,uid,region,version,length,image):
    # Reserve canonical padded image + length before issuing the manifest.
    # This is local issuer policy, not a change to the protected Stage 0.
    try:from .issuer_ledger import reserve_image_version
    except ImportError:from issuer_ledger import reserve_image_version
    reserve_image_version(ledger_path,uid,region,version,length,image)
    return make_manifest(key,uid,region,version,length,image)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--port',required=True);a.add_argument('--baud',type=int,default=UART_BAUD)
    sub=a.add_subparsers(dest='command',required=True)
    sub.add_parser('discover')
    up=sub.add_parser('upload')
    up.add_argument('--uid',required=True);up.add_argument('--key-file',required=True)
    up.add_argument('--component',choices=['app','stage1'],required=True)
    up.add_argument('--version',type=int,required=True);up.add_argument('--hex',required=True)
    up.add_argument('--run',action='store_true')
    up.add_argument('--legacy-quiet',action='store_true',help='Explicit recovery/older firmware mode; user must ensure shared bus is quiet')
    up.add_argument('--expected-node',action='append',default=[],help='Known node UID; repeat for each required member')
    args=a.parse_args()
    expected=[]
    if args.command=='upload':
        expected=[bytes.fromhex(s) for s in args.expected_node]
        if any(len(s)!=UID_LEN for s in expected):raise ValueError('bad expected UID')
        if not expected:
            path=pathlib.Path(__file__).resolve().parents[1]/'build'/'adaptive_state.json'
            try:
                d=json.loads(path.read_text(encoding='utf-8'))
                if d.get('port','').upper()==args.port.upper() and time.time()-path.stat().st_mtime<300:
                    expected=[bytes.fromhex(s) for s in d.get('nodes',[]) if isinstance(s,str)]
            except (OSError,ValueError,TypeError):pass
    if args.command=='upload':
        uid=bytes.fromhex(args.uid);key=read_key(args.key_file)
        region=APP if args.component=='app' else STAGE1
        image,length=parse_ihex(args.hex,region)
        m=make_manifest_checked(pathlib.Path(args.key_file).with_name('issuer_ledger.json'),key,uid,region,args.version,length,image)
    stop_adaptive_session(args.port)
    import serial
    with serial.Serial(args.port,args.baud,timeout=.05,write_timeout=2) as port:
        time.sleep(1.5);link=Link(port)
        if args.command=='discover':
            print(json.dumps(link.discover(),indent=2));return
        start=time.monotonic()
        if not args.legacy_quiet:
            if args.baud!=UART_BAUD:raise ValueError('Automatic maintenance requires recovery UART rate')
            try:from .maintenance import run_coordinated_upload
            except ImportError:from maintenance import run_coordinated_upload
            result=run_coordinated_upload(link,uid,m,image,key,args.run,expected,progress=lambda line:print(line,flush=True))
            print('Maintenance:',result,flush=True)
            print(f'VERIFIED {args.component} in {time.monotonic()-start:.2f} s',flush=True)
            return
        print('Explicit legacy-quiet mode: no automatic lease',flush=True)
        # First BEGIN may cause the application to enter Stage 0. Retry until Stage 0 ACK.
        link.require(BEGIN,uid,m,timeout=.35,retries=100)
        total=len(image)//128
        for i in range(total):
            link.require(PAGE,uid,make_page(key,m,i,image[128*i:128*(i+1)]),index=i,timeout=3)
            print(f'{i+1}/{total}',flush=True)
        outcome=finish_then_run(link,link.require,uid,args.run,finish_timeout=30)
        print('Update outcome:',outcome,flush=True)
        print(f'VERIFIED {args.component} in {time.monotonic()-start:.2f} s')
if __name__=='__main__':main()
