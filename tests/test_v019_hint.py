import unittest
from nlp_peer import read_directory_hint,DirectoryHintTracker,PeerHealthTracker
from nlp_batch import crc16
from nlp_io import Op
from nlp_inventory import Inventory
from nlp_mcp_inventory import Scope
class Fake:
 node=1
 def __init__(self,features=0x7ff7f,value=0x11234):self.features=features;self.value=value;self.calls=[]
 def version(self):return 0x900
 def call(self,op,a,b=0,c=0):self.calls.append((op,a,b,c));return self.features if a==6 else self.value
class Tests(unittest.TestCase):
 def test_negotiated_directory_hint(self):
  io=Fake();h=read_directory_hint(io,1,2)
  self.assertEqual(h["fingerprint"],"1234");self.assertTrue(h["peer_session_capability"]);self.assertIsNone(h["generic_feature_mask"]);self.assertFalse(h["identity_authenticated"]);self.assertFalse(h["absolute_mcu_age_known"])
  self.assertEqual(io.calls,[(Op.MAP,6,0,0),(Op.MAP,8,2,0)])
  for feature in (0x3ff7f,-1,False):
   io=Fake(features=feature)
   with self.assertRaises(ValueError):read_directory_hint(io,1,2)
   self.assertEqual(io.calls,[(Op.MAP,6,0,0)])
  for bad in (0,0x10000,0x20001,-1,False):
   with self.assertRaises(ValueError):read_directory_hint(Fake(value=bad),1,2)
 def test_ttl_requires_independent_fresh_claim(self):
  uid=bytes(range(8));fp=crc16(uid) or 1;t=[0.0]
  tracker=DirectoryHintTracker(now=lambda:t[0])
  hint={"node":1,"peer":2,"fingerprint":f"{fp:04X}"}
  self.assertEqual(tracker.observe(hint)["host_freshness"],"unknown")
  self.assertEqual(tracker.observe(hint,fresh_uid=uid)["host_freshness"],"recent_fingerprint_match")
  t[0]=29;self.assertEqual(tracker.observe(hint)["host_freshness"],"recent_fingerprint_match")
  t[0]=30;self.assertEqual(tracker.observe(hint)["host_freshness"],"stale")
  self.assertEqual(tracker.observe(hint,fresh_uid=b"12345678")["host_freshness"],"mismatch")
  self.assertEqual(tracker.observe(hint)["host_freshness"],"unknown")
 def test_identity_change_stale_health(self):
  tracker=PeerHealthTracker(now=lambda:0)
  def rec(s):return {"node":1,"peer":2,"state":s}
  tracker.observe(rec("pending"));self.assertEqual(tracker.observe(rec("sampled"))["health"],"online")
  self.assertEqual(tracker.observe(rec("identity_changed"))["health"],"stale")
 def test_readonly_mcp_pair_scope(self):
  scope=Scope([1,2,3],peer_pairs=[(1,2)])
  self.assertIn("peer_directory_hint",[x["name"] for x in scope.tools()])
  with self.assertRaises(PermissionError):scope.call(lambda: (_ for _ in ()).throw(AssertionError("opened")),"peer_directory_hint",{"node":1,"peer":3})
  io=Fake();inv=Inventory(None,io_factory=lambda l,n:io)
  result=scope.call(lambda:inv,"peer_directory_hint",{"node":1,"peer":2})
  self.assertEqual(result["fingerprint"],"1234");self.assertFalse(result["identity_authenticated"])
