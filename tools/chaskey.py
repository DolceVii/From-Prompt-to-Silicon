"""Standalone host Chaskey-12 implementation, 128-bit tag, ISO/IEC 29192-6."""
import struct
MASK = 0xffffffff
def _rol(x, n):
    return ((x << n) | (x >> (32 - n))) & MASK
def _perm(block):
    a,b,c,d = struct.unpack('<4I', block)
    for _ in range(12):
        a=(a+b)&MASK; b=_rol(b,5)^a; a=_rol(a,16)
        c=(c+d)&MASK; d=_rol(d,8)^c
        a=(a+d)&MASK; d=_rol(d,13)^a
        c=(c+b)&MASK; b=_rol(b,7)^c; c=_rol(c,16)
    return struct.pack('<4I',a,b,c,d)
def _xor(a,b):
    return bytes(x^y for x,y in zip(a,b))
def _double(k):
    x=int.from_bytes(k,'little')
    return (((x<<1)&((1<<128)-1)) ^ (0x87 if x>>127 else 0)).to_bytes(16,'little')
def mac(key, msg):
    if len(key)!=16: raise ValueError('key must be 16 bytes')
    k1=_double(key)
    v=key
    while len(msg)>16:
        v=_perm(_xor(v,msg[:16])); msg=msg[16:]
    if len(msg)==16:
        sub=k1
    else:
        sub=_double(k1); msg=msg+b'\x01'+bytes(15-len(msg))
    return _xor(_perm(_xor(_xor(v,msg),sub)),sub)
