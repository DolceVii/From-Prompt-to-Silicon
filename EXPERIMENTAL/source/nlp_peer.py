"""Read-only, negotiated host inspection of autonomous peer observations."""
from nlp_batch import FEATURE_PEER_PROFILE,FEATURE_PEER_DIRECTORY,API_BATCH,frame,parse,crc16
from nlp_io import Op

PEER_REQUEST=77;PEER_RESULT=78
STATES={0:"never",1:"pending",2:"sampled",3:"unavailable",4:"timeout",5:"capable",6:"disarmed",7:"identity_changed"}
def peer_id(x):
    if type(x) is not int or x not in (1,2,3):raise ValueError("Peer ID must be provisioned experimental ID 1..3")
    return x
def peer_pin(x):
    if type(x) is not int or x not in (2,3,4,5,6,7,9,10,11,12,14,15,16,17,18,19):raise ValueError("Invalid GPIO")
    return x
def decode_observation(word,node,peer):
    peer_id(node);peer_id(peer)
    if node==peer or type(word) is not int or not 0<=word<=0xffff:raise ValueError("Invalid peer observation")
    pin=peer_pin(word>>8);state=(word&255)>>4;value=word&15
    if state not in STATES or value not in (0,1) or (state!=2 and value):raise ValueError("Malformed peer observation")
    return {"node":node,"peer":peer,"pin":pin,"state":STATES[state],"sample":value if state==2 else None,
            "source":"last_node_observation","fresh_sample_requested":False,"cryptographically_authenticated":False}
def read_observation(io,node,peer):
    peer_id(node);peer_id(peer)
    if node==peer or io.node!=node:raise ValueError("Directed distinct peer pair required")
    if io.version()!=API_BATCH:raise ValueError("Peer API mismatch")
    features=io.call(Op.MAP,6)
    if type(features) is not int or not 0<=features<=0xffffffff or not features&FEATURE_PEER_PROFILE:
        raise ValueError("Peer profile not advertised; no MAP7 sent")
    return decode_observation(io.call(Op.MAP,7,peer),node,peer)

def decode_peer(raw):
    source,target,kind,seq,payload=parse(raw);peer_id(source);peer_id(target)
    t=int.from_bytes(payload[:4],"big");op,pin,status,value=payload[4:];peer_pin(pin)
    field=(status<<8)|value
    if target==source or not t or op not in (0,1) or kind not in (PEER_REQUEST,PEER_RESULT):raise ValueError("Malformed peer header")
    if kind==PEER_REQUEST and ((op==0 and field!=0) or (op==1 and field==0)):raise ValueError("HELLO/READ tag invalid")
    if kind==PEER_RESULT and ((op==0 and field==0) or (op==1 and (status>1 or value>1 or (status and value)))):raise ValueError("HELLO/READ result invalid")
    return {"source":source,"target":target,"kind":kind,"sequence":seq,"ticket":t,"op":op,"pin":pin,"field":field}


def configure_policy(io,node,gateway,enabled,*,operator_authorized=False,verified_safe_input=False):
    """Explicit operator setup only, not a model-facing or auto-retrying tool."""
    peer_id(node);peer_id(gateway)
    if operator_authorized is not True or type(enabled) is not bool or (enabled and verified_safe_input is not True):raise PermissionError("Explicit operator policy and verified wiring required")
    if io.node!=node or getattr(io,"bridge",node)!=gateway:raise PermissionError("Verified discovered gateway mismatch")
    if io.version()!=API_BATCH:raise ValueError("Peer API mismatch")
    features=io.call(Op.MAP,6)
    if type(features) is not int or not 0<=features<=0xffffffff or not features&FEATURE_PEER_PROFILE:raise ValueError("Peer profile unavailable")
    result=io.call(Op.PEER_POLICY,0,0,int(enabled))
    if type(result) is not int or result!=int(enabled):raise RuntimeError("Policy acknowledgement uncertain; inspect state before retry")
    return bool(result)


def discover_peer_bridge(agent,expected_nodes):
    """Discover actual USB-connected identity; no fixed master, no pin actions."""
    expected={peer_id(n) for n in expected_nodes}
    result=agent.discover();bridge=peer_id(result["bridge"])
    nodes={peer_id(n["node"]) for n in result["nodes"] if n["node"] in (1,2,3)}
    if result.get("warnings") or bridge not in nodes or not expected<=nodes:raise ValueError("Incomplete peer discovery; no policy or observations issued")
    return bridge


class PeerHealthTracker:
    """Conservative host-derived link health, not an MCU timestamp. Observing a static sample is not proof of freshness."""
    def __init__(self,now=None,stale_s=5.0):
        import time
        if not 1<=stale_s<=60:raise ValueError("Bounded stale threshold required")
        self.now=now or time.monotonic;self.stale_s=stale_s;self.records={}
    def observe(self,observation):
        key=(observation["node"],observation["peer"]);state=observation["state"];now=self.now()
        prior,confirmed,failed=self.records.get(key,(None,None,False))
        success=state in ("sampled","capable","unavailable")
        if prior=="pending" and success:confirmed=now;failed=False
        if state in ("never","disarmed"):confirmed=None;failed=False
        age=None if confirmed is None else max(0,now-confirmed)
        health="stale" if state in ("timeout","identity_changed") or failed or (age is not None and age>=self.stale_s) else "online" if age is not None else "unknown"
        if state in ("timeout","identity_changed"):confirmed=None;failed=True
        self.records[key]=(state,confirmed,failed)
        return dict(observation,health=health,health_basis="host_observed_transition_only",confirmation_age_ms=None if age is None else round(age*1000),automatic_hardware_action=False)


def read_directory_hint(io,node,peer):
    """Read cache only. Fingerprint is not UID proof, neither complete metadata nor electrical discovery."""
    peer_id(node);peer_id(peer)
    if node==peer or io.node!=node or io.version()!=API_BATCH:raise ValueError("Directed negotiated directory required")
    features=io.call(Op.MAP,6)
    if type(features) is not int or not 0<=features<=0xffffffff or not features&FEATURE_PEER_DIRECTORY:raise ValueError("Directory feature unavailable; no MAP8 sent")
    v=io.call(Op.MAP,8,peer)
    if type(v) is not int or not 0<=v<=0x1ffff or not v&0xffff:raise ValueError("Malformed fingerprint cache")
    return dict(node=node,peer=peer,fingerprint=f"{v&0xffff:04X}",peer_session_capability=bool(v&0x10000),generic_feature_mask=None,identity_authenticated=False,absolute_mcu_age_known=False,scope="session_cached_identity_hint")

class DirectoryHintTracker:
    """Host TTL from an independently observed fresh UID claim only; static cache reads never refresh TTL."""
    def __init__(self,now=None,ttl_s=30.0):
        import time
        if not 1<=ttl_s<=60:raise ValueError("Bounded directory TTL required")
        self.now=now or time.monotonic;self.ttl_s=ttl_s;self.records={}
    def observe(self,hint,*,fresh_uid=None):
        key=(hint["node"],hint["peer"]);fp=int(hint["fingerprint"],16);now=self.now()
        prior,confirmed=self.records.get(key,(None,None))
        if prior!=fp:confirmed=None
        if fresh_uid is not None:
            if type(fresh_uid) is not bytes or len(fresh_uid)!=8 or fresh_uid in (bytes(8),b"\xff"*8):raise ValueError("Invalid direct UID observation")
            actual=crc16(fresh_uid) or 1
            if actual!=fp:confirmed=None;self.records[key]=(fp,None);return dict(hint,host_freshness="mismatch",identity_authenticated=False)
            confirmed=now
        self.records[key]=(fp,confirmed)
        freshness="unknown" if confirmed is None else "stale" if now-confirmed>=self.ttl_s else "recent_fingerprint_match"
        return dict(hint,host_freshness=freshness,identity_authenticated=False,automatic_hardware_action=False)
