"""Legacy v17 ASCII envelope mock; target model shared with native binary tests."""
from collections import deque
from native_gateway_model import NodeModel
from nlp_compact_usb import parse,wire,fnv,FW_REQUESTS,IB_REQUESTS
class LegacyModel:
    def __init__(self,id):
        self.bridge=id;self.models={i:NodeModel(i,1 if i==2 else 2) for i in (1,2,3)};self.models[id].features=0x1ffff;self.rx=deque();self.sent=[];self.closed=False
    def line(self,x):self.rx.append((x+'\n').encode())
    def readline(self):return self.rx.popleft() if self.rx else b''
    def flush(self):pass
    def close(self):self.closed=True
    def write(self,data):
        self.sent.append(data);t=data.decode().split();cmd=t[0]
        if cmd=='DISCOVER':
            for i,n in self.models.items():
                self.line(('NLP-BUS v0.9 ' if i==self.bridge else '')+f'NODE {i} UID {i:016X}');self.line(f'CAPABILITY NODE {i} IO DRIVER IO_RAW PIN 0 TYPE INT32 ACCESS GET SET UNIT RAW');self.line(('READY NODE' if i==self.bridge else 'DESCRIBE DONE NODE')+f' {i} COUNT 1 PROFILE 0');self.line(f'MCU NODE {i} atmega328p'+('b' if n.mcu==2 else '')+' PHY 8000')
        elif cmd in ('GET','SET'):
            d=int(t[1]);assert t[2]=='IO';p=fnv('IO').to_bytes(4,'big')+(int(t[3]).to_bytes(4,'big') if cmd=='SET' else bytes(4));res=self.models[d].dispatch(self.bridge,51 if cmd=='SET' else 50,1,p)[0];value=int.from_bytes(res[11:15],'big');self.line(f'ANSWER NODE {d} IO {value}')
        elif cmd in ('IO','FW'):
            assert t[1]=='RAW';raw=bytes.fromhex(t[2]);s,d,k,seq,p=parse(raw);assert s==self.bridge and d in self.models and (k in IB_REQUESTS if cmd=='IO' else k in FW_REQUESTS)
            self.line(f'{cmd} TX OK {seq}')
            for f in self.models[d].dispatch(s,k,seq,p):self.line(f'{cmd} RX '+f.hex().upper())
        else:raise AssertionError(t)
        return len(data)
