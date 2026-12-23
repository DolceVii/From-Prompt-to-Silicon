"""Python target model driven through actual native v27 USB parser fixture."""
import ctypes,pathlib
from nlp_compact_usb import wire,parse,fnv
from nlp_batch import OPEN,DATA,COMMIT,QUERY,READ,SEMANTIC,RESULT,BYTES,Status
from nlp_upload import crc16
from nlp_io import Op,Mode,Bus
D=pathlib.Path(__file__).resolve().parents[1]/'work/compact_bridge_fixture.dll'
MASK=0xfdefc
class NativeGateway:
    def __init__(self,id,mcu=2):
        self.dll=ctypes.CDLL(str(D));self.dll.fixture_reset.argtypes=[ctypes.c_uint16,ctypes.c_uint8];self.dll.fixture_reset(id,mcu);self.dll.fixture_available.restype=ctypes.c_uint16;self.dll.fixture_read.restype=ctypes.c_uint16;self.dll.fixture_event.restype=ctypes.c_uint8;self.bridge=id;self.mcu=mcu
        self.models={i:NodeModel(i,mcu if i==id else (1 if i==2 else 2)) for i in (1,2,3)};self.sent=[];self.events=[];self.closed=False
    @property
    def in_waiting(self):return self.dll.fixture_available()
    def reset_input_buffer(self):
        while self.in_waiting:self.read(65535)
    def read(self,n):
        n=min(n,7,self.in_waiting)
        if not n:return b''
        buf=(ctypes.c_ubyte*n)();actual=self.dll.fixture_read(buf,n);return bytes(buf[:actual])
    def flush(self):pass
    def close(self):self.closed=True
    def push(self,raw):
        assert len(raw)==17;self.dll.fixture_response((ctypes.c_ubyte*17).from_buffer_copy(raw))
    def write(self,data):
        assert not self.closed
        self.sent.append(data);self.dll.fixture_feed((ctypes.c_ubyte*len(data)).from_buffer_copy(data),len(data));f=(ctypes.c_ubyte*17)()
        while True:
            event=self.dll.fixture_event(f)
            if not event:break
            raw=bytes(f);self.events.append((event,raw));s,d,k,seq,p=parse(raw)
            if k in (1,67):
                for i in ((j for j in self.models if j!=self.bridge) if k==1 else (d,)):
                    for reply in self.models[i].descriptor(s,seq):self.push(reply)
            else:
                for reply in self.models[d].dispatch(s,k,seq,p):self.push(reply)
        return len(data)
class NodeModel:
    def __init__(self,id,mcu):
        self.id=id;self.mcu=mcu;self.features=0xfffff;self.mode=[0]*20;self.values=[0]*20;self.next=100;self.cache={};self.stage={};self.i2c_log=[];self.active_actions=0;self.ota=[];self.last_i2c=8
    def descriptor(self,d,seq):
        yield wire(21,self.id,self.id,1,self.id.to_bytes(8,'big'));key=fnv('IO').to_bytes(4,'big')
        for i,p in enumerate((b'IO\0\0',bytes(4),bytes(4),bytes(4),b'RAW\0',bytes((8,0,2,3)))):yield wire(56+i,self.id,d,seq,key+p)
        yield wire(68,self.id,d,seq,bytes(4)+bytes((1,0,self.mcu,8)))
    def rawmask(self):return sum(1<<p for p,m in enumerate(self.mode) if m)
    def semantic(self,k,p):
        if k==50:return MASK&~self.rawmask()
        op,a,b,c=p[4:]
        if op==Op.MAP:return {0:MASK&~self.rawmask(),1:self.rawmask(),2:0,3:self.mode[b] if b<20 else 0,4:0x900,5:MASK,6:self.features,7:0x960,8:0}.get(a,0)
        self.active_actions+=1
        if op==Op.MODE:
            assert MASK&(1<<a) and c in (1,2,3,4);self.mode[a]=c;self.values[a]=b&1;return c
        if op==Op.WRITE:assert self.mode[a]==3 and c in (0,1);self.values[a]=c;return c
        if op==Op.READ:assert self.mode[a] in (1,2,3,4);return self.values[a]
        if op==Op.CONFIG and a==Bus.I2C:assert not self.mode[18] and not self.mode[19];self.mode[18]=self.mode[19]=7;return 0
        if op==Op.RELEASE:
            if a==0:assert self.mode[c];self.mode[c]=0;return 0
            if a==Bus.I2C:assert self.mode[18]==self.mode[19]==7;self.mode[18]=self.mode[19]=0;return 0
        raise AssertionError((op,a,b,c))
    def result(self,s,seq,t,status,size=0,bitmap=0,error=0):return wire(RESULT,self.id,s,seq,t.to_bytes(4,'big')+bytes((status,size,bitmap,error&255)))
    def output(self,s,t,data):
        return [wire(BYTES,self.id,s,i,t.to_bytes(4,'big')+data[i*4:i*4+4].ljust(4,b'\0')) for i in range((len(data)+3)//4)]
    def dispatch(self,s,k,seq,p):
        if k in (50,51):return [wire(53,self.id,s,seq,p[:4]+self.semantic(k,p).to_bytes(4,'big'))]
        if k in (30,31,32,33,34,35,36,37,42,43,44,45):self.ota.append((s,k,seq,p));return [wire(38,self.id,s,seq,bytes((k,0,0,0,0,0,0,0)))]
        t=int.from_bytes(p[:4],'big');suffix=p[4:]
        if k==QUERY and t==0:return [self.result(s,seq,self.next,Status.READY)]
        if k==QUERY and suffix[0]==1:
            if t in self.cache:return [self.result(s,seq,t,*self.cache[t][0])]+self.output(s,t,self.cache[t][1])
            assert t==self.next;self.next+=1;op,a,b=suffix[1:];out=b''
            if op==10:
                m=self.rawmask();modes=set(x for x in self.mode if x)
                if len(modes)<=1:
                    packed=m|(next(iter(modes),0)<<20);fields=(Status.SPARSE,packed&255,(packed>>8)&255,(packed>>16)&255)
                else:
                    out=bytes(self.mode[i]|self.mode[i+1]<<4 for i in range(0,20,2));fields=(Status.DONE,len(out),0,0)
            elif op==8:
                out=MASK.to_bytes(4,'big')+bytes(4)+bytes(self.mode[i]|self.mode[i+1]<<4 for i in range(0,20,2));fields=(Status.DONE,len(out),0,0)
            elif op==11:
                assert self.mode[a] in (1,2,3,4);fields=(Status.SPARSE,a|(b<<5),0,self.values[a])
            elif op==12:
                assert all(self.mode[a*8+i] in (1,2,3,4) for i in range(8) if b&(1<<i));fields=(Status.SPARSE,a,b,sum(self.values[a*8+i]<<i for i in range(8) if b&(1<<i)))
            elif op==9:
                assert self.mode[18]==self.mode[19]==7;fields=(Status.SPARSE,0x27,0,0)
            else:raise AssertionError(op)
            self.cache[t]=(fields,out);return [self.result(s,seq,t,*fields)]+self.output(s,t,out)
        if k==OPEN:
            assert t==self.next;self.next+=1;self.stage[t]=(suffix,{})
            return [self.result(s,seq,t,Status.OPENED)]
        if k==DATA:
            header,parts=self.stage[t];parts[seq]=suffix;return []
        if k==COMMIT:
            if t in self.cache:return [self.result(s,seq,t,*self.cache[t][0])]+self.output(s,t,self.cache[t][1])
            header,parts=self.stage[t];n,op,a,b=header;payload=b''.join(parts[i] for i in range((n+3)//4))[:n];assert crc16(header+payload)==int.from_bytes(suffix[:2],'big')
            assert op==2 and a==0x27 and self.mode[18]==self.mode[19]==7
            if payload:self.i2c_log.append(payload);self.last_i2c=payload[-1]
            out=bytes((self.last_i2c,))*b;fields=(Status.DONE,len(out),((1<<((n+3)//4))-1),0);self.cache[t]=(fields,out)
            return [self.result(s,seq,t,*fields)]+self.output(s,t,out)
        if k==QUERY and t in self.cache:return [self.result(s,seq,t,*self.cache[t][0])]+self.output(s,t,self.cache[t][1])
        if k==READ:
            out=self.cache[t][1];return self.output(s,t,out)[seq:seq+1]
        raise AssertionError((k,t,suffix))
