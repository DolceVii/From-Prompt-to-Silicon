"""Offline native-core regression. Inputs are synthetic test packets and a user-owned FAP."""
import hashlib,pathlib,subprocess,sys,tempfile,unittest,struct,os
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'host'))
from prepare import frames,signed,frame,prepare,CHUNK,MAX
GCC=os.environ.get('CC','gcc')
FAP=ROOT/'evidence/nlp_bus_analyzer_v17_readback.fap'
PAIR=bytes(range(48)) # Deliberately non-secret fixture only.
class Transfer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.base=pathlib.Path(cls.tmp.name);cls.exe=cls.base/'core.exe';cls.data=FAP.read_bytes();cls.packets=list(frames(cls.data,PAIR))
        subprocess.run([GCC,'-std=c11','-Wall','-Wextra','-Werror',str(ROOT/'d8_transfer.c'),str(ROOT/'tests/core_harness.c'),'-o',str(cls.exe)],check=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def run_rx(self,packets,pair=PAIR,fail_write=False):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);(d/'pair').write_bytes(pair);(d/'wire').write_bytes(b''.join(packets));out=d/'received.fap'
            args=[str(self.exe),str(d/'pair'),str(d/'wire'),str(out)]
            if fail_write:args+=['fail']
            result=tuple(map(int,subprocess.check_output(args,text=True).split()));return result,(out.read_bytes() if out.exists() else None)
    def test_sha_vector(self):self.assertEqual(subprocess.check_output([str(self.exe),'sha-vector'],text=True).strip(),hashlib.sha256(b'abc').hexdigest())
    def test_complete_real_fap_bytes(self):
        result,data=self.run_rx(self.packets);self.assertEqual(result,(2,len(self.data),0));self.assertEqual(data,self.data)
    def test_lost_chunk_duplicate_and_repeat_pass(self):
        packets=self.packets[:5]+self.packets[6:-1]+[self.packets[-1]]+self.packets
        result,data=self.run_rx(packets);self.assertEqual(result[:2],(2,len(self.data)));self.assertGreater(result[2],0);self.assertEqual(data,self.data)
    def test_authenticated_duplicate(self):
        packets=self.packets[:3]+[self.packets[0],self.packets[1],self.packets[2]]+self.packets[3:]
        result,data=self.run_rx(packets);self.assertEqual(result,(2,len(self.data),0));self.assertEqual(data,self.data)
    def test_wrong_key_and_nonce(self):
        for pair in (b'\xaa'*32+PAIR[32:],PAIR[:32]+b'\xaa'*16):
            result,data=self.run_rx(self.packets,pair);self.assertEqual(result[0:2],(0,0));self.assertIsNone(data)
    def test_bad_hmac_crc_valid(self):
        original=self.packets[1][14:-2]; altered=bytearray(original);altered[22]^=1
        result,data=self.run_rx([self.packets[0],frame(altered),self.packets[-1]]);self.assertEqual(result[0:2],(1,0));self.assertIsNone(data)
    def test_missing_finish_and_incomplete(self):
        for packets in (self.packets[:-1],self.packets[:3]+self.packets[-1:]):
            result,data=self.run_rx(packets);self.assertEqual(result[0],1);self.assertIsNone(data)
    def test_signed_oversize_manifest(self):
        p=signed(PAIR,b'\x01'+PAIR[32:]+struct.pack('<I',MAX+1)+bytes(32));result,data=self.run_rx([p]);self.assertEqual(result,(0,0,1));self.assertIsNone(data)
    def test_wrong_final_hash(self):
        p=signed(PAIR,b'\x01'+PAIR[32:]+struct.pack('<I',len(self.data))+bytes(32));result,data=self.run_rx([p]+self.packets[1:]);self.assertEqual(result[0],3);self.assertIsNone(data)
    def test_storage_write_failure_never_commits(self):
        result,data=self.run_rx(self.packets,fail_write=True);self.assertEqual(result[:2],(3,0));self.assertIsNone(data)
    def test_production_prepare_entrypoint(self):
        with tempfile.TemporaryDirectory() as d:
            out=pathlib.Path(d)/'sealed';info=prepare(FAP,out,2);pair=(out/'pair.bin').read_bytes();wire=(out/'frames.bin').read_bytes()
            self.assertEqual(len(pair),48);self.assertEqual(info['sha256'],hashlib.sha256(self.data).hexdigest())
            result,data=self.run_rx([wire],pair);self.assertEqual(result[:2],(2,len(self.data)));self.assertEqual(data,self.data)
if __name__=='__main__':unittest.main(verbosity=2)
