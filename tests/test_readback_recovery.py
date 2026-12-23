import unittest
from test_pack8_host import Root
from packed8_host import *
from synthetic_sign import UID,sign
class VerifyReject(Root):
 def __init__(self,mode='once'):
  super().__init__();self.mode=mode;self.injected=0
 def __call__(self,f,expect):
  prev=self.i;writes=self.writes;r=super().__call__(f,expect)
  if expect and f.kind==PAGE_HI and r.kind==ACK and (self.writes>writes or (self.mode=='always' and self.injected)):
   self.i=prev;self.bits=MASK;self.injected+=1
   if self.mode=='corrupt':self.flash[prev*128+17]^=1
   return Frame(r.source,r.target,r.seq,ERROR,PAGE_HI<<8|6,self.i)
  return r
class RecoveryTests(unittest.TestCase):
 def host(self,r,t):
  h=Packed8(1,2,r,transport=t,authorized=True);h.prove();return h
 def test_full_correct_readback_both_transports(self):
  image=bytes((17*i+1+(i>>11))&255 for i in range(LIMIT))
  for t in ('uart','bus'):
   r=VerifyReject();h=self.host(r,t);res=h.upload(UID,21,image,sign,differential=False)
   self.assertEqual(res['readback_recoveries'],224);self.assertEqual(r.writes,224);self.assertEqual(r.flash,image);self.assertTrue(r.finished)
 def test_unchanged_no_recovery(self):
  image=bytes(range(128));r=VerifyReject();r.flash[:128]=image;h=self.host(r,'uart');res=h.upload(UID,21,image,sign)
  self.assertEqual(res['readback_recoveries'],0);self.assertEqual(r.writes,0)
 def test_corrupt_storage_stops_before_finish(self):
  r=VerifyReject('corrupt');h=self.host(r,'uart');self.assertRaises(Uncertain,h.upload,UID,21,b'hello',sign,differential=False);self.assertFalse(r.finished);self.assertEqual(r.i,0)
 def test_second_status6_stops_without_loop(self):
  r=VerifyReject('always');h=self.host(r,'bus');self.assertRaises(ProtocolError,h.upload,UID,21,b'hello',sign,differential=False);self.assertEqual(r.injected,2);self.assertFalse(r.finished)
if __name__=='__main__':unittest.main()
