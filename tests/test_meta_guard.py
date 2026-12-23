import pathlib,sys,unittest
here=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(here))
from nlp_safe_session import GuardedSession
from nlp_io import Op,pack
class Link:
 def __init__(self):self.sent=[]
 def write(self,b):self.sent.append(b)
class Test(unittest.TestCase):
 def test_explicit_metadata_only(self):
  x=Link();g=GuardedSession(x,1,allowed_nodes=[2],allow_metadata=True)
  for c in (0,2):g.write(f'SET 2 IO {pack(Op.PEER_POLICY,0,0,c)}\n'.encode())
  self.assertEqual(len(x.sent),2)
  for target,a,b,c in ((2,0,0,1),(3,0,0,2),(2,1,0,2),(2,0,1,2),(2,0,0,3)):
   with self.assertRaises(PermissionError):g.write(f'SET {target} IO {pack(Op.PEER_POLICY,a,b,c)}\n'.encode())
  with self.assertRaises(PermissionError):g.write(f'SET 2 IO {pack(Op.MODE,4,0,3)}\n'.encode())
  self.assertEqual(len(x.sent),2)
  g=GuardedSession(x,1,allowed_nodes=[2]);
  with self.assertRaises(PermissionError):g.write(f'SET 2 IO {pack(Op.PEER_POLICY,0,0,2)}\n'.encode())
if __name__=='__main__':unittest.main(verbosity=2)
