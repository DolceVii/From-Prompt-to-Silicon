"""Direct UART transport adapter for candidate dual app-only bootloader.
No device discovery, no port opening, no DTR/RTS, no credential reads. Test only.
Caller provides an already-authorized link, exact node/UID, and MAC callback.
"""
from dataclasses import dataclass
import struct,binascii,time
SYNC=0x7e;SIZE=17;VERSION=2;MASK=0x003fffff;LIMIT=0x7000
ENTER,BEGIN,AUTH_LO,AUTH_HI,DATA,PAGE_LO,PAGE_HI,FINISH,ACK,ERROR=range(30,40)
BURST,QUERY=44,45

def crc16(data):return binascii.crc_hqx(data,0xffff)
@dataclass(frozen=True)
class Frame:
    source:int;target:int;seq:int;kind:int;arg:int=0;aux:int=0;value:bytes=b'\0'*4
    def raw(self):
        if not (1<=self.source<=65534 and 1<=self.target<=65534 and 0<=self.seq<=255 and 0<=self.kind<=255 and 0<=self.arg<=65535 and 0<=self.aux<=65535 and len(self.value)==4):raise ValueError('frame range')
        b=struct.pack('>HBBHBHH',self.source,VERSION,self.kind,self.target,self.seq,self.arg,self.aux)+self.value
        return b+struct.pack('>H',crc16(b))
    @classmethod
    def parse(cls,b):
        if len(b)!=SIZE or b[2]!=VERSION or crc16(b[:15])!=int.from_bytes(b[15:],'big'):raise ValueError('frame CRC/version/size')
        src,_,k,dst,seq,arg,aux=struct.unpack('>HBBHBHH',b[:11]);f=cls(src,dst,seq,k,arg,aux,b[11:15]);f.raw();return f
    def wire(self):return bytes((SYNC,))+self.raw()

class Decoder:
    """Fixed 17-byte payload after sync. A sync inside payload is data.
    Caller resets after an incomplete packet timeout (device does so after 10ms)."""
    def __init__(self):self.pending=None
    def expire(self):self.pending=None
    def feed(self,data):
        results=[]
        for b in data:
            if self.pending is None:
                if b==SYNC:self.pending=bytearray()
                continue
            self.pending.append(b)
            if len(self.pending)==SIZE:
                try:results.append(Frame.parse(self.pending))
                except ValueError:pass
                self.pending=None
        return results

class ProtocolError(RuntimeError):
    def __init__(self,message,kind=None,status=None):
        super().__init__(message);self.kind=kind;self.status=status
class Uncertain(RuntimeError):pass
class DirectUART:
    def __init__(self,link,source:int,target:int,timeout=0.8,retries=3,clock=time.monotonic):
        if source==target or not 1<=source<=65534 or not 1<=target<=65534:raise ValueError('distinct valid source/target')
        if not 0<timeout<=10 or not 0<=retries<=4:raise ValueError('bounded retry')
        self.link=link;self.source=source;self.target=target;self.timeout=timeout;self.retries=retries;self.seq=0;self.decoder=Decoder();self.clock=clock
    def send(self,k,arg=0,aux=0,value=b'\0'*4):
        self.seq=(self.seq+1)&255;f=Frame(self.source,self.target,self.seq,k,arg,aux,value);packet=f.wire()
        for _ in range(self.retries+1):
            self.decoder.expire()
            if self.link.write(packet)!=len(packet):raise Uncertain('short write; do not advance sequence')
            end=self.clock()+self.timeout
            while self.clock()<end:
                # Drain immediately available bytes on PySerial-style links;
                # asking for 64B when ACK is 18B can wait a whole timeout.
                pending=getattr(self.link,'in_waiting',None)
                n=64 if not isinstance(pending,int) else max(1,min(64,pending))
                for r in self.decoder.feed(self.link.read(n)):
                    if (r.source,r.target,r.seq,r.arg>>8)!=(self.target,self.source,f.seq,k) or r.kind not in (ACK,ERROR):continue
                    if r.kind==ERROR or (r.arg&255):raise ProtocolError(f'kind={k} status={r.arg&255}',kind=k,status=r.arg&255)
                    return r
            # Exact duplicate only; never send a different packet on uncertainty.
        raise Uncertain(f'no correlated reply kind={k}; stop and verify application state')
    def upload(self,uid,counter,image,sign):
        if len(uid)!=8 or not 1<=counter<=65534 or not 2<=len(image)<=LIMIT or image[:2]==b'\xff\xff':raise ValueError('image metadata')
        def tag(data):
            t=sign(data)
            if not isinstance(t,bytes) or len(t)!=8:raise ValueError('signer must return eight-byte MAC')
            return t
        self.send(QUERY,0xffff) # identity UID must come from trusted app/provisioning, not probe.
        crc=binascii.crc32(image)&0xffffffff
        manifest=tag(uid+struct.pack('>HHI',counter,len(image),crc))
        self.send(BEGIN,len(image),counter,struct.pack('>I',crc));self.send(AUTH_LO,value=manifest[:4]);self.send(AUTH_HI,value=manifest[4:])
        pages=(len(image)+127)//128
        for i in range(pages):
            p=image[i*128:i*128+128].ljust(128,b'\xff')
            q=self.send(QUERY,0x8000|i,crc16(p))
            if q.aux!=i:raise ProtocolError('unexpected page')
            bitmap=int.from_bytes(q.value,'big')
            if bitmap&~MASK:raise ProtocolError('bad chunk bitmap')
            mac=tag(uid+struct.pack('>HH',counter,i)+p)
            def commit(bits):
                for k in range(22):
                    if bits>>k&1:continue
                    d=p[k*6:k*6+6].ljust(6,b'\xff');self.send(BURST,i*128+k*6,int.from_bytes(d[:2],'big'),d[2:])
                if self.send(PAGE_LO,i,value=mac[:4]).aux!=i:raise ProtocolError('unexpected PAGE_LO')
                if self.send(PAGE_HI,i,value=mac[4:]).aux!=i+1:raise ProtocolError('unexpected PAGE_HI')
            try:commit(bitmap)
            except ProtocolError as e:
                # Explicit MAC rejection after a CRC hint may indicate collision.
                # Retry one complete page ONLY if target confirmed rejection.
                if (bitmap,e.kind,e.status)!=(MASK,PAGE_HI,3):raise
                q=self.send(QUERY,i)
                if q.aux!=i or int.from_bytes(q.value,'big')!=0:raise ProtocolError('page reset not confirmed')
                commit(0)
        if self.send(FINISH,counter).aux!=pages:raise Uncertain('unexpected final page count; verify application')
        return {'pages':pages,'bytes':len(image),'counter':counter,'crc32':crc,'status':'ACK verified; rejoin still pending'}

if __name__=='__main__':
    import argparse,unittest
    p=argparse.ArgumentParser(description='Offline synthetic direct UART fixture; no serial device access')
    p.add_argument('--self-test',action='store_true',required=True);p.parse_args()
    r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromName('test_direct_dual'))
    raise SystemExit(0 if r.wasSuccessful() else 1)
