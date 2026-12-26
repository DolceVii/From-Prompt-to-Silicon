"""Full decoded D8 frame capture (optional trace firmware), not raw edge storage.""" 
import binascii, time
from adaptive_link import send
OP=0x6e
def packet_request(s,l,observer,payload,retries=3):
    for _ in range(retries):
        send(s,OP,observer,payload)
        for op,uid,p in l.listen(time.monotonic()+.6):
            if op==0xee and uid==observer and len(p)>=11:
                return p
    raise TimeoutError('No valid decoded trace response')
def packet_status(p):
    if len(p)<11:raise ValueError('Short packet trace response')
    return {'status':p[0],'state':p[1],'count':p[2],'offset':p[3],'crc_ok':bool(p[4]),'reason':p[5],'filter':p[6],'start_local_ms16':int.from_bytes(p[7:9],'little'),'end_local_ms16':int.from_bytes(p[9:11],'little')}
def read_packet(s,l,observer):
    h=packet_status(packet_request(s,l,observer,b'\0'))
    if h['status']!=0 or h['state'] not in (2,3) or not 1<=h['count']<=162:
        return h,b''
    data=bytearray()
    for offset in range(0,h['count'],24):
        p=packet_request(s,l,observer,bytes([2,offset]));q=packet_status(p)
        if q['status']!=0 or q['offset']!=offset or any(q[k]!=h[k] for k in ('state','count','crc_ok','reason','filter','start_local_ms16','end_local_ms16')) or len(p)!=11+min(24,h['count']-offset):
            raise RuntimeError('Packet capture page mismatch')
        data.extend(p[11:])
    raw=bytes(data)
    valid=len(raw)>=16 and raw[0]==0xd5 and len(raw)==raw[1]+4 and binascii.crc_hqx(raw[1:-2],0xffff)==int.from_bytes(raw[-2:],'little')
    if h['state']==2 and valid!=h['crc_ok']:
        raise RuntimeError('Observer CRC disagrees with host CRC')
    h['host_crc_ok']=valid
    h['capture_duration_ms16']=(h['end_local_ms16']-h['start_local_ms16'])&65535
    return h,raw
