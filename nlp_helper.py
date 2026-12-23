"""Offline v24 helper host adapter: exclusively owned negotiated CompactLink.
No device discovery, authentication or port open here; explicit operator grants.
"""
from nlp_compact_usb import wire,parse,CONTROL,CONTROL_RESULT,ACK,correlation
FEATURE_HELPER=0x100000
HELP_REQUEST,HELP_RESULT=79,80
class HelperError(RuntimeError):pass
class HelperClient:
    def __init__(self,link):
        if link.identity is None or not link.identity.features&FEATURE_HELPER or link.bridge not in (1,2,3):raise HelperError('v24 helper feature required')
        self.link=link;self.ticket=0;self.uncertain=False;self.target=None;self.active=False
    def _exchange(self,raw,accept,timeout):
        link=self.link;end=link.now()+timeout
        if self.uncertain:raise HelperError('Uncertain prior request; wait expiry and re-provision')
        link._emit(raw)
        while link.now()<end:
            for f in link._pump():
                src,dst,k,seq,p=parse(f)
                if k==ACK and src==link.bridge and not dst and seq==raw[6] and p[0]==raw[3] and p[2:6]==raw[4:6]+raw[-2:] and p[6:]==bytes(2):
                    if p[1] not in (0,1):self.uncertain=True;raise HelperError('Request rejected; no blind retry')
                result=accept(src,dst,k,seq,p)
                if result is not None:return result
                link._receive(f)
        self.uncertain=True;raise HelperError('No correlated result; state uncertain, no automatic retry')
    def grant_local(self,owner,*,authorized=False,timeout=3):
        if authorized is not True or type(owner) is not int or owner not in (0,1,2,3) or owner==self.link.bridge:raise PermissionError('Explicit local owner provisioning required')
        link=self.link;seq=link._next();raw=wire(CONTROL,link.bridge,link.bridge,seq,bytes((5,0,0,0,0,0))+owner.to_bytes(2,'big'))
        return self._exchange(raw,lambda s,d,k,q,p: True if (s,d,k,q,p)==(link.bridge,0,CONTROL_RESULT,seq,bytes((5,owner,0,0,0,0,0,0))) else None,timeout)
    def begin(self,target,*,target_features,authorized=False,fresh_grant=False):
        if authorized is not True or fresh_grant is not True or type(target) is not int or target not in (1,2,3) or target==self.link.bridge or type(target_features) is not int or not target_features&FEATURE_HELPER:raise PermissionError('Fresh explicit grant and peer capability evidence required')
        if self.active or self.target is not None:raise HelperError('One lease only per client')
        self.target=target;self._call(64,0);self.active=True
    def _call(self,op,arg):
        self.ticket+=1
        if self.ticket>0x7fffffff:raise HelperError('Ticket space exhausted')
        t=self.ticket.to_bytes(4,'big');seq=self.link._next();payload=t+bytes((op,arg,0,0));raw=wire(HELP_REQUEST,self.link.bridge,self.target,seq,payload)
        def accept(s,d,k,q,p):
            if (s,d,k,q,p[:6])!=(self.target,self.link.bridge,HELP_RESULT,seq,payload[:6]):return None
            v=int.from_bytes(p[6:],'big')
            if v>(16320 if op==65 else 0):return None
            return v
        return self._exchange(raw,accept,3)
    def write(self,offset,value):
        if not self.active or type(offset) is not int or not 0<=offset<64 or type(value) is not int or not 0<=value<=255:raise ValueError('Active lease and exact byte required')
        self._call(offset,value)
    def sum(self):
        if not self.active:raise HelperError('No active lease')
        return self._call(65,0)
    def release(self):
        if not self.active:raise HelperError('No active lease')
        self._call(66,0);self.active=False
