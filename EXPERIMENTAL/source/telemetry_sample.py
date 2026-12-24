"""Read-only, no serial opening. Same guarded IO and fresh volatile maps.
One fresh static capability negotiation is shared *only* within one sample."""
from nlp_io import Op
from nlp_batch import API_BATCH, FEATURE_PEER_PROFILE
from periodic_host import FEATURE, MASK, number
from nlp_metadata_peer import FEATURE_PEER_METADATA, peer_id, decode_metadata

def decode_status(v):
    number(v,0,(1<<26)-1)
    mode=v&3;reason=(v>>2)&7;pin=(v>>5)&31;owner=v>>10
    if mode>3 or reason>4 or (mode==0 and owner) or (mode and not owner) or (mode==1 and not MASK&(1<<pin)) or (mode!=1 and pin!=31):
        raise RuntimeError('Malformed service status')
    return {'mode':mode,'owner':owner,'pin':pin if mode==1 else None,'reason':reason}

def sample(io,node,gateway,peers,*,verified_identity=False):
    if verified_identity is not True:raise PermissionError('Verified identity required')
    peer_id(node);peer_id(gateway)
    peers=tuple(peers)
    if len(set(peers))!=len(peers):raise ValueError('Duplicate peer')
    for peer in peers:
        peer_id(peer)
        if node==peer:raise ValueError('Distinct peer required')
    if io.node!=node or getattr(io,'bridge',node)!=gateway or io.version()!=API_BATCH:
        raise PermissionError('Directed negotiated gateway required')
    f=io.call(Op.MAP,6)
    bits=FEATURE|FEATURE_PEER_PROFILE|FEATURE_PEER_METADATA
    if type(f)!=int or not 0<=f<=0xffffffff or f&bits!=bits:
        raise PermissionError('Periodic or metadata-only feature unavailable')
    status=decode_status(io.call(Op.MAP,9))
    maps=io.maps()                           # 3 fresh, never cached
    if not isinstance(maps,dict) or set(maps)!= {'free','raw_claimed','named_claimed'} or any(type(v) is not int or not 0<=v<(1<<20) for v in maps.values()):raise RuntimeError('Malformed resource maps')
    if maps['free']&(maps['raw_claimed']|maps['named_claimed']) or maps['raw_claimed']&maps['named_claimed']:raise RuntimeError('Overlapping resource maps')
    observations={peer:decode_metadata(io.call(Op.MAP,7,peer),node,peer) for peer in peers}
    return status,maps,observations

def verified_sample(io,node,gateway,peers,mode,mask,*,verified_identity=False):
    number(mode,1,3);number(mask,1,(1<<20)-1)
    status,maps,observations=sample(io,node,gateway,peers,verified_identity=verified_identity)
    if status['mode']!=mode or status['owner']!=gateway or status['reason']!=0:
        raise RuntimeError('Periodic stopped/owner mismatch')
    if maps['raw_claimed']&mask!=mask or maps['free']&mask:
        raise RuntimeError('Lost claim')
    if any(q['electrical_sample'] is not None for q in observations.values()):
        raise RuntimeError('Unexpected sampling')
    return status,maps,observations
