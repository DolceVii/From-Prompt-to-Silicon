"""Deterministic virtual serial/bus. No COM/hardware. Timing is model only."""
from collections import deque
from dataclasses import dataclass
from nlp_batch import frame,parse,QUERY,READ,RESULT,BYTES,Status
from nlp_read_pipeline import REQUIRED,COMPACT_SUPPORTED_PINS

@dataclass
class Reply:
    due:float
    src:int
    raw:bytes

class VirtualWire:
    timeout=.05
    def __init__(self,nodes=(2,3)):
        self.now=0.;self.gateway=1;self.nodes=nodes;self.lines=deque();self.gq=deque();self.requests=[];self.replies=[]
        self.gdue=0.;self.bus_free=0.;self.tokens={n:100+n*1000 for n in nodes};self.cache={};self.execs={n:0 for n in nodes}
        self.features={1:0x3ff,**{n:0x7fff for n in nodes}};self.uniform={n:(3,(1<<(n+2))) for n in nodes};self.dense={}
        self.drop_result=set();self.drop_all_result=set();self.downgrade_on_stale=set();self.wrong_source=False;self.drop_ack=set();self.drop_admission=set();self.stale=set();self.drop_slot=set();self.fail_queue=False
        self.bad_crc=False;self.wrong_ticket=False;self.wrong_destination=False;self.wrong_seq=False;self.extra_ack=False
        self.partial=False;self.force_early_result=False;self.trace=[];self.max_admitted=0;self.acks=0;self.pending_admitted=0
    def clock(self):return self.now
    def flush(self):pass
    def io(self,serial,node):
        class Probe:
            def version(inner):return 0x0900
            def call(inner,op,a):return self.features[node]
        return Probe()
    def write(self,line):
        assert line.startswith(b'IO RAW ');raw=bytes.fromhex(line[7:]);src,dst,kind,seq,payload=parse(raw)
        assert src==1 and dst in self.nodes and kind in (QUERY,READ)
        if kind==QUERY:assert payload[4:] in (bytes(4),bytes((1,10,0,0)))
        self.requests.append(raw);self.trace.append(('write',dst,seq,self.now))
        if self.fail_queue:self.lines.append(b'QUEUE FULL\r\n');return len(line)
        if dst not in self.drop_admission:self.lines.append(b'IO QUEUED\r\n')
        self.pending_admitted+=1;self.max_admitted=max(self.max_admitted,self.pending_admitted)
        if not self.gq:self.gdue=self.now+(8+(src*17+seq*13)%41)/1000
        self.gq.append(raw);return len(line)
    def _line(self,raw):
        data=b'IO RX '+raw.hex().encode()+b'\r\n'
        if self.partial:self.lines.extend((data[:17],data[17:]))
        else:self.lines.append(data)
    def _reply(self,src,kind,seq,ticket,payload):
        raw=frame(kind,src,1,seq,ticket.to_bytes(4,'big')+payload)
        self.replies.append(Reply(self.now+(8+(src*17+seq*13)%41)/1000,src,raw))
    def _result(self,src,seq,ticket,status,data=b'\0\0\0'):
        self._reply(src,RESULT,seq,ticket,bytes((status,))+data)
    def _target(self,raw):
        _,node,kind,seq,payload=parse(raw);ticket=int.from_bytes(payload[:4],'big')
        if kind==READ:
            old=self.cache.get(node)
            if old and old[0]==ticket and isinstance(old[1],bytes):self._reply(node,BYTES,seq,ticket,old[1][seq*4:seq*4+4].ljust(4,b'\0'))
            else:self._result(node,seq,ticket,Status.INVALID)
            return
        if not ticket:
            self._result(node,seq,self.tokens[node],Status.READY);return
        if node in self.stale:
            self.stale.remove(node);self.tokens[node]+=1
            if node in self.downgrade_on_stale:self.features[node]=0x3fff
            self._result(node,seq,ticket,Status.STALE);return
        cached=self.cache.get(node)
        if ticket==self.tokens[node]:
            self.execs[node]+=1;self.tokens[node]=(ticket+1)&0xffffffff or 1
            if node in self.dense:data=self.dense[node]
            else:
                mode,mask=self.uniform[node];data=(mode,mask)
            self.cache[node]=(ticket,data)
        elif cached and cached[0]==ticket:data=cached[1]
        else:self._result(node,seq,ticket,Status.STALE);return
        if node in self.drop_all_result:return
        if node in self.drop_result:self.drop_result.remove(node);return
        if isinstance(data,bytes):
            self._result(node,seq,ticket,Status.DONE,bytes((len(data),0,0)))
            if ticket==self.tokens[node]-1:
                for slot in range((len(data)+3)//4):
                    if (node,slot) in self.drop_slot:self.drop_slot.remove((node,slot));continue
                    self._reply(node,BYTES,slot,ticket,data[slot*4:slot*4+4].ljust(4,b'\0'))
        else:
            mode,mask=data;packed=(mode<<20)|mask
            self._result(node,seq,ticket,Status.SPARSE,packed.to_bytes(3,'little'))
    def _emit_reply(self,msg):
        src,dst,kind,seq,payload=parse(msg.raw);self.trace.append(('rx',src,seq,self.now))
        if self.bad_crc:self.bad_crc=False;self._line(msg.raw[:-1]+bytes([msg.raw[-1]^1]))
        if self.wrong_source:self.wrong_source=False;self._line(frame(kind,99,1,seq,payload))
        if self.wrong_destination:self.wrong_destination=False;self._line(frame(kind,src,99,seq,payload))
        if self.wrong_seq:self.wrong_seq=False;self._line(frame(kind,src,1,(seq+33)%256,payload))
        if self.wrong_ticket and int.from_bytes(payload[:4],'big') and payload[4]!=Status.READY:
            self.wrong_ticket=False;bad=(int.from_bytes(payload[:4],'big')+700).to_bytes(4,'big')+payload[4:];self._line(frame(kind,src,1,seq,bad))
        self._line(msg.raw)
    def readline(self):
        while not self.lines:
            choices=[]
            if self.gq:choices.append((max(self.gdue,self.bus_free),1,'tx',None))
            # Target queues are FIFO; only each target head can compete for bus.
            heads={}
            for r in self.replies:heads.setdefault(r.src,r)
            for r in heads.values():choices.append((max(r.due,self.bus_free),r.src,'rx',r))
            if not choices:self.now+=.01;return b''
            when,src,typ,msg=min(choices,key=lambda x:(x[0],x[1]))
            if self.force_early_result and self.replies and self.gq:
                r=next(iter(heads.values()));when=max(r.due,self.bus_free);src=r.src;typ='rx';msg=r
            if when>self.now+self.timeout:self.now+=self.timeout;return b''
            self.now=max(self.now,when)+.017625;self.bus_free=self.now+.008
            if typ=='tx':
                raw=self.gq.popleft();_,dst,kind,seq,payload=parse(raw);self.pending_admitted-=1;self.trace.append(('tx',dst,seq,self.now))
                if self.extra_ack:self.extra_ack=False;self.lines.append(f'IO TX OK {(seq+99)%256}\r\n'.encode())
                if dst not in self.drop_ack:self.lines.append(f'IO TX OK {seq}\r\n'.encode());self.acks+=1
                self._target(raw)
            else:self.replies.remove(msg);self._emit_reply(msg)
        return self.lines.popleft()
