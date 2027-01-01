import pathlib,sys,unittest,struct
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'host'))
from prepare import frames,frame
from send import split_wire,send_packets,qualify_baseline,encode
PAIR=bytes(range(48));DATA=b'\x7fELF'+bytes(range(250));UID=b'\x01'+bytes(range(10))
class MockSerial:
 def __init__(self,response=b''):self.writes=[];self.response=response;self.flushes=0
 def write(self,b):self.writes.append(b);return len(b)
 def flush(self):self.flushes+=1
 @property
 def in_waiting(self):return len(self.response)
 def read(self,n):b,self.response=self.response[:n],self.response[n:];return b
class Sender(unittest.TestCase):
 def setUp(self):self.f=list(frames(DATA,PAIR))
 def test_valid_rounds(self):
  f,size,sha,rounds=split_wire(b''.join(self.f*2));self.assertEqual((f,size,rounds),(self.f*2,len(DATA),2))
 def test_bad_crc_and_missing_frame(self):
  for wire in (b''.join(self.f[:-1]),self.f[0][:-1]+bytes([self.f[0][-1]^1])+b''.join(self.f[1:])):
   with self.assertRaises(ValueError):split_wire(wire)
 def test_bad_uid_opcode(self):
  payload=self.f[0][14:-2];wire=encode(0x77,b'\x01'+bytes(10),payload)+b''.join(self.f[1:]);self.assertRaises(ValueError,split_wire,wire)
 def test_pacing_mock(self):
  s=MockSerial();wait=[];send_packets(s,self.f,.8,wait.append,lambda _:None);self.assertEqual(s.writes,self.f);self.assertEqual(wait,[.8]*(len(self.f)-1));self.assertEqual(s.flushes,len(self.f))
 def test_pacing_too_fast(self):self.assertRaises(ValueError,send_packets,MockSerial(),self.f,.1,lambda _:None)
 def test_baseline_caps(self):
  caps=struct.pack('<8B5H',0,1,1,6,2,6,0,0,26496,2048,1546,500,1333);s=MockSerial(encode(0xd0,UID,caps));qualify_baseline(s,UID);self.assertEqual(s.writes,[encode(0x50,UID)])
 def test_reject_high_rate_caps(self):
  caps=struct.pack('<8B5H',0,1,1,6,2,6,0,0,26496,2048,1546,500,333);s=MockSerial(encode(0xd0,UID,caps));self.assertRaises(RuntimeError,qualify_baseline,s,UID)
if __name__=='__main__':unittest.main(verbosity=2)
