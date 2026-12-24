import sys,pathlib,struct,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from updater import make_frame,Decoder
class TestPeerWire(unittest.TestCase):
    def test_request_result(self):
        requester=bytes(range(1,12));worker=bytes(range(11,22));ticket=0x3040
        job=requester+struct.pack('<HB',ticket,56)
        self.assertEqual(len(job),14)
        self.assertEqual(Decoder().feed(make_frame(0x41,worker,job)),[(0x41,worker,job)])
        result=worker+struct.pack('<HBBHH',ticket,0,56,385,149)
        self.assertEqual(len(result),19)
        self.assertEqual(Decoder().feed(make_frame(0x42,requester,result)),[(0x42,requester,result)])
    def test_bad_crc(self):
        frame=bytearray(make_frame(0x41,bytes(range(11)),bytes(14)));frame[-1]^=1
        self.assertEqual(Decoder().feed(frame),[])
if __name__=='__main__':unittest.main()
