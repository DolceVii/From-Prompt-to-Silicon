import unittest,struct,binascii
from direct_dual_uart import *
# Public synthetic signer only. Matches the existing protocol MAC exactly.
KEY=bytes(range(16));UID=b'SIMULATR'
def sign(data):
    k=struct.unpack('>4I',KEY);mask=0xffffffff
    def tea(a,b):
        s=0
        for _ in range(32):
            a=(a+((((b<<4)^(b>>5))+b)^(s+k[s&3])))&mask;s=(s+0x9e3779b9)&mask
            b=(b+((((a<<4)^(a>>5))+a)^(s+k[(s>>11)&3])))&mask
        return a,b
    a,b=tea(0x4e4c5032,len(data))
    x=data+b'\0'*((-len(data))%8)
    for i in range(0,len(x),8):
        u,v=struct.unpack('>2I',x[i:i+8]);a,b=tea(a^u,b^v)
    return struct.pack('>2I',a,b)

class Fake:
    def __init__(self,old=None,drop=None,wrong_hint=False):
        self.image=bytearray((old or b'').ljust(LIMIT,b'\xff'));self.rx=bytearray();self.phase=None;self.page=bytearray(b'\xff'*128);self.count=0;self.clock=0;self.drop=drop;self.last=None;self.writes=0;self.requests=0;self.same=0;self.wrong_hint=wrong_hint
    def now(self):self.clock+=.001;return self.clock
    def write(self,packet):
        f=Frame.parse(packet[1:]);assert packet[0]==SYNC;self.requests+=1
        if self.last and self.last[0]==packet:resp=self.last[1]
        else:
            k=f.kind;status=0;value=b'\0'*4
            if k==QUERY and f.arg==0xffff:pass
            elif k==BEGIN:self.n=f.arg;self.c=f.aux;self.crc=int.from_bytes(f.value,'big');self.count=0;self.phase='begin'
            elif k==AUTH_LO:self.tag=f.value
            elif k==AUTH_HI:
                if self.tag+f.value!=sign(UID+struct.pack('>HHI',self.c,self.n,self.crc)):status=3
                else:self.phase='authorized'
            elif k==QUERY:
                assert self.phase=='authorized' and f.arg&0x7fff==self.count
                old=self.image[self.count*128:(self.count+1)*128];self.page=bytearray(b'\xff'*128)
                if f.arg&0x8000 and (crc16(old)==f.aux or self.wrong_hint):
                    self.page[:]=old;value=struct.pack('>I',MASK);self.same+=1;self.wrong_hint=False
            elif k==BURST:
                assert self.phase=='authorized' and f.arg//128==self.count
                off=f.arg%128;d=struct.pack('>H',f.aux)+f.value;count=min(128-off,6);self.page[off:off+count]=d[:count]
            elif k==PAGE_LO:self.pt=f.value
            elif k==PAGE_HI:
                if self.pt+f.value!=sign(UID+struct.pack('>HH',self.c,self.count)+self.page):status=3;self.page[:]=b'\xff'*128
                else:
                    lo=self.count*128
                    if self.image[lo:lo+128]!=self.page:self.image[lo:lo+128]=self.page;self.writes+=1
                    self.count+=1
            elif k==FINISH:
                assert self.count==(self.n+127)//128 and f.arg==self.c and binascii.crc32(self.image[:self.n])&0xffffffff==self.crc
                self.phase='finished'
            else:status=8
            resp=Frame(f.target,f.source,f.seq,ERROR if status else ACK,(f.kind<<8)|status,self.count,value).wire();self.last=(packet,resp)
        if self.drop==f.kind:self.drop=None
        else:self.rx.extend(b'\x11'+resp)
        return len(packet)
    def read(self,n):
        if not self.rx:return b''
        # Arbitrary fragmentation
        r=self.rx[:3];del self.rx[:3];return bytes(r)

class Tests(unittest.TestCase):
    def test_parser(self):
        f=Frame(1,2,7,QUERY,0xffff,value=b'~\x00~\x01');d=Decoder();self.assertEqual(d.feed(b'\x00'+f.wire()[:4]),[]);self.assertEqual(d.feed(f.wire()[4:]),[f]);bad=bytearray(f.wire());bad[-1]^=1;self.assertEqual(d.feed(bad+f.wire()),[f])
    def test_full_real_size(self):
        image=bytes(((i*19+11)&255) for i in range(28638));l=Fake(drop=BURST);u=DirectUART(l,65533,2,clock=l.now);r=u.upload(UID,7,image,sign);self.assertEqual((r['pages'],l.writes,l.phase),(224,224,'finished'));self.assertEqual(l.image[:len(image)],image)
    def test_differential(self):
        image=bytes(range(128))*3;l=Fake(image,drop=PAGE_HI);r=DirectUART(l,65533,2,clock=l.now).upload(UID,8,image,sign);self.assertEqual((r['pages'],l.writes,l.same),(3,0,3))
    def test_crc_hint_collision(self):
        image=bytes(range(128));l=Fake(bytes(128),wrong_hint=True);r=DirectUART(l,65533,2,clock=l.now).upload(UID,8,image,sign);self.assertEqual((r['pages'],l.writes,l.same),(1,1,1));self.assertEqual(l.image[:128],image)
    def test_wrong_sign(self):
        l=Fake();self.assertRaises(ProtocolError,DirectUART(l,65533,2,clock=l.now).upload,UID,7,b'hello',lambda _:bytes(8));self.assertEqual(l.writes,0)
    def test_missing_ack_bounded(self):
        class Dead(Fake):
            def read(self,n):return b''
        l=Dead();self.assertRaises(Uncertain,DirectUART(l,65533,2,retries=2,clock=l.now).send,QUERY,0xffff);self.assertEqual(l.requests,3)
    def test_no_large_blocking_read(self):
        class Buffered(Fake):
            @property
            def in_waiting(self):return len(self.rx)
            def read(self,n):
                assert n<=max(1,len(self.rx));return super().read(n)
        l=Buffered();r=DirectUART(l,65533,2,clock=l.now).upload(UID,9,b'hello',sign);self.assertEqual(r['pages'],1)
    def test_bounds(self):
        l=Fake();u=DirectUART(l,65533,2,clock=l.now)
        for image in (b'',b'\xff\xff',b'\x11'*(LIMIT+1)):self.assertRaises(ValueError,u.upload,UID,7,image,sign)
        self.assertEqual(l.requests,0)
if __name__=='__main__':unittest.main(verbosity=2)
