import unittest,sys,pathlib,hashlib
from test_pack8_host import Root,UID,sign
from packed8_host import *
from packed_uart_exchange import PackedUARTExchange
BASE=pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0,str(BASE))
from nlp_upload import to_image
OLD=to_image(BASE/'firmware/pb_size_compact_peer_agent_8k/application.hex')
NEW=to_image(BASE/'firmware/pb_size_compact_peer_agent_12k/application.hex')
assert hashlib.sha256(NEW).hexdigest()=='aa30549c9aafc595e4d199c36e53f61d2d9a49c9327c9a323ac16a03065eeb40'
class Raw:
 def __init__(self,old=OLD):
  self.root=Root(old);self.rx=bytearray();self.t=0;self.baudrate=57600;self.last=None;self.drop={BURST,PAGE_HI,FINISH};self.replays=0;self.writes=0
 @property
 def in_waiting(self):return len(self.rx)
 def clock(self):self.t+=.001;return self.t
 def write(self,p):
  assert p[0]==0x7e;f=Frame.parse(p[1:]);self.writes+=1
  if self.last and self.last[0]==p:r=self.last[1];self.replays+=1
  else:r=self.root(f,True);self.last=(p,r)
  if f.kind in self.drop:self.drop.remove(f.kind)
  else:self.rx.extend(r.wire())
  return len(p)
 def read(self,n):r=self.rx[:min(n,3)];del self.rx[:min(n,3)];return bytes(r)
class T(unittest.TestCase):
 def test_exact_v49_8_to_12_diff_and_loss(self):
  raw=Raw();e=PackedUARTExchange(raw,authorized=True,clock=raw.clock);h=Packed8(65533,1,e,transport='uart',authorized=True);h.prove();r=h.upload(UID,13,NEW,sign)
  pages=(len(NEW)+127)//128;unchanged=sum(OLD[i:i+128].ljust(128,b'\xff')==NEW[i:i+128].ljust(128,b'\xff') for i in range(0,len(NEW),128));self.assertEqual((r['pages'],r['unchanged_pages'],r['packed_frames']),(pages,unchanged,(pages-unchanged)*16));self.assertEqual(raw.root.flash[:len(NEW)],NEW);self.assertEqual(raw.replays,3);self.assertTrue(raw.root.finished)
 def test_legacy_reject_before_write(self):
  raw=Raw();raw.root.legacy=True;e=PackedUARTExchange(raw,authorized=True,clock=raw.clock);h=Packed8(65533,1,e,transport='uart',authorized=True);self.assertRaises(ProtocolError,h.prove);self.assertEqual(raw.root.writes,0)
if __name__=='__main__':unittest.main(verbosity=2)
