"""Scoped v48 local authenticated ENTRY only; no uploader, COM open, DTR, key reads or retry.
Caller owns verified exclusive CompactLink serial epoch and operator-approved recovery plan.
"""
from dataclasses import dataclass
import hmac
from nlp_compact_usb import CompactLink, wire, parse, SYNC, ACK as USB_ACK, IDENTITY, INFO
from nlp_safe_session import GuardedSession
FEATURE=0x02000000; ENTER=30; ENTER_LO=42; ENTER_HI=43; FW_ACK=38; FW_ERROR=39
ALLOWED=(ENTER,ENTER_LO,ENTER_HI)

class EntryUncertain(RuntimeError):pass
class EntryRejected(RuntimeError):
    def __init__(self,kind,status):
        super().__init__('Local entry explicitly rejected');self.kind=kind;self.status=status

@dataclass(frozen=True)
class EntryResult:
    node:int
    final_ack_verified:bool
    bootloader_transition_pending:bool
    next_action:str='Verify direct bootloader separately on same open serial link; no blind retry'

class LocalEntry:
    def __init__(self,guard,expected_node,expected_uid,sign,*,operator_authorized=False,recovery_verified=False,exclusive_transport_verified=False,timeout=2.0):
        if operator_authorized is not True or recovery_verified is not True or exclusive_transport_verified is not True:raise PermissionError('Explicit local recovery/OTA plan and exclusive transport required')
        if type(expected_node) is not int or not 1<=expected_node<=65533 or type(expected_uid) is not bytes or len(expected_uid)!=8 or expected_uid in (bytes(8),b'\xff'*8) or not callable(sign):raise ValueError('Verified node, UID and signer required')
        if not isinstance(guard,GuardedSession) or not isinstance(guard.link,CompactLink):raise PermissionError('Verified guarded compact session required')
        if not .1<=timeout<=3:raise ValueError('Bounded timeout 0.1..3s')
        self.guard=guard;self.link=guard.link;self.node=expected_node;self.uid=expected_uid;self.sign=sign;self.timeout=timeout;self.used=False
        self._check()
    def _check(self):
        g,l=self.guard,self.link;d=l.identity
        if g.closed or not g.ota or self.node not in g.allowed or g.bridge!=self.node or l.bridge!=self.node or l.fault or d is None or d.node!=self.node or d.api!=0x900 or d.features&FEATURE!=FEATURE or not hmac.compare_digest(bytes.fromhex(d.uid),self.uid):raise PermissionError('Local feature, identity or operator scope missing')
        if l.acks or l.semantic is not None or l.control is not None or l.lines or l.raw_frames or l.decoder.buf or getattr(l.raw,'in_waiting',0):raise PermissionError('Not a clean exclusive quiescent USB session')
    def _invalidate(self):
        # Raw connection stays open, no close/open/reset. Other generic commands fail via CompactLink.
        self.link.bridge=None;self.link.fault='Local entry attempted; new verified session required';self.link.acks.clear();self.link.lines.clear();self.link.semantic=None;self.link.control=None
        self.guard.ota=False;self.guard.active=False;self.guard.metadata=False
    def _send(self,kind,value,deadline):
        if kind not in ALLOWED or type(value) is not bytes or len(value)!=4 or (kind==ENTER and value!=bytes(4)):raise ValueError('Only canonical local ENTRY phases')
        l=self.link;seq=l._next();packet=wire(kind,self.node,self.node,seq,bytes(4)+value)
        until=min(deadline,l.now()+self.timeout)
        if l.now()>=until:raise EntryUncertain('Entry deadline expired; no retry')
        encoded=SYNC+packet
        if l.raw.write(encoded)!=len(encoded):raise EntryUncertain('Short local entry write; no retry')
        l.raw.flush()
        while l.now()<until:
            for raw in l._pump():
                src,dst,k,s,p=parse(raw)
                if k in (IDENTITY,INFO) and src==self.node and dst==0:
                    # No handshake/rejoin during authenticated entry; fail closed.
                    raise EntryUncertain('USB session changed during local entry')
                if k==USB_ACK and src==self.node and dst==0 and s==seq and p[0]==kind:
                    if p[2:4]!=self.node.to_bytes(2,'big') or p[4:6]!=packet[-2:] or p[6:]!=bytes(2):continue
                    if p[1] in (2,3,4):raise EntryRejected(kind,p[1])
                    raise EntryUncertain('Unexpected USB transport ACK; no retry')
                if (src,dst,s,p[0])!=(self.node,self.node,seq,kind) or k not in (FW_ACK,FW_ERROR):continue
                if p[2:4]!=bytes(2):raise EntryUncertain('Noncanonical firmware entry reply')
                if k==FW_ERROR:raise EntryRejected(kind,p[1])
                if kind==ENTER:
                    if p[1]!=1 or p[4:]==bytes(4):raise EntryUncertain('Missing nonce challenge; no unauthenticated fallback')
                    return p[4:]
                if p[1] or p[4:]!=bytes(4):raise EntryUncertain('Noncanonical entry-phase ACK')
                return b''
        raise EntryUncertain('No correlated local firmware ACK; no retry')
    def execute(self):
        if self.used:raise PermissionError('This entry attempt is single use')
        self._check();self.used=True;deadline=self.link.now()+12
        try:
            nonce=self._send(ENTER,bytes(4),deadline)
            tag=self.sign(self.uid+nonce+self.node.to_bytes(2,'big')+b'ENTR')
            if type(tag) is not bytes or len(tag)!=8:raise ValueError('Signer must return 8-byte existing protocol MAC')
            self._send(ENTER_LO,tag[:4],deadline)
            self._send(ENTER_HI,tag[4:],deadline)
            return EntryResult(self.node,True,True)
        finally:self._invalidate()
