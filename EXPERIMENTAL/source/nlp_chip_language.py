"""Numeric chip semantic grammar, wire-compatible with NLP-BUS v2 frames.
Pure encoder/decoder; never opens serial. Sending remains in negotiated BatchIO
and operator-scoped scheduler. Numeric host intent IDs are a separate namespace.
"""
from enum import IntEnum
from nlp_batch import (frame,parse,scalar_header,group_header,SEMANTIC,QUERY,FEATURE_BATCH,
                       FEATURE_SEMANTIC,FEATURE_SEMANTIC_QUERY,FEATURE_SPARSE_SCAN,
                       FEATURE_COMPACT_RESOURCES,FEATURE_TYPED_SCALAR,FEATURE_TYPED_GROUP,API_BATCH)

class SemanticOp(IntEnum):
    I2C_BITMAP=6
    RESOURCE_FULL=8
    I2C_SPARSE=9
    RESOURCE_COMPACT=10
    SCALAR=11
    GROUP=12

FEATURES={6:0,8:0,9:FEATURE_SPARSE_SCAN,10:FEATURE_COMPACT_RESOURCES,11:FEATURE_TYPED_SCALAR,12:FEATURE_TYPED_GROUP}
BASE_REQUIRED=FEATURE_BATCH|FEATURE_SEMANTIC|FEATURE_SEMANTIC_QUERY

def required_features(op):
    if type(op) not in (int,SemanticOp) or op not in FEATURES:raise ValueError("Unsupported semantic operation")
    return BASE_REQUIRED|FEATURES[op]

def _uint(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:raise ValueError(f"Expected integer {lo}..{hi}")
    return v

def semantic_suffix(op,arg_a=0,arg_b=0):
    required_features(op)
    if op==SemanticOp.SCALAR:return scalar_header(arg_a,arg_b)
    if op==SemanticOp.GROUP:return group_header(arg_a,arg_b)
    if type(arg_a) is not int or type(arg_b) is not int or arg_a!=0 or arg_b!=0:raise ValueError("Reserved arguments must be zero")
    return bytes((1,op,0,0))

def encode_semantic(*,source,target,sequence,ticket,op,arg_a=0,arg_b=0,
                    gateway_api,target_api,gateway_features,target_features):
    """Encode a canonical kind72 semantic request; feature evidence is caller-provided.
    No access authorization is carried in this record; this function never sends.
    """
    _uint(source,1,65533);_uint(target,1,65533);_uint(sequence,0,255);_uint(ticket,1,0xffffffff)
    _uint(gateway_features,0,0xffffffff);_uint(target_features,0,0xffffffff)
    req=required_features(op)
    if gateway_api!=API_BATCH or target_api!=API_BATCH or not gateway_features&FEATURE_BATCH or target_features&req!=req:
        raise ValueError("Required explicit gateway/target features absent")
    return frame(QUERY,source,target,sequence,ticket.to_bytes(4,'big')+semantic_suffix(op,arg_a,arg_b))

def decode_semantic(raw):
    """Parse strict canonical kind72 or feature-compatible native kind76.
    Return normalized numeric intent; this says nothing about authorization,
    resource ownership, ticket freshness or the remote silicon's capabilities.
    """
    if not isinstance(raw,(bytes,bytearray,memoryview)):raise ValueError("Expected binary frame")
    source,target,kind,seq,payload=parse(bytes(raw))
    _uint(source,1,65533);_uint(target,1,65533)
    ticket=int.from_bytes(payload[:4],'big');_uint(ticket,1,0xffffffff)
    marker,op,a,b=payload[4:]
    if (kind,marker) not in ((QUERY,1),(SEMANTIC,0)):raise ValueError("Not a canonical direct semantic request")
    semantic_suffix(op,a,b)
    return {"wire_version":2,"source":source,"target":target,"sequence":seq,"ticket":ticket,
            "operation":op,"argument_a":a,"argument_b":b,"native_kind76":kind==SEMANTIC}

# Trusted local host scheduler adapter. This is intentionally NOT the on-wire
# opcode namespace: high-level operations may need multiple validated frames.
class HostIntent(IntEnum):
    INVENTORY=1
    I2C_ACK_SCAN=2
    GPIO_WRITE=3
    GPIO_READ=4
    ADC_SAMPLE=5
    GPIO_RELEASE=6
    GPIO_SEQUENCE=7
    I2C_TRANSFER=8
    ONEWIRE_ROM_SCAN=9

HOST_TOOLS={1:'inventory',2:'i2c_address_scan',3:'gpio_write',4:'gpio_read',5:'adc_sample',
            6:'gpio_release',7:'gpio_sequence',8:'i2c_transfer',9:'onewire_rom_scan'}

def submit_scoped(session,request_id,opcode,args,timeout=30):
    """Bound scheduler endpoint only. Exact startup permission checked by existing
    Scope prior to physical IO. No raw send and no model-provided identity.
    """
    _uint(request_id,1,0xffffffff)
    if type(opcode) not in (int,HostIntent) or opcode not in HOST_TOOLS:raise ValueError("Unknown host intent opcode")
    tool=HOST_TOOLS[opcode]
    if tool not in {t['name'] for t in session.tools()}:raise PermissionError("Host intent not authorized in bound scope")
    return session.submit(f'chip-ir:{request_id:08x}',tool,args,timeout)

def scoped_status(session,request_id,wait=0):
    _uint(request_id,1,0xffffffff)
    return session.status(f'chip-ir:{request_id:08x}',wait)
