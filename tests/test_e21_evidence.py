import copy,json,tempfile,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from verify_e21_data import verify,verify_identity,DEFAULT,IDENTITY
class E21(unittest.TestCase):
    def test_published(self):
        self.assertEqual(verify()['fault_recovery']['confirmed'],16)
        self.assertEqual(verify_identity()['same_id']['confirmed'],16)
    def test_duplicate_write_not_accepted(self):
        d=json.loads(DEFAULT.read_text(encoding='utf-8'));d['pairs'][0]['runs'][0]['version_delta']=2
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.json';p.write_text(json.dumps(d),encoding='utf-8')
            with self.assertRaises(AssertionError):verify(p)
    def test_misreported_id_replay_not_accepted(self):
        d=json.loads(IDENTITY.read_text(encoding='utf-8'));d['pairs'][0]['runs'][0]['replayed_ack']=True
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'bad.json';p.write_text(json.dumps(d),encoding='utf-8')
            with self.assertRaises(AssertionError):verify_identity(p)
