import unittest,struct,binascii
from packed8_host import *
from synthetic_sign import sign,UID
class Root:
 def __init__(self,old=b'',drop=False,dead=False,hint=False,legacy=False):
  self.flash=bytearray(old.ljust(LIMIT,b'\xff'));self.buf=bytearray(128);self.bits=0;self.i=0;self.auth=False;self.count=0;self.drop=drop;self.dead=dead;self.hint=hint;self.legacy=legacy;self.writes=0;self.finished=False;self.bursts=0
 def __call__(self,f,expect):
  f=Frame.parse(f.raw());self.count+=1;k=f.kind;status=0;value=bytes(4)
  if k==QUERY and f.arg==CAP:status=4 if self.legacy else CAP_STATUS
  elif k==BEGIN:self.c=f.aux;self.n=f.arg&0x7fff;self.crc=int.from_bytes(f.value,'big');self.i=0;self.bits=0;self.auth=False;assert f.arg&0x8000
  elif k==AUTH_LO:self.mt=f.value
  elif k==AUTH_HI:
   self.auth=self.mt+f.value==sign(UID+struct.pack('>HHI',self.c,self.n,self.crc)+DOMAIN);status=0 if self.auth else 3
  elif not self.auth:status=4
  elif k==QUERY:
   assert f.arg&0x7fff==self.i
   if f.arg&0x8000:
    self.bits=0;a=self.flash[self.i*128:(self.i+1)*128]
    if crc16(a)==f.aux or self.hint:self.buf[:]=a;self.bits=MASK;self.hint=False
   value=self.bits.to_bytes(4,'big')
  elif k==BURST:
   self.bursts+=1;assert f.seq>>4==self.i&15;ch=f.seq&15;d=struct.pack('>HH',f.arg,f.aux)+f.value
   if self.drop and not expect:self.drop=False;return None
   self.buf[8*ch:8*ch+8]=d;self.bits|=1<<ch
  elif k==PAGE_LO:
   assert self.bits==MASK;self.pt=f.value
  elif k==PAGE_HI:
   assert self.bits==MASK
   if self.pt+f.value!=sign(UID+struct.pack('>HH',self.c,self.i)+self.buf):status=3;self.bits=0
   else:
    lo=self.i*128
    if self.flash[lo:lo+128]!=self.buf:self.flash[lo:lo+128]=self.buf;self.writes+=1
    self.i+=1;self.bits=0
  elif k==FINISH:
   assert self.i==(self.n+127)//128 and f.arg==self.c and binascii.crc32(self.flash[:self.n])&0xffffffff==self.crc;self.finished=True
  if not expect:return None
  if self.dead and k==PAGE_HI:return None
  return Frame(f.target,f.source,f.seq,ERROR if status else ACK,k<<8|status,self.i,value)
class Test(unittest.TestCase):
 def host(self,r,t='bus',gw=1,target=2):return Packed8(gw,target,r,transport=t,authorized=True)
 def test_full_all_pairs(self):
  image=bytes((17*i+1+(i>>11))&255 for i in range(LIMIT))
  for gw in (1,2,3):
   for target in (1,2,3):
    for t in (['uart'] if gw==target else ['bus']):
     r=Root(drop=t=='bus');h=self.host(r,t,65533 if gw==target else gw,target);h.prove();res=h.upload(UID,21,image,sign,differential=False);self.assertEqual(res['pages'],224);self.assertEqual(r.flash,image);self.assertEqual(r.bursts,3584+(t=='bus'));self.assertTrue(r.finished)
 def test_diff_crc_hint(self):
  for t in ('uart','bus'):
   image=bytes(range(128));r=Root(bytes(128),hint=True);h=self.host(r,t);h.prove();h.upload(UID,21,image,sign);self.assertEqual(r.flash[:128],image);self.assertEqual(r.bursts,16)
   r=Root(image);h=self.host(r,t);h.prove();res=h.upload(UID,21,image,sign);self.assertEqual(res['unchanged_pages'],1);self.assertEqual(r.bursts,0)
 def test_uncertain_ack(self):
  r=Root(dead=True);h=self.host(r);h.prove();self.assertRaises(Uncertain,h.upload,UID,21,b'hello',sign);self.assertFalse(r.finished)
 def test_legacy_reject(self):
  r=Root(legacy=True);h=self.host(r);self.assertRaises(ProtocolError,h.prove);self.assertRaises(ProtocolError,h.upload,UID,21,b'hello',sign);self.assertEqual(r.writes,0)
 def test_bad_sign(self):
  r=Root();h=self.host(r);h.prove();self.assertRaises(ProtocolError,h.upload,UID,21,b'hello',lambda _:bytes(8));self.assertEqual(r.writes,0)
if __name__=='__main__':unittest.main()
