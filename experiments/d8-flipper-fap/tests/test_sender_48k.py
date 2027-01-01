import pathlib,sys,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'host'))
from prepare import prepare
from send_48k_example import validate_session,send_rounds
FAP=ROOT/'evidence/nlp_bus_analyzer_v17_readback.fap'
class Mock:
    def __init__(self):self.writes=[];self.in_waiting=0
    def write(self,f):self.writes.append(f);return len(f)
    def flush(self):pass
class Sender48(unittest.TestCase):
    def test_exact_session_and_pacing(self):
        with tempfile.TemporaryDirectory() as d:
            session=pathlib.Path(d)/'session';prepare(FAP,session,3);one=validate_session(session,FAP)
            s=Mock();time=[0.0];renews=[]
            def pause(t):time[0]+=t
            result=send_rounds(s,one,lambda:renews.append(time[0]),lambda:time[0],pause,lambda _:None)
            self.assertEqual(s.writes,one*3);self.assertEqual(result['sent_frames'],600);self.assertFalse(result['receiver_ack']);self.assertGreaterEqual(len(renews),25)
    def test_wrong_payload_and_tampered_session(self):
        with tempfile.TemporaryDirectory() as d:
            path=pathlib.Path(d);session=path/'session';prepare(FAP,session,3);bad=path/'bad.fap';bad.write_bytes(b'\x7fELF')
            with self.assertRaises(ValueError):validate_session(session,bad)
            f=session/'frames.bin';wire=bytearray(f.read_bytes());wire[-1]^=1;f.write_bytes(wire)
            with self.assertRaises(ValueError):validate_session(session,FAP)
if __name__=='__main__':unittest.main(verbosity=2)
