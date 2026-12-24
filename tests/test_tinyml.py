import json,pathlib,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from train_link_model import load,train,lut,infer
class TestTinyML(unittest.TestCase):
    def test_reproducibility(self):
        m=json.loads((ROOT/'ml/link_model.json').read_text());a,b=train(load());self.assertEqual((a,b),(m['intercept_q8'],m['slope_per_kbit_q8']));self.assertEqual(lut(),m['lut'])
    def test_monotonic_and_limits(self):
        a,b=train(load());table=lut();p=[infer(k,a,b,table) for k in range(12,101)];self.assertTrue(all(x>=y for x,y in zip(p,p[1:])));self.assertGreaterEqual(infer(48,a,b,table),995);self.assertLess(infer(56,a,b,table),500);self.assertLess(infer(64,a,b,table),10)
if __name__=='__main__':unittest.main()
