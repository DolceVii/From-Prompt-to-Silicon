"""Explicit transport and operator guard for user-facing host entry points.
The low-level transport remains compatible; this wrapper is not a security sandbox.
"""
import re
from nlp_compact_usb import select_transport,parse,IB_REQUESTS,FW_REQUESTS
from nlp_io import Op
from nlp_batch import QUERY,READ,OPEN,DATA,COMMIT,crc16

class GuardedSession:
    def __init__(self,link,bridge,*,allowed_nodes,allow_write=False,verified_wiring=False,allow_ota=False,allow_metadata=False,advisory_nodes=()):
        if type(bridge) is not int or not 1<=bridge<=65533:raise ValueError('Verified gateway ID required')
        self.link=link;self.bridge=bridge;self.allowed=frozenset(allowed_nodes)
        if not self.allowed or any(type(n) is not int or not 1<=n<=65533 for n in self.allowed):raise ValueError('Explicit node scope required')
        if allow_write is True and verified_wiring is not True:raise PermissionError('Active IO requires verified wiring')
        self.active=allow_write is True and verified_wiring is True;self.ota=allow_ota is True;self.metadata=allow_metadata is True;self.closed=False;self.read_tickets={}
        self.advisory_nodes=frozenset(advisory_nodes);self.advisory_tx={}
        if any(type(n) is not int or n not in self.allowed for n in self.advisory_nodes):raise ValueError('Advisory nodes outside explicit scope')
    def _node(self,n):
        if n!=self.bridge and n not in self.allowed:raise PermissionError('Node outside explicit session scope')
    def _advisory_frame(self,d,k,seq,p):
        """One pure OP14 transaction per opted-in node; exact fragments and digest."""
        ticket=int.from_bytes(p[:4],'big');suffix=p[4:]
        header=bytes((4,14,0,0));tx=self.advisory_tx.get(d)
        if k==OPEN and suffix[1]==14:
            if d not in self.advisory_nodes or not ticket or suffix!=header:
                raise PermissionError('TinyML operation outside explicit advisory scope or malformed')
            if tx is None or tx['ticket']!=ticket:self.advisory_tx[d]={'ticket':ticket,'data':None,'committed':False}
            return True
        if tx is None or ticket!=tx['ticket']:return False
        if k==DATA:
            if seq!=0 or tx['data'] is not None and tx['data']!=suffix:raise PermissionError('Invalid or conflicting advisory fragment')
            tx['data']=suffix;return True
        if k==COMMIT:
            if tx['data'] is None or suffix!=crc16(header+tx['data']).to_bytes(2,'big')+bytes(2):raise PermissionError('Invalid advisory commit digest')
            tx['committed']=True;return True
        if k==QUERY and tx['committed'] and not any(suffix):return True
        if k==READ and tx['committed'] and seq==0 and not any(suffix):return True
        raise PermissionError('Unsupported advisory transaction frame')

    def write(self,data):
        if self.closed:raise RuntimeError('Session closed')
        if type(data) is not bytes or len(data)>128 or not data.endswith(b'\n') or data.count(b'\n')!=1:raise ValueError('One bounded ASCII command required')
        try:cmd=data.decode('ascii').strip();t=cmd.split()
        except UnicodeDecodeError as e:raise ValueError('ASCII command required') from e
        if not t:raise ValueError('Empty command')
        if t==['DISCOVER'] or t==['STATUS'] or t==['FIRMWARE','INFO']:pass
        elif len(t)==2 and t[0]=='DESCRIBE':self._node(int(t[1]))
        elif len(t)==3 and t[0]=='GET' and t[2]=='IO':self._node(int(t[1]))
        elif len(t)==4 and t[0]=='SET' and t[2]=='IO':
            target=int(t[1]);self._node(target);word=int(t[3]);
            if not 0<=word<=0x7fffffff:raise ValueError('Invalid packed IO word')
            op,a,b,c=word.to_bytes(4,'big')
            if op==Op.MAP:
                if a>9 or c or (a in (0,1,2,4,5,6,9) and b) or (a==3 and b>=20) or (a in (7,8) and not 1<=b<=3):raise ValueError('Malformed resource query')
            elif op==17:
                if not self.metadata or target not in self.allowed or a or b or c not in (0,2):raise PermissionError('Only explicitly authorized metadata-only policy or disarm allowed; no sample mode')
            elif not self.active or target not in self.allowed:raise PermissionError('Active pin operations require explicit target scope and verified wiring')
            elif op not in range(2,17):raise ValueError('Unknown active IO opcode')
        elif len(t)==3 and t[1]=='RAW' and t[0] in ('IO','FW'):
            if not re.fullmatch(r'[0-9A-Fa-f]{34}',t[2]):raise ValueError('Exact 17-byte frame required')
            s,d,k,seq,p=parse(bytes.fromhex(t[2]));self._node(d)
            if s!=self.bridge:raise PermissionError('Source ID differs from verified gateway')
            if t[0]=='FW':
                if not self.ota or d not in self.allowed or d==s or k not in FW_REQUESTS:raise PermissionError('Remote OTA requires separate approved-plan permission; self update unsupported')
            else:
                if k not in IB_REQUESTS:raise ValueError('Unsupported batch kind')
                if self.active and d not in self.allowed:raise PermissionError('Active batch target outside scope')
                if self._advisory_frame(d,k,seq,p):return self.link.write(data)
                if not self.active:
                    ticket=int.from_bytes(p[:4],'big');suffix=p[4:]
                    if k==QUERY and ticket==0 and not any(suffix):pass
                    elif k==QUERY and ticket and suffix in (bytes((1,8,0,0)),bytes((1,10,0,0))):self.read_tickets[d]=ticket
                    elif k in (QUERY,READ) and ticket and self.read_tickets.get(d)==ticket and not any(suffix):pass
                    else:raise PermissionError('Only negotiated read-only resource batch queries allowed')
        else:raise PermissionError('Unsupported or destructive command outside guard scope')
        return self.link.write(data)
    def flush(self):return self.link.flush()
    def readline(self):return self.link.readline()
    def close(self):
        if not self.closed:self.closed=True;self.link.close()

def open_guarded(raw,*,transport,expected_gateway,expected_uid=None,allowed_nodes,allow_write=False,verified_wiring=False,allow_ota=False,allow_metadata=False,advisory_nodes=()):
    if transport not in ('legacy','compact'):raise ValueError('Specify legacy or compact; mode is never inferred')
    if (allow_write or allow_ota or allow_metadata or advisory_nodes) and (type(expected_uid) is not str or not re.fullmatch(r'[0-9A-Fa-f]{16}',expected_uid)):raise PermissionError('Active session requires explicit expected USB UID')
    if advisory_nodes and (transport!='compact' or type(expected_gateway) is not int or not 1<=expected_gateway<=65533):raise PermissionError('Advisory requires compact transport and explicit gateway ID')
    link,bridge=select_transport(raw,transport,expected_gateway=expected_gateway,expected_uid=expected_uid)
    return GuardedSession(link,bridge,allowed_nodes=allowed_nodes,allow_write=allow_write,verified_wiring=verified_wiring,allow_ota=allow_ota,allow_metadata=allow_metadata,advisory_nodes=advisory_nodes)
