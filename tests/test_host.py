import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from periodic_host import *
class Fake:
 def __init__(self,node,g):self.node=node;self.g=g;self.features=0x2fffff;self.val=31<<5;self.free=MASK;self.sent=[]
 def version(self):return 0x900
 def call(self,op,a):return self.features if a==6 else self.val
 def maps(self):return {'free':self.free}
 def batch(self,op,payload,a,b):
  self.sent.append((op,payload,a,b));self.val=(a|(self.g<<10)|((payload[0] if a==1 else 31)<<5)) if a else (31<<5)|(1<<2);return b''
class Test(unittest.TestCase):
 def test_all_roles(self):
  for n in (1,2,3):
   for g in (1,2,3):
    f=Fake(n,g);c=PeriodicClient(f,gateway=g,verified_identity=True,verified_wiring=True,allow_active=True);self.assertEqual(c.led(4,500,60)['owner'],g);self.assertEqual(f.sent[0],(13,b'\x04\x01\xf4\x00\x3c',1,0));self.assertEqual(c.stop()['mode'],0);self.assertEqual(c.lcd(0x27,86399,60)['mode'],2);self.assertEqual(f.sent[2],(13,b'\x27\x01\x51\x7f\x00\x3c',2,0));self.assertEqual(c.stop()['mode'],0)
 def test_rtc(self):
  f=Fake(2,1);c=PeriodicClient(f,gateway=1,verified_identity=True,verified_wiring=True,allow_active=True)
  with self.assertRaises(PermissionError):c.rtc(0x27,0x68,60)
  with self.assertRaises(RuntimeError):c.rtc(0x27,0x68,60,verified_rtc=True)
  self.assertFalse(f.sent);f.features=0xefffff
  with self.assertRaises(ValueError):c.rtc(0x27,0x69,60,verified_rtc=True)
  self.assertEqual(c.rtc(0x27,0x68,60,verified_rtc=True)['mode'],3);self.assertEqual(f.sent[0],(13,b'\x27\x68\x00\x3c',3,0));self.assertEqual(c.stop()['mode'],0)
 def test_rejections(self):
  f=Fake(2,1);c=PeriodicClient(f,gateway=1,verified_identity=True,verified_wiring=True,allow_active=True)
  for args in ((8,50,5),(4,49,5),(4,50,0)):
   with self.assertRaises(ValueError):c.led(*args)
  with self.assertRaises(ValueError):c.lcd(0x26,0,20)
  f.features=0xfffff
  with self.assertRaises(RuntimeError):c.led(4,50,5)
  f.features=0x2fffff;f.free^=1<<4
  with self.assertRaises(RuntimeError):c.led(4,50,5)
  with self.assertRaises(PermissionError):PeriodicClient(f,gateway=1,verified_identity=True).led(4,50,5)
  self.assertEqual(f.sent,[])
if __name__=='__main__':unittest.main(verbosity=2)
