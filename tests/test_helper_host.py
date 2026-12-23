import unittest
from types import SimpleNamespace
from nlp_helper import *
class FakeLink:
 def __init__(self,node=1,features=FEATURE_HELPER):
  self.identity=SimpleNamespace(features=features);self.bridge=node;self.seq=0;self.t=0;self.pending=[];self.sent=[];self.arena=bytearray(64);self.bad=False;self.drop=False
 def now(self):self.t+=.1;return self.t
 def _next(self):self.seq=(self.seq+1)&255;return self.seq
 def _emit(self,raw):
  self.sent.append(raw);s,d,k,q,p=parse(raw)
  if self.drop:return
  if k==CONTROL:
   self.pending.append(wire(CONTROL_RESULT,s,0,q,bytes((5,p[7],0,0,0,0,0,0))));return
  op,arg=p[4:6];v=0
  if op<64:self.arena[op]=arg
  elif op==65:v=sum(self.arena)
  elif op in (64,66):self.arena[:]=bytes(64)
  if self.bad:self.pending.append(wire(HELP_RESULT,d,s,q,p[:5]+bytes((arg^1,))+v.to_bytes(2,'big')))
  self.pending.append(wire(HELP_RESULT,d,s,q,p[:6]+v.to_bytes(2,'big')))
 def _pump(self):a=self.pending;self.pending=[];return a
 def _receive(self,f):pass
class TestHelper(unittest.TestCase):
 def test_pairs(self):
  for source in (1,2,3):
   for target in (1,2,3):
    if source==target:continue
    l=FakeLink(source);h=HelperClient(l);h.begin(target,target_features=FEATURE_HELPER,authorized=True,fresh_grant=True);l.bad=True
    h.write(0,255);h.write(63,1);self.assertEqual(h.sum(),256);h.release();self.assertEqual(sum(l.arena),0);self.assertEqual(len(l.sent),5)
 def test_permissions(self):
  with self.assertRaises(HelperError):HelperClient(FakeLink(features=0))
  h=HelperClient(FakeLink());
  with self.assertRaises(PermissionError):h.grant_local(2)
  self.assertTrue(h.grant_local(2,authorized=True));self.assertTrue(h.grant_local(0,authorized=True))
  with self.assertRaises(PermissionError):h.begin(2,target_features=FEATURE_HELPER,authorized=True)
  with self.assertRaises(PermissionError):h.begin(2,target_features=0,authorized=True,fresh_grant=True)
  h.begin(2,target_features=FEATURE_HELPER,authorized=True,fresh_grant=True)
  with self.assertRaises(ValueError):h.write(64,1)
  with self.assertRaises(ValueError):h.write(0,256)
 def test_no_retry(self):
  l=FakeLink();h=HelperClient(l);h.begin(2,target_features=FEATURE_HELPER,authorized=True,fresh_grant=True);l.drop=True
  with self.assertRaises(HelperError):h.write(0,1)
  n=len(l.sent)
  with self.assertRaises(HelperError):h.write(0,2)
  self.assertEqual(len(l.sent),n)
if __name__=='__main__':unittest.main()
