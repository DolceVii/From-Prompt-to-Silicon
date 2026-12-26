
import pathlib,sys,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from issuer_ledger import reserve_image_version,IssuerPolicyError
from updater import make_manifest_checked,APP,STAGE1
class IssuerLedgerTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.p=pathlib.Path(self.temp.name)/'issuer.json';self.uid=b'A'*11
    def test_exact_recovery_and_different_bytes(self):
        a=reserve_image_version(self.p,self.uid,APP,3,2,b'AB'+b'\xff'*126)
        self.assertFalse(a['exact_replay'])
        self.assertTrue(reserve_image_version(self.p,self.uid,APP,3,2,b'AB'+b'\xff'*126)['exact_replay'])
        with self.assertRaises(IssuerPolicyError):reserve_image_version(self.p,self.uid,APP,3,2,b'AC'+b'\xff'*126)
        with self.assertRaises(IssuerPolicyError):reserve_image_version(self.p,self.uid,APP,3,3,b'AB'+b'\xff'*126)
    def test_floor_and_component_independent(self):
        reserve_image_version(self.p,self.uid,APP,5,1,b'A')
        with self.assertRaises(IssuerPolicyError):reserve_image_version(self.p,self.uid,APP,4,1,b'A')
        self.assertFalse(reserve_image_version(self.p,self.uid,STAGE1,1,1,b'B')['exact_replay'])
    def test_owner_mismatch_and_lock(self):
        reserve_image_version(self.p,self.uid,APP,3,1,b'A')
        with self.assertRaises(IssuerPolicyError):reserve_image_version(self.p,b'B'*11,APP,4,1,b'A')
        lock=self.p.with_suffix('.json.lock');lock.write_text('')
        with self.assertRaises(IssuerPolicyError):reserve_image_version(self.p,self.uid,APP,4,1,b'A')
        self.assertTrue(lock.exists())
    def test_checked_manifest(self):
        image=b'A'+b'\xff'*(0x6780-1);key=b'k'*16
        a=make_manifest_checked(self.p,key,self.uid,APP,3,1,image)
        self.assertEqual(a,make_manifest_checked(self.p,key,self.uid,APP,3,1,image))
        with self.assertRaises(IssuerPolicyError):make_manifest_checked(self.p,key,self.uid,APP,3,1,b'B'+image[1:])
if __name__=='__main__':unittest.main()
