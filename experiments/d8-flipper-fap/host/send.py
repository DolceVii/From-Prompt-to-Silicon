"""Controlled test-frame sender. Dry-run unless --confirm-d8 is explicitly supplied."""
import argparse,binascii,hashlib,pathlib,struct,time
from prepare import OP,UID,CHUNK,MAX
MIN_GAP=.80

def encode(op,uid,payload=b''):
    body=bytes([op])+uid+payload
    if len(uid)!=11 or not 12<=len(body)<=158:raise ValueError('bad frame')
    data=bytes([len(body)])+body
    return b'\xd5'+data+struct.pack('<H',binascii.crc_hqx(data,0xffff))

def split_wire(wire):
    frames=[];pos=0
    if len(wire)>3_000_000:raise ValueError('sealed stream too large')
    while pos<len(wire):
        if wire[pos]!=0xd5 or pos+2>len(wire):raise ValueError('bad sync')
        n=wire[pos+1];end=pos+n+4
        if not 12<=n<=158 or end>len(wire):raise ValueError('bad length')
        f=wire[pos:end];pos=end
        if f[2]!=OP or f[3:14]!=UID or binascii.crc_hqx(f[1:-2],0xffff)!=int.from_bytes(f[-2:],'little'):raise ValueError('bad test frame')
        frames.append(f)
    if not frames:raise ValueError('empty sealed stream')
    first=frames[0][14:-2]
    if len(first)!=85 or first[0]!=1:raise ValueError('manifest required')
    nonce=first[1:17];size=int.from_bytes(first[17:21],'little');digest=first[21:53]
    if not 4<=size<=MAX:raise ValueError('bad FAP size')
    per=(size+CHUNK-1)//CHUNK+2
    rounds,remainder=divmod(len(frames),per)
    if remainder or not 1<=rounds<=5:raise ValueError('incomplete or excess rounds')
    data=bytearray()
    for i,f in enumerate(frames[1:per-1]):
        p=f[14:-2];off=i*CHUNK;length=min(CHUNK,size-off)
        if len(p)!=54+length or p[:17]!=b'\x02'+nonce or int.from_bytes(p[17:21],'little')!=off or p[21]!=length:raise ValueError('invalid ordered chunk')
        data.extend(p[22:22+length])
    last=frames[per-1][14:-2]
    if len(last)!=49 or last[:17]!=b'\x03'+nonce:raise ValueError('finish required')
    if len(data)!=size or data[:4]!=b'\x7fELF' or hashlib.sha256(data).digest()!=digest:raise ValueError('manifest data mismatch')
    for r in range(1,rounds):
        if frames[r*per:(r+1)*per]!=frames[:per]:raise ValueError('round differs')
    return frames,size,digest.hex(),rounds

class Decoder:
    def __init__(self):self.buf=bytearray()
    def feed(self,data):
        self.buf.extend(data);out=[]
        while self.buf:
            try:i=self.buf.index(0xd5)
            except ValueError:self.buf.clear();break
            if i:del self.buf[:i]
            if len(self.buf)<2:break
            n=self.buf[1]
            if not 12<=n<=158:del self.buf[0];continue
            if len(self.buf)<n+4:break
            f=bytes(self.buf[:n+4])
            if binascii.crc_hqx(f[1:-2],0xffff)!=int.from_bytes(f[-2:],'little'):del self.buf[0];continue
            out.append((f[2],f[3:14],f[14:-2]));del self.buf[:n+4]
        return out

def qualify_baseline(s,uid):
    dec=Decoder();pkt=encode(0x50,uid)
    if s.write(pkt)!=len(pkt):raise RuntimeError('partial CAPS request')
    s.flush();deadline=time.monotonic()+2
    while time.monotonic()<deadline:
        for op,src,p in dec.feed(s.read(max(1,min(1024,s.in_waiting)))):
            if op!=0xd0 or src!=uid:continue
            if len(p)!=18 or p[0]!=0 or p[1]!=1 or not 1332<=int.from_bytes(p[16:18],'little')<=1334:raise RuntimeError('node is not at baseline D8 12 kbit/s')
            return
    raise RuntimeError('no baseline CAPS response')

def send_packets(s,frames,gap,wait=time.sleep,report=print):
    if gap<MIN_GAP:raise ValueError('pacing must be at least 0.80 s')
    for i,f in enumerate(frames,1):
        if s.write(f)!=len(f):raise RuntimeError('partial USB write; stop and inspect receiver')
        s.flush()
        if i%20==0 or i==len(frames):report(f'Queued frames {i}/{len(frames)} (not receiver ACK)')
        if i<len(frames):wait(gap)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('frames');p.add_argument('--port');p.add_argument('--gateway');p.add_argument('--remote');p.add_argument('--gap',type=float,default=MIN_GAP);p.add_argument('--confirm-d8',action='store_true');a=p.parse_args()
    if not MIN_GAP<=a.gap<=5:raise ValueError('gap must be 0.80 to 5 s')
    f,size,digest,rounds=split_wire(pathlib.Path(a.frames).read_bytes());print(f'{size} bytes SHA256 {digest}; {rounds} rounds; {len(f)} frames; paced duration >= {(len(f)-1)*a.gap:.1f} s')
    if not a.confirm_d8:print('Dry-run only; no serial opened.');return
    if not a.port or not a.gateway or not a.remote:raise ValueError('explicit port, gateway and remote UID required')
    gateway=bytes.fromhex(a.gateway);remote=bytes.fromhex(a.remote)
    if any(len(u)!=11 or u[0] not in (1,2) for u in (gateway,remote)) or gateway==remote:raise ValueError('invalid known node UID')
    import serial
    # Controller must already be stopped and its leases expired. Never negotiate rates here.
    s=serial.Serial(port=None,baudrate=250000,timeout=.05,write_timeout=1)
    s.dtr=False;s.rts=False;s.port=a.port;s.open()
    try:
        time.sleep(2);s.reset_input_buffer();qualify_baseline(s,gateway);qualify_baseline(s,remote)
        print('Baseline CAPS validated on both nodes, no rate changes. Sending sealed test frames.')
        send_packets(s,f,a.gap)
        print('All frames sent to gateway. Verify receiver and read back the file; delivery is not confirmed by sender.')
    finally:s.close()
if __name__=='__main__':main()
