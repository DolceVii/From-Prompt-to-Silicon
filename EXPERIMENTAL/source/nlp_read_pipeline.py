"""Experimental window-2 read-only metadata pipeline for a legacy v0.9 gateway.
No external writers, other serial clients or active peripheral operations allowed.
No firmware changes; exact 18-byte resource snapshot reconstructed or explicit error.
"""
from dataclasses import dataclass
from collections import deque
import time
import re
from threading import Lock
from nlp_io import IO,Op
from nlp_batch import (frame,parse,decode_result,Status,API_BATCH,QUERY,READ,RESULT,BYTES,
                       FEATURE_BATCH,FEATURE_SEMANTIC,FEATURE_SEMANTIC_QUERY,
                       FEATURE_COMPACT_RESOURCES,COMPACT_SUPPORTED_PINS)

REQUIRED=FEATURE_BATCH|FEATURE_SEMANTIC|FEATURE_SEMANTIC_QUERY|FEATURE_COMPACT_RESOURCES
ACK_RE=re.compile(r"IO TX OK ([0-9]{1,3})\Z")
REJECT={"QUEUE FULL","IO INVALID","JOIN IN PROGRESS"}

class PipelineTransportUncertain(RuntimeError):pass

@dataclass
class Command:
    node:int
    phase:str
    ticket:int
    seq:int
    raw:bytes
    tries:int=0
    sent_at:float|None=None
    admitted_at:float|None=None
    ack_at:float|None=None
    reply:object=None

@dataclass
class Target:
    node:int
    command:Command
    stale_attempts:int=0


def decode_snapshot(raw):
    if len(raw)!=18:raise ValueError("Invalid complete snapshot length")
    supported=int.from_bytes(raw[:4],"big");named=int.from_bytes(raw[4:8],"big")
    modes=[(raw[8+p//2]>>(4*(p&1)))&15 for p in range(20)]
    if supported!=COMPACT_SUPPORTED_PINS or named&~supported:raise ValueError("Invalid supported or named resource mask")
    for p,m in enumerate(modes):
        if m>10 or (m and not supported&(1<<p) and not (p==13 and m==8)):
            raise ValueError("Invalid mode or reserved pin ownership")
    raw_mask=sum(1<<p for p,m in enumerate(modes) if m)
    if raw_mask&named:raise ValueError("Conflicting named and raw ownership")
    return {"snapshot_hex":raw.hex(),"generic_gpio_mask":supported,
            "maps":{"free":supported&~(named|raw_mask),"raw_claimed":raw_mask,"named_claimed":named},
            "modes":modes,"ownership_is_electrical_wiring":False,"snapshot_atomic":True}


def uniform_snapshot(reply):
    packed=reply.size|(reply.bitmap<<8)|((reply.error&255)<<16)
    mode,mask=packed>>20,packed&0xFFFFF
    if bool(mask)!=bool(mode) or mode>10:raise ValueError("Malformed uniform resource bitmap")
    modes=[mode if mask&(1<<p) else 0 for p in range(20)]
    raw=COMPACT_SUPPORTED_PINS.to_bytes(4,"big")+bytes(4)+bytes(modes[p]|(modes[p+1]<<4) for p in range(0,20,2))
    return decode_snapshot(raw)


class ReadPipeline:
    """One exclusive connection. Explicit negotiation before new reads.
    Caller must serialize use of this object and never share serial ownership.
    Abort/recover connection on unconfirmed gateway TX/admission, because v0.9
    queue retries are unbounded and its acknowledgement contains only seq.
    """
    def __init__(self,serial,gateway,nodes,*,window=2,timeout=2.5,fragment_grace=.25,io_factory=IO,clock=time.monotonic):
        if type(gateway) is not int or not 1<=gateway<=65533:raise ValueError("Verified gateway ID required")
        nodes=tuple(nodes)
        if not 1<=len(nodes)<=8 or len(set(nodes))!=len(nodes) or any(type(n) is not int or not 1<=n<=65533 or n==gateway for n in nodes):
            raise ValueError("1..8 distinct remote nodes; gateway cannot be target")
        if type(window) is not int or window not in (1,2):raise ValueError("Only windows one and two supported")
        if not .05<=timeout<=10 or not .01<=fragment_grace<=1:raise ValueError("Invalid response time bound")
        if getattr(serial,"timeout",.2) is None or not 0<getattr(serial,"timeout",.2)<=.25:raise ValueError("Serial readline timeout must be <=0.25 seconds")
        self.ser=serial;self.gateway=gateway;self.nodes=nodes;self.window=window;self.timeout=timeout;self.grace=fragment_grace
        self.factory=io_factory;self.clock=clock;self.tickets={};self.features={};self.negotiated=False;self.negotiation_elapsed_s=None
        self.broken=False;self.blocked={};self.seq=0;self.ready_seqs={n:set() for n in nodes};self.buf=b"";self.lines=deque()
        self.live={};self.admission=None;self.fragments={};self.fallback={};self.current_read=None;self.stats={};self.running=False;self._lock=Lock();self.stale_pending=set()
    def negotiate(self):
        if not self._lock.acquire(blocking=False):raise RuntimeError("Exclusive pipeline is already running")
        try:return self._negotiate()
        finally:self._lock.release()
    def _negotiate(self):
        if self.broken:raise PipelineTransportUncertain("Connection previously uncertain; operator recovery required")
        if self.running:raise RuntimeError("Pipeline already running")
        if self.negotiated:return dict(self.features)
        start=self.clock()
        try:
            g=self.factory(self.ser,self.gateway)
            if g.version()!=API_BATCH or not g.call(Op.MAP,6)&FEATURE_BATCH:
                raise ValueError("Gateway must advertise v0.9 batch capability")
            for n in self.nodes:
                io=self.factory(self.ser,n)
                self.features[n]=io.call(Op.MAP,6) if io.version()==API_BATCH else 0
                if type(self.features[n]) is not int or not 0<=self.features[n]<=0xffffffff:raise ValueError("Invalid advertised feature mask")
        except Exception:
            self.broken=True;raise
        self.negotiated=True;self.negotiation_elapsed_s=self.clock()-start;return dict(self.features)
    def _next_seq(self,node,ready):
        used={t.command.seq for t in self.live.values()}
        if self.current_read is not None:used.add(self.current_read.seq)
        for _ in range(256):
            self.seq=(self.seq+1)&255
            if self.seq in used or (ready and self.seq in self.ready_seqs[node]):continue
            if ready:self.ready_seqs[node].add(self.seq)
            return self.seq
        raise RuntimeError("Readiness sequence space exhausted; new verified session required")
    def _command(self,node,phase,ticket=0,slot=None):
        seq=slot if phase=="fragment" else self._next_seq(node,phase=="ready")
        suffix=bytes((1,10,0,0)) if phase=="snapshot" else bytes(4)
        kind=READ if phase=="fragment" else QUERY
        return Command(node,phase,ticket,seq,frame(kind,self.gateway,node,seq,ticket.to_bytes(4,"big")+suffix))
    def _send(self,c):
        if self.admission is not None:raise AssertionError("Only one untagged admission may be pending")
        c.tries+=1;c.sent_at=self.clock();c.admitted_at=None;c.ack_at=None;c.reply=None;self.admission=c
        self.stats["commands_sent"]+=1
        if c.tries>1:self.stats["exact_retries"]+=1
        try:
            line=b"IO RAW "+c.raw.hex().upper().encode()+b"\n"
            written=self.ser.write(line)
            if written is not None and written!=len(line):raise OSError("Partial serial write")
            self.ser.flush()
        except Exception as exc:raise PipelineTransportUncertain(f"Gateway write/flush uncertain: {exc}") from exc
    def _commands(self):
        values=[x.command for x in self.live.values()]
        if self.current_read is not None:values.append(self.current_read)
        return values
    def _line(self):
        if not self.lines:
            try:chunk=self.ser.readline()
            except Exception as exc:raise PipelineTransportUncertain(f"Serial receive error: {exc}") from exc
            if chunk:
                self.buf+=chunk
                while b"\n" in self.buf:
                    line,self.buf=self.buf.split(b"\n",1)
                    if len(line)>512:raise PipelineTransportUncertain("Oversize serial line")
                    self.lines.append(line.decode("ascii","replace").rstrip("\r"))
                if len(self.buf)>512:raise PipelineTransportUncertain("Oversize partial serial line")
        return self.lines.popleft() if self.lines else ""
    def _pump(self):
        line=self._line();now=self.clock()
        if line=="IO QUEUED":
            if self.admission is None:raise PipelineTransportUncertain("Unexpected untagged gateway admission")
            self.admission.admitted_at=now;self.admission=None;self.stats["admissions"]+=1;return
        if line in REJECT:
            # QUEUE FULL is untagged; even an unrelated gateway announcement can
            # print it. Never guess which command was accepted. Stop all sends.
            raise PipelineTransportUncertain(f"Gateway admission/queue uncertain: {line}")
        m=ACK_RE.fullmatch(line)
        if m:
            seq=int(m[1]);matches=[c for c in self._commands() if c.seq==seq and c.sent_at is not None]
            if len(matches)==1:
                c=matches[0]
                if c.admitted_at is None:raise PipelineTransportUncertain("TX confirmation without matched admission")
                if c.ack_at is None:c.ack_at=now;self.stats["tx_confirmed"]+=1
                else:self.stats["ignored"]+=1
            else:self.stats["ignored"]+=1
            return
        if not line.startswith("IO RX "):return
        try:src,dst,kind,seq,payload=parse(bytes.fromhex(line[6:]))
        except ValueError:self.stats["invalid_crc_or_frame"]+=1;return
        if dst!=self.gateway or kind not in (RESULT,BYTES):self.stats["ignored"]+=1;return
        ticket=int.from_bytes(payload[:4],"big")
        if kind==BYTES:
            # Slot number is the transport sequence for the cached data, not
            # the semantic request sequence. Store only current snapshot ticket.
            current=self.live.get(src)
            expected=(current is not None and current.command.phase=="snapshot" and current.command.ticket==ticket)
            expected=expected or (src in self.fallback and self.fallback[src][0]==ticket)
            if not expected or seq>=5:self.stats["ignored"]+=1;return
            key=(src,ticket,seq);data=payload[4:]
            prior=self.fragments.get(key)
            if prior is not None and prior!=data:raise PipelineTransportUncertain("Conflicting cached resource fragment")
            self.fragments[key]=data
            c=self.current_read
            if c is not None and c.node==src and c.ticket==ticket and c.seq==seq and c.sent_at is not None:c.reply=data
            return
        c=next((x for x in self._commands() if x.node==src and x.seq==seq and x.sent_at is not None and (x.ticket==ticket or x.phase=="ready")),None)
        if c is None:self.stats["ignored"]+=1;return
        try:r=decode_result(payload)
        except ValueError:self.stats["invalid_crc_or_frame"]+=1;return
        if c.phase=="ready" and not ((r.status==Status.READY and r.ticket!=0) or (r.status==Status.BUSY and r.ticket==0)):
            self.stats["ignored"]+=1;return
        if c.phase=="snapshot" and r.status==Status.READY:self.stats["ignored"]+=1;return
        if c.reply is not None and c.reply!=r:raise PipelineTransportUncertain("Conflicting matched semantic results")
        c.reply=r
    def _timeouts(self,c):
        if c.sent_at is None:return False
        now=self.clock()
        if c.admitted_at is None and now-c.sent_at>=self.timeout:
            raise PipelineTransportUncertain(f"Node {c.node}: gateway admission unconfirmed; never resend into unknown queue")
        if c.admitted_at is not None and c.ack_at is None and now-c.admitted_at>=self.timeout:
            raise PipelineTransportUncertain(f"Node {c.node}: gateway TX unconfirmed; never reuse sequence/connection")
        return c.ack_at is not None and c.reply is None and now-c.ack_at>=self.timeout
    def _error(self,node,detail,status="read_failed"):
        self.blocked[node]=detail;self.tickets.pop(node,None)
        return {"node":node,"status":status,"detail":detail,"automatic_retry_allowed":False,"resource_state_unknown":True}
    def _advance(self,t,results):
        c=t.command
        if c.ack_at is None or c.reply is None:return False
        r=c.reply
        if c.phase=="ready":
            if r.status!=Status.READY or not r.ticket or r.size or r.bitmap or r.error:
                results[t.node]=self._error(t.node,"Invalid or busy ticket readiness");return True
            self.tickets[t.node]=r.ticket;t.command=self._command(t.node,"snapshot",r.ticket);return False
        if r.status==Status.STALE and not (r.size or r.bitmap or r.error) and t.stale_attempts==0:
            t.stale_attempts+=1;self.stats["explicit_stale_reissues"]+=1;self.tickets.pop(t.node,None)
            self.stale_pending.add(t.node);return True
        if r.status in (Status.SPARSE,Status.DONE):
            self.tickets[t.node]=(c.ticket+1)&0xffffffff or 1
            if r.status==Status.SPARSE:
                try:result=uniform_snapshot(r)
                except ValueError as exc:results[t.node]=self._error(t.node,str(exc));return True
                results[t.node]=dict(result,node=t.node,status="ok",encoding="uniform",source="live",feature_mask=self.features[t.node],feature_evidence="session_negotiated");return True
            if r.size in (10,18) and not r.bitmap and not r.error:
                self.fallback[t.node]=(c.ticket,r.size);return True
        results[t.node]=self._error(t.node,f"Snapshot result rejected/malformed: {r.status.name}");return True
    def _read_fragments(self,node,ticket,size):
        # Pipeline fully drained. Exactly one cached READ at a time; no new
        # semantic ticket for a mixed/named response, and no active writes.
        needed=(size+3)//4;end=self.clock()+self.grace
        while any((node,ticket,i) not in self.fragments for i in range(needed)) and self.clock()<end:self._pump()
        for slot in range(needed):
            key=(node,ticket,slot)
            if key in self.fragments:continue
            c=self._command(node,"fragment",ticket,slot=slot);self.current_read=c
            self._send(c)
            while c.ack_at is None or c.reply is None:
                self._pump()
                if self._timeouts(c):
                    if c.tries>=2:raise ValueError("Cached output fragment unavailable after exact retry")
                    self._send(c)
            if not isinstance(c.reply,bytes):raise ValueError("Target rejected cached output read")
            self.current_read=None
        raw=b"".join(self.fragments[node,ticket,i] for i in range(needed))
        if any(raw[size:]):raise ValueError("Malformed resource fragment padding")
        raw=raw[:size]
        if size==10:raw=COMPACT_SUPPORTED_PINS.to_bytes(4,"big")+bytes(4)+raw
        out=decode_snapshot(raw)
        return dict(out,node=node,status="ok",source="live",encoding="mixed" if size==10 else "full",feature_mask=self.features[node],feature_evidence="session_negotiated")
    def read(self,nodes=None):
        if not self._lock.acquire(blocking=False):raise RuntimeError("Exclusive pipeline is already running")
        try:return self._read(nodes)
        finally:self._lock.release()
    def _read(self,nodes=None):
        if self.running:raise RuntimeError("Exclusive pipeline is already running")
        if self.broken:raise PipelineTransportUncertain("Connection previously uncertain; operator recovery required")
        selected=tuple(self.nodes if nodes is None else nodes)
        if not selected or len(set(selected))!=len(selected) or any(type(n) is not int or n not in self.nodes for n in selected):raise ValueError("Targets must be distinct startup-selected nodes")
        self._negotiate();self.running=True;start=self.clock()
        self.stats=dict(commands_sent=0,admissions=0,tx_confirmed=0,exact_retries=0,explicit_stale_reissues=0,ignored=0,invalid_crc_or_frame=0)
        self.live={};self.admission=None;self.fragments={};self.fallback={};self.current_read=None;self.stale_pending=set();stale_reissued=set()
        results={};pending=deque()
        for n in selected:
            if n in self.blocked:results[n]={"node":n,"status":"blocked","detail":self.blocked[n],"automatic_retry_allowed":False,"resource_state_unknown":True}
            elif self.features[n]&REQUIRED!=REQUIRED:results[n]={"node":n,"status":"unsupported","detail":"Explicit compact legacy semantic capability absent; use sequential API in a separate idle session","resource_state_unknown":True}
            else:pending.append(n)
        transport_error=None
        try:
            while pending or self.live or self.stale_pending:
                if not pending and not self.live and self.stale_pending:
                    # STALE may indicate reset or changed firmware. Re-negotiate
                    # explicit feature bits only after all pipelined RX/TX is
                    # complete. Legacy text IO cannot share an active demux.
                    drain_until=self.clock()+self.timeout
                    while self.lines or self.buf:
                        if self.clock()>=drain_until:raise PipelineTransportUncertain("Incomplete buffered line before feature revalidation")
                        self._pump()
                    for n in sorted(self.stale_pending):
                        io=self.factory(self.ser,n)
                        f=io.call(Op.MAP,6) if io.version()==API_BATCH else 0
                        if type(f) is not int or not 0<=f<=0xffffffff:raise ValueError("Invalid target feature mask after STALE")
                        self.features[n]=f;stale_reissued.add(n)
                        if f&REQUIRED==REQUIRED:pending.append(n)
                        else:results[n]=self._error(n,"Target no longer advertises compact semantic feature after STALE","unsupported")
                    self.stale_pending.clear()
                # Process completed or timed-out replies before admitting new work.
                for n,t in list(self.live.items()):
                    if self._advance(t,results):del self.live[n];continue
                    c=t.command
                    if self._timeouts(c):
                        if c.tries>=2:
                            results[n]=self._error(n,"No semantic result after exact confirmed-TX retry","read_uncertain");del self.live[n]
                        elif self.admission is None:self._send(c)
                # Fill window with distinct targets; never send two untagged admissions.
                while pending and len(self.live)<self.window:
                    n=pending.popleft();ticket=self.tickets.get(n,0)
                    self.live[n]=Target(n,self._command(n,"snapshot" if ticket else "ready",ticket),stale_attempts=int(n in stale_reissued))
                if self.admission is None:
                    c=next((t.command for t in self.live.values() if t.command.sent_at is None),None)
                    if c is not None:self._send(c)
                if self.live:self._pump()
            # At this point all pipeline TX acknowledgements/results are accounted
            # for. Sequential cached fragments may repair each dense snapshot.
            for n,(ticket,size) in list(self.fallback.items()):
                try:results[n]=self._read_fragments(n,ticket,size)
                except ValueError as exc:results[n]=self._error(n,str(exc),"read_uncertain")
                finally:self.current_read=None
        except PipelineTransportUncertain as exc:
            self.broken=True;transport_error=str(exc)
            for n in selected:
                if n not in results:results[n]=self._error(n,transport_error,"transport_uncertain")
        except Exception as exc:
            # Never continue a session if an unexpected host failure can leave
            # unconfirmed transport or stale ticket state.
            self.broken=True;transport_error=f"Host pipeline stopped: {exc}"
            for n in selected:
                if n not in results:results[n]=self._error(n,transport_error,"transport_uncertain")
        finally:self.running=False
        return {"nodes":[results[n] for n in selected],"window":self.window,"elapsed_s":self.clock()-start,
                "stats":dict(self.stats),"transport_uncertain":self.broken,"transport_error":transport_error,
                "read_only_metadata":True,"initial_negotiation_elapsed_s":self.negotiation_elapsed_s,"timing_context":"host_session_elapsed_not_wire_measurement"}
