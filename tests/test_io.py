import unittest
from unittest.mock import patch
from nlp_io import IO,Op,Mode,Bus,pack,ParallelLCD
class Fake:
 def __init__(self):self.actions=[];self.ports={}
 def maps(self):return {'free':sum(1<<p for p in (12,11,7,6,5,3)),'raw_claimed':0,'named_claimed':0}
 def mode(self,*a):self.actions.append(('mode',*a))
 def write(self,*a):self.actions.append(('write',*a))
 def port(self,*a):self.actions.append(('port',*a));self.ports[a[0]]=a[2]
 def port_read(self,p,mask):return self.ports.get(p,0)&mask
class TestIO(unittest.TestCase):
 def test_pack(self):self.assertEqual(pack(Op.MODE,12,0,Mode.OUT),0x020C0003)
 def test_bad_field(self):
  with self.assertRaises(ValueError):pack(Op.MODE,256)
 def test_lcd_pin_order(self):
  f=Fake();l=ParallelLCD(f);l._nibble(0b1001)
  self.assertEqual(f.actions,[('write',11,0),('port',0,0b11101000,0b10001000),('write',11,1),('write',11,0)])
 def test_lcd_initializes_and_writes(self):
  f=Fake();l=ParallelLCD(f)
  with patch('nlp_io.time.sleep'):l.begin();l.text('Hello Word')
  self.assertEqual(len([x for x in f.actions if x[0]=='mode']),6)
  self.assertTrue(all(x[1]!=8 for x in f.actions if x[0]=='mode'))
  self.assertEqual(f.actions[-1],('write',11,0))
 def test_read_direction(self):
  f=Fake();l=ParallelLCD(f,rw=2)
  f.port_read=lambda port,mask: 0b01000000 if f.actions[-1]==('write',11,1) else f.ports.get(port,0)&mask # mapped nibble 2
  self.assertEqual(l.read_text(count=1),b'"')
  high=f.actions.index(('write',2,1));low=f.actions.index(('write',2,0),high)
  self.assertTrue(all(('mode',p,Mode.IN) in f.actions[:high] for p in l.data))
  self.assertTrue(all(('mode',p,Mode.OUT,0) in f.actions[low+1:] for p in l.data))
 def test_conflict(self):
  f=Fake();f.maps=lambda:{'free':0,'raw_claimed':0,'named_claimed':1<<12}
  with self.assertRaises(RuntimeError):ParallelLCD(f).begin()
  self.assertFalse(f.actions)
if __name__=='__main__':unittest.main()
