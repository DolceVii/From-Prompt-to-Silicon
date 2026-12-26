
import copy,json,pathlib,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from analyze_e14 import validate,summarize_stress
class E14EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=json.loads((ROOT/'docs/NLP_BUS_E14_Validation_20261226.json').read_text(encoding='utf-8'))
    def test_matched_actual_records(self):
        post=validate(self.doc['primary']);self.assertEqual(len(post),8)
        self.assertEqual(self.doc['first_incomplete_summary']['complete_arms'],16)
        self.assertEqual(self.doc['prior_E3_incomplete']['complete_blocks'],20)
    def test_payload_tamper_detected(self):
        d=copy.deepcopy(self.doc['primary']);d['pairs'][0]['arms'][0]['trials'][0]['payload_sha256']='0'*64
        with self.assertRaises(ValueError):validate(d)
    def test_future_forecast_tamper_detected(self):
        d=copy.deepcopy(self.doc['primary']);d['pairs'][-1]['arms'][-1]['trials'][-1]['p_online']=.123
        with self.assertRaises(ValueError):validate(d)
if __name__=='__main__':unittest.main()
