import unittest,contextlib
from nlp_io import IO,Op,Mode,Bus,MatrixKeypad,crc8
class VirtualIO(IO):
 def __init__(self):self.actions=[];self.scan_results=[];self.data=b'';self.next_data=b''
 @contextlib.contextmanager
 def stage(self,data=b''):
  self.actions.append(('stage',data));yield
 def call(self,op,a=0,b=0,c=0):
  self.actions.append((op,a,b,c))
  if op==Op.SCAN:
   data=self.scan_results.pop(0);self.data=data;return len(data)
  if op==Op.SEQ:self.data=self.next_data;return len(self.data)
  if op==Op.FETCH:return self.data[a]
  return 0
 def maps(self):return {'free':sum(1<<p for p in (2,3,4,5,6,7,9,10)),'raw_claimed':0,'named_claimed':0}
class DiscoverTests(unittest.TestCase):
 def test_i2c_bitmap(self):
  io=VirtualIO();buf=bytearray(14)
  for a in (0x27,0x68):buf[(a-8)//8]|=1<<((a-8)%8)
  io.scan_results=[bytes(buf)];self.assertEqual(io.scan_i2c_fast(),[0x27,0x68])
 def test_rom_crc_and_cursor(self):
  io=VirtualIO();r1=bytes([0x28,1,2,3,4,5,6]);r1+=bytes([crc8(r1)]);r2=bytes([0x28,7,8,9,10,11,12]);r2+=bytes([crc8(r2)])
  io.scan_results=[r1+b'\x08',r2+b'\x00'];self.assertEqual(io.search_onewire(),[r1,r2]);self.assertIn(('stage',r1+b'\x08'),io.actions)
 def test_corrupt_rom(self):
  io=VirtualIO();io.scan_results=[b'\x28'+b'\x00'*7+b'\x00']
  with self.assertRaises(RuntimeError):io.search_onewire()
 def test_sequence_and_bound(self):
  io=VirtualIO();io.next_data=b'\x01';self.assertEqual(io.sequence([(Op.WRITE,3,0,0),(Op.READ,2,0,0),(Op.WRITE,3,0,1)]),b'\x01')
  with self.assertRaises(ValueError):io.sequence([(32,0,8,0)])
  with self.assertRaises(ValueError):io.sequence([(Op.MODE,3,0,Mode.OUT)])
  with self.assertRaises(ValueError):io.sequence([(Op.READ,2,0,0)]*9)
 def test_matrix_rows_open_drain(self):
  io=VirtualIO();io.next_data=b'\x01\x00';keypad=MatrixKeypad(io,(2,3),(4,5));keypad.begin();self.assertEqual(keypad.scan(),[(0,1),(1,1)])
  self.assertIn((Op.MODE,2,1,Mode.OD),io.actions);self.assertIn((Op.MODE,4,0,Mode.PULLUP),io.actions)
  self.assertIn(('stage',bytes([Op.WRITE,2,0,0,Op.READ,4,0,0,Op.READ,5,0,0,Op.WRITE,2,0,1])),io.actions)
if __name__=='__main__':unittest.main()
