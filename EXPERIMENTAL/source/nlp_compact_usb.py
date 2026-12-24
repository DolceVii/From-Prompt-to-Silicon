"""v22 binary USB transport and compatibility adapter. No port opens in this module."""
from collections import deque,OrderedDict
from dataclasses import dataclass
import re,time,secrets
from nlp_batch import parse,crc16

SYNC=b"\xA5\x5A"
HELLO,IDENTITY,INFO,ACK,CONTROL,CONTROL_RESULT=range(224,230)
FEATURE_COMPACT_USB=0x80000
IB_REQUESTS={69,70,71,72,74,76}
FW_REQUESTS=set(range(30,38))|{42,43,44,45}
DRIVERS={1:"GPIO_OUT",2:"GPIO_IN",3:"PWM",4:"ADC",5:"DS18B20",6:"GPIO_PULLUP",7:"TMP102",8:"IO_RAW"}
TYPES={1:"BOOL",2:"INT32",3:"MILLI32"}
NAME=re.compile(r"[A-Z0-9_-]{1,16}\Z")
UNIT=re.compile(r"[!-~]{0,4}\Z")
class CompactUnavailable(RuntimeError): pass
def node(n):
    if type(n) is not int or not 1<=n<=65533:raise ValueError("Invalid node")
    return n
def wire(kind,source,dest,seq,payload=bytes(8)):
    if type(kind) is not int or not 0<=kind<=255 or type(source) is not int or type(dest) is not int or not 0<=source<=65533 or not 0<=dest<=65533 or type(seq) is not int or not 0<=seq<=255 or type(payload) is not bytes or len(payload)!=8:raise ValueError("Invalid frame")
    raw=source.to_bytes(2,"big")+bytes((2,kind))+dest.to_bytes(2,"big")+bytes((seq,))+payload
    return raw+crc16(raw).to_bytes(2,"big")
def fnv(name):
    if not NAME.fullmatch(name):raise ValueError("Invalid name")
    h=2166136261
    for b in name.encode("ascii"):h=((h^b)*16777619)&0xffffffff
    return h
def correlation(raw):
    src,dst,k,seq,_=parse(raw)
    return (k,seq,dst,int.from_bytes(raw[-2:],"big"))

class StreamDecoder:
    """Fixed sync + existing 17B CRC. Bounded resync; corrupted bytes never become valid without CRC."""
    def __init__(self):self.buf=bytearray()
    def feed(self,data):
        self.buf.extend(data);out=[]
        while True:
            i=self.buf.find(SYNC)
            if i<0:
                self.buf[:]=self.buf[-1:] if self.buf.endswith(SYNC[:1]) else b"";break
            if i:del self.buf[:i]
            if len(self.buf)<19:break
            raw=bytes(self.buf[2:19])
            try:parse(raw)
            except ValueError:del self.buf[0];continue
            del self.buf[:19];out.append(raw)
        return out

@dataclass(frozen=True)
class Bridge:
    node:int
    uid:str
    features:int
    api:int
    mcu:str
    phy_bps:int

class CompactLink:
    """One exclusive serial owner. Adapter translates only explicitly supported internal commands."""
    def __init__(self,serial,*,now=time.monotonic,hello_seq=None):
        self.raw=serial;self.now=now;self.decoder=StreamDecoder();self.lines=deque(maxlen=256)
        self.bridge=None;self.identity=None;self.seq=secrets.randbelow(256) if hello_seq is None else hello_seq&255;self.acks=OrderedDict();self.fault=None
        self.semantic=None;self.control=None;self.desc=OrderedDict();self.raw_frames=deque()
    def _emit(self,raw):
        self.raw.write(SYNC+raw);self.raw.flush()
    def _pump(self):
        amount=max(1,min(128,getattr(self.raw,"in_waiting",0)))
        data=self.raw.read(amount)
        return self.decoder.feed(data) if data else []
    def establish(self,timeout=8,expected_gateway=None,expected_uid=None):
        """Read-only handshake. No ASCII fallback and no active send before verified identity."""
        if self.bridge is not None or self.fault:raise RuntimeError("Already negotiated or session closed; create a fresh link")
        if expected_gateway is not None:node(expected_gateway)
        if expected_uid is not None and (type(expected_uid) is not str or not re.fullmatch(r"[0-9A-Fa-f]{16}",expected_uid)):raise ValueError("Invalid expected gateway UID")
        # Drop stale buffered HELLO responses before a fresh sequence. This is not cryptographic authentication.
        reset=getattr(self.raw,"reset_input_buffer",None)
        if callable(reset):reset()
        self.acks.clear();self.desc.clear();self.lines.clear();self.semantic=None;self.control=None;self.decoder=StreamDecoder()
        seq=self._next();request=wire(HELLO,0,0,seq);self._emit(request);start=self.now();end=start+timeout;retry=start+.75
        uid=None;info=None;source=None
        while self.now()<end:
            if self.now()>=retry:
                self._emit(request);retry=self.now()+.75 # read-only HELLO may precede join completion
            for raw in self._pump():
                src,dst,k,s,p=parse(raw)
                if dst or s!=seq or k not in (IDENTITY,INFO):continue
                node(src)
                if source is not None and src!=source:raise CompactUnavailable("Conflicting local USB identities")
                source=src
                if k==IDENTITY:
                    if p in (bytes(8),b"\xff"*8) or uid is not None and p!=uid:raise CompactUnavailable("Invalid/conflicting local UID")
                    uid=p
                else:
                    if info is not None and info!=p:raise CompactUnavailable("Conflicting local USB feature data")
                    info=p
                if uid is None or info is None:continue
                features=int.from_bytes(info[:4],"big");api=int.from_bytes(info[4:6],"big")
                mcu={1:"atmega328p",2:"atmega328pb"}.get(info[6]);phy=info[7]
                if api!=0x900 or features&FEATURE_COMPACT_USB==0 or features&0x3ff!=0x3ff or mcu is None or phy not in (1,2,4,8,12,16):
                    raise CompactUnavailable("Binary profile negotiation failed")
                if expected_gateway is not None and expected_gateway!=source:raise CompactUnavailable("USB identity differs from expected gateway")
                if expected_uid is not None and uid.hex().upper()!=expected_uid.upper():raise CompactUnavailable("USB UID differs from expected gateway UID")
                self.bridge=source;self.identity=Bridge(source,uid.hex().upper(),features,api,mcu,phy*1000)
                return self.identity
        raise CompactUnavailable("No verified compact HELLO; select a verified legacy transport explicitly, no automatic fallback")
    def _next(self):self.seq=(self.seq+1)&255;return self.seq
    def _fail(self,reason):
        self.fault=reason;self.bridge=None;self.acks.clear();self.lines.clear();self.semantic=None;self.control=None
        raise CompactUnavailable(reason)
    def _line(self,s):
        if len(self.lines)==self.lines.maxlen:self._fail("USB host response overflow; reconnect and inspect before further actions")
        self.lines.append((s+"\n").encode("ascii"))
    def _status(self):
        d=self.identity
        self._line(f"NLP-BUS v22 NODE {d.node} UID {d.uid}")
        self._line(f"MCU NODE {d.node} {d.mcu} PHY {d.phy_bps}")
        self._line(f"READY NODE {d.node} COUNT 1 PROFILE 0")
        self._line(f"CAPABILITY NODE {d.node} IO DRIVER IO_RAW PIN 0 TYPE INT32 ACCESS GET SET UNIT RAW")
    def _track(self,raw):
        key=correlation(raw)
        if any(k[:2]==key[:2] and k!=key for k in self.acks):raise RuntimeError("Prior TX with same kind/seq uncertain; no blind reuse")
        if key not in self.acks and len(self.acks)>=64:self._fail("USB TX acknowledgement ledger full; reconnect and inspect before further actions")
        self.acks[key]=True;self.acks.move_to_end(key)
        self._emit(raw)
    def write(self,data):
        if self.bridge is None or self.fault:raise CompactUnavailable("Negotiate identity before sending; reconnect after fault")
        if type(data) is not bytes or not data.endswith(b"\n") or data.count(b"\n")!=1:raise ValueError("Single internal command required")
        try:t=data.decode("ascii").strip().split()
        except UnicodeDecodeError as e:raise ValueError("Unsupported host command encoding") from e
        if not t:raise ValueError("Empty command")
        cmd=t[0].upper()
        if cmd in ("IO","FW") and len(t)==3 and t[1].upper()=="RAW":
            raw=bytes.fromhex(t[2]);src,dst,k,seq,p=parse(raw)
            if src!=self.bridge or not 1<=dst<=65533 or (cmd=="IO" and k not in IB_REQUESTS) or (cmd=="FW" and (k not in FW_REQUESTS or dst==src)):raise ValueError("Invalid directed raw command")
            self._track(raw)
        elif cmd in ("GET","SET") and len(t)==(3 if cmd=="GET" else 4):
            if self.semantic is not None:raise RuntimeError("Prior semantic outcome uncertain; inspect/recover, no blind retry")
            target=node(int(t[1]));name=t[2].upper();h=fnv(name)
            value=0 if cmd=="GET" else int(t[3])
            if not -(1<<31)<=value<(1<<31):raise ValueError("Signed decimal out of range")
            raw=wire(50 if cmd=="GET" else 51,self.bridge,target,self._next(),h.to_bytes(4,"big")+(value&0xffffffff).to_bytes(4,"big"))
            self._track(raw);self.semantic=(target,raw[6],h,name,correlation(raw))
        elif cmd=="DISCOVER" and len(t)==1:
            self.desc.clear();self._status();self._track(wire(1,self.bridge,0,self._next()))
        elif cmd=="STATUS" and len(t)==1:self._status()
        elif cmd=="DESCRIBE" and len(t)==2:
            target=node(int(t[1]))
            if target==self.bridge:self._status()
            else:self._track(wire(67,self.bridge,target,self._next()))
        elif cmd=="FIRMWARE" and len(t)==2 and t[1].upper()=="INFO":self._control(1)
        elif cmd=="IDENTIFY" and len(t)==2:
            target=node(int(t[1]))
            if target==self.bridge:self._control(4)
            else:self._track(wire(22,self.bridge,self.bridge,self._next(),bytes((0,0,2,0))+target.to_bytes(4,"big")))
        else:raise ValueError("Unsupported compact command; use typed IO or explicit operator control")
        return len(data)
    def _control(self,op,arg=0):
        if self.control is not None:raise RuntimeError("Prior control outcome uncertain")
        raw=wire(CONTROL,self.bridge,self.bridge,self._next(),bytes((op,0,0,0,0,0))+arg.to_bytes(2,"big"))
        self._track(raw);self.control=(op,raw[6],correlation(raw))
    def operator_control(self,op,arg=0,*,authorized=False):
        if authorized is not True or op not in (2,3) or type(arg) is not int or (op==2 and not 1<=arg<=65533) or (op==3 and arg):raise PermissionError("Explicit local ID/UID management permission required")
        self._control(op,arg)
    def _descriptor(self,src,dst,k,seq,p):
        key=(src,dst,seq,int.from_bytes(p[:4],"big"))
        r=self.desc.setdefault(key,{})
        self.desc.move_to_end(key)
        while len(self.desc)>64:self.desc.popitem(last=False)
        index=k-56;part=p[4:]
        if index in r and r[index]!=part:self.desc.pop(key,None);self._line(f"INCOMPLETE DESCRIPTOR NODE {src}");return
        r[index]=part
        if index!=5:return
        try:
            if len(r)!=6:raise ValueError()
            name=b"".join(r[i] for i in range(4)).split(b"\0",1)[0].decode("ascii");unit=r[4].split(b"\0",1)[0].decode("ascii")
            d,pin,t,access=r[5]
            if not NAME.fullmatch(name) or not UNIT.fullmatch(unit) or fnv(name)!=key[3] or d not in DRIVERS or t not in TYPES or access not in (1,3):raise ValueError()
            self._line(f"CAPABILITY NODE {src} {name} DRIVER {DRIVERS[d]} PIN {pin} TYPE {TYPES[t]} ACCESS {'GET SET' if access==3 else 'GET'} UNIT {unit or '-'}")
        except (ValueError,UnicodeDecodeError):self._line(f"INCOMPLETE DESCRIPTOR NODE {src}")
        finally:self.desc.pop(key,None)
    def _receive(self,raw):
        src,dst,k,seq,p=parse(raw)
        if self.bridge is None or self.fault or not 1<=src<=65533:return
        if src==self.bridge and ((k==IDENTITY and dst==0) or (k==21 and src==dst)) and p.hex().upper()!=self.identity.uid:self._fail("Gateway UID changed during USB session")
        if k==INFO and src==self.bridge and dst==0:
            expected=self.identity.features.to_bytes(4,"big")+self.identity.api.to_bytes(2,"big")+bytes((1 if self.identity.mcu=="atmega328p" else 2,self.identity.phy_bps//1000))
            if p!=expected:self._fail("Gateway feature/hardware identity changed during USB session")
        if k==ACK:
            if src!=self.bridge or dst!=0 or p[6:]!=bytes(2):return
            key=(p[0],seq,int.from_bytes(p[2:4],"big"),int.from_bytes(p[4:6],"big"))
            if key not in self.acks:return
            status=p[1]
            if status==1:
                if p[0] not in IB_REQUESTS and p[0] not in FW_REQUESTS:self.acks.pop(key,None)
                return
            self.acks.pop(key,None)
            if status==0:
                if p[0] in IB_REQUESTS:self._line(f"IO TX OK {seq}")
                elif p[0] in FW_REQUESTS:self._line(f"FW TX OK {seq}")
            elif status in (2,3,4):
                if p[0] in IB_REQUESTS:self._line("IO INVALID" if status==2 else "QUEUE FULL")
                elif p[0] in FW_REQUESTS:self._line("FW INVALID" if status==2 else "QUEUE FULL")
                elif p[0] in (50,51):
                    if self.semantic is not None and self.semantic[4]==key:
                        self.semantic=None;self._line({2:"INVALID SEMANTIC",3:"REQUEST BUSY",4:"NO CONFIRMATION"}[status])
                elif p[0]==CONTROL and self.control is not None and self.control[2]==key:self.control=None;self._line("INVALID CONTROL")
                else:self._line("INVALID COMMAND")
            return
        if k==CONTROL_RESULT:
            if src==self.bridge and dst==0 and self.control is not None and self.control[:2]==(p[0],seq) and p[2:]==bytes(6) and (p[1] in (0,1) if p[0]==1 else p[1]==0):
                op=self.control[0];self.acks.pop(self.control[2],None);self.control=None
                if op==1:self._line("BOOTLOADER PRESENT" if p[1]==1 else "BOOTLOADER NOT INSTALLED")
                elif op==4:self._line("IDENTIFY LOCAL")
                else:self._line("CONTROL OK; RECONNECT");self.bridge=None
            return
        if k in (73,75) and dst==self.bridge:self._line("IO RX "+raw.hex().upper());return
        if k in (38,39) and dst==self.bridge:self._line("FW RX "+raw.hex().upper());return
        if k==21 and src==dst and p not in (bytes(8),b"\xff"*8):self._line(f"NODE {src} UID {p.hex().upper()}");return
        if k in range(56,62) and dst in (0,self.bridge):self._descriptor(src,dst,k,seq,p);return
        if k==68 and dst==self.bridge and p[4]<=5 and p[5]<=3 and p[6] in (1,2) and p[7] in (1,2,4,8,12,16):
            self._line(f"DESCRIBE DONE NODE {src} COUNT {p[4]} PROFILE {p[5]}")
            self._line(f"MCU NODE {src} {'atmega328p' if p[6]==1 else 'atmega328pb'} PHY {p[7]*1000}");return
        if k==23 and dst==self.bridge:self._line(f"IDENTIFY NODE {src}");return
        if k in (52,53,54,55) and dst==self.bridge and self.semantic is not None:
            target,s,h,name,key=self.semantic
            if src!=target or seq!=s or int.from_bytes(p[:4],"big")!=h:return
            self.acks.pop(key,None);self.semantic=None
            if k==55:self._line(f"ERROR NODE {src} {name} UNAVAILABLE/INVALID");return
            v=int.from_bytes(p[4:],"big",signed=True)
            out=("ON" if v else "OFF") if k==52 else (f"{'-' if v<0 else ''}{abs(v)//1000}.{abs(v)%1000:03d}" if k==54 else str(v))
            self._line(f"ANSWER NODE {src} {name} {out}")
    def readline(self):
        if not self.lines:
            for raw in self._pump():self._receive(raw)
        return self.lines.popleft() if self.lines else b""
    def flush(self):self.raw.flush()
    def close(self):
        self.bridge=None;self.fault="Closed session";self.raw.close()


def select_transport(serial,mode,*,expected_gateway=None,expected_uid=None,timeout=8):
    """Explicit operator-selected protocol. No downgrade after failed compact negotiation."""
    if mode=="compact":
        link=CompactLink(serial);identity=link.establish(timeout=timeout,expected_gateway=expected_gateway,expected_uid=expected_uid);return link,identity.node
    if mode=="legacy":
        from nlp_agent import Agent
        a=Agent(connection=serial);result=a.discover();bridge=node(result["bridge"])
        if result.get("warnings") or expected_gateway is not None and bridge!=expected_gateway:raise CompactUnavailable("Legacy gateway not verified")
        if expected_uid is not None:
            if type(expected_uid) is not str or not re.fullmatch(r"[0-9A-Fa-f]{16}",expected_uid):raise ValueError("Invalid expected gateway UID")
            uid=next((x.get("uid") for x in result["nodes"] if x.get("node")==bridge),None)
            if uid!=expected_uid.upper():raise CompactUnavailable("Legacy gateway UID differs from expected")
        return serial,bridge
    raise ValueError("Choose compact or legacy explicitly")
