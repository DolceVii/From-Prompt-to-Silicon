"""Explicit metadata-only peer policy and cache inspection. No serial opening.
Feature bit22; never call sample configure_policy; no GPIO operations.
"""
from nlp_batch import API_BATCH,FEATURE_PEER_PROFILE
from nlp_io import Op
FEATURE_PEER_METADATA=0x400000
STATES={0:"never",1:"pending",4:"timeout",5:"capable",6:"disarmed",7:"identity_changed",8:"metadata_online"}
def peer_id(x):
    if type(x)!=int or x not in (1,2,3):raise ValueError("peer ID")
    return x
def check(io,node,gateway):
    peer_id(node);peer_id(gateway)
    if io.node!=node or getattr(io,"bridge",node)!=gateway or io.version()!=API_BATCH:raise PermissionError("Directed negotiated gateway required")
    f=io.call(Op.MAP,6)
    if type(f)!=int or not 0<=f<=0xffffffff or f&(FEATURE_PEER_PROFILE|FEATURE_PEER_METADATA)!=(FEATURE_PEER_PROFILE|FEATURE_PEER_METADATA):raise PermissionError("Metadata-only policy unavailable")
def configure_metadata(io,node,gateway,enabled,*,operator_authorized=False):
    if operator_authorized is not True or type(enabled)!=bool:raise PermissionError("Explicit operator authorization required")
    check(io,node,gateway)
    target=2 if enabled else 0
    v=io.call(Op.PEER_POLICY,0,0,target)
    if type(v)!=int or v!=target:raise RuntimeError("Acknowledgement uncertain; no retry")
    return enabled
def decode_metadata(word,node,peer):
    peer_id(node);peer_id(peer)
    if node==peer or type(word)!=int or not 0<=word<=0xffffff:raise ValueError("observation")
    state=(word&255)>>4;low=word&15;marker=(word>>8)&255;count=word>>16
    if state not in STATES or low:raise ValueError("Not metadata-only observation")
    if state==6:
        if count or marker==255:raise ValueError("Malformed disarmed observation")
    elif marker!=255:raise ValueError("Electrical sample policy is not metadata-only")
    return {"node":node,"peer":peer,"state":STATES[state],"status_count":count,"count_saturated":count==255,
            "electrical_sample":None,"identity_authenticated":False,"direct_identity_hint_separate":True,
            "health_basis":"last_confirmed_metadata_status"}
def read_metadata(io,node,gateway,peer):
    check(io,node,gateway);peer_id(peer)
    if node==peer:raise ValueError("Distinct peer required")
    return decode_metadata(io.call(Op.MAP,7,peer),node,peer)
