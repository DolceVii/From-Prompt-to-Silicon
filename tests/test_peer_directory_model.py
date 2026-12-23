import unittest
from nlp_peer_directory_model import DirectorySummary,Assembler,BoundedDirectory
class Tests(unittest.TestCase):
    def test_exact_atomic_reordered_fragments(self):
        snap=DirectorySummary(0x123456789abcdef0,0x3ff7f,0xfdefc,0x0fc)
        raw=snap.encode();self.assertEqual(len(raw),18);a=Assembler(2,7,3)
        for i in reversed(range(9)):
            v=int.from_bytes(raw[i*2:i*2+2],"big");a.chunk(source=2,tag=7,index=i,value=v,now=1)
        self.assertEqual(a.complete(2),snap)
        d=BoundedDirectory(1,[2,3]);d.publish(2,a.complete(2),2);self.assertEqual(d.inspect(2,3)["health"],"metadata_recent")
        self.assertEqual(d.inspect(2,62)["health"],"stale");self.assertEqual(d.inspect(3,62)["health"],"unknown")
        with self.assertRaises(ValueError):d.publish(4,snap,3)
    def test_mismatch_and_poison_no_publish(self):
        a=Assembler(2,7,3)
        with self.assertRaises(ValueError):a.chunk(source=3,tag=7,index=0,value=1,now=1)
        with self.assertRaises(ValueError):a.chunk(source=2,tag=8,index=0,value=1,now=1)
        a.chunk(source=2,tag=7,index=0,value=1,now=1);a.chunk(source=2,tag=7,index=0,value=1,now=1)
        with self.assertRaises(ValueError):a.complete(2)
        with self.assertRaises(ValueError):a.chunk(source=2,tag=7,index=0,value=2,now=1)
        with self.assertRaises(ValueError):a.complete(2)
        with self.assertRaises(ValueError):DirectorySummary(1,1,1,2).encode()
    def test_expiry(self):
        a=Assembler(2,7,3)
        with self.assertRaises(ValueError):a.chunk(source=2,tag=7,index=0,value=1,now=4)
