import unittest,json
from pathlib import Path
from nlp_chip_language import encode_semantic,decode_semantic,required_features
from nlp_batch import decode_group,decode_result,parse
from examples.typed_group_node2_benchmark import benchmark

class SchemaBenchTests(unittest.TestCase):
    def test_numeric_schema_vector(self):
        d=json.loads((Path(__file__).resolve().parents[1]/"tests/fixtures/typed_group.json").read_text())
        self.assertEqual(d["negotiation"]["typed_group_target_required_mask"],required_features(12))
        row=d["test_vectors"][-1]
        req=encode_semantic(source=1,target=2,sequence=42,ticket=100,op=12,arg_a=0,arg_b=252,gateway_api=0x900,target_api=0x900,gateway_features=0x3ff,target_features=0x1ffff)
        self.assertEqual(req.hex(),row["request_hex"]);self.assertEqual(decode_semantic(req)["operation"],12)
        self.assertEqual(decode_group(decode_result(parse(bytes.fromhex(row["result_hex"]))[4]),0,252),168)
    def test_benchmark_mock_cleanup_and_counts(self):
        class Fake:
            def __init__(self):self.claims={};self.n=0;self.releases=[]
            def resources(self):return {"maps":{"free":252}}
            def supports_group(self):return True
            def supports_scalar(self):return True
            def call(self,op,a,p):return self.claims.get(p,0)
            def mode(self,p,mode,initial):self.claims[p]=mode;return mode
            def scalar_read(self,p):self.n+=1;return int(p!=4)
            def group_read(self,g,m):self.n+=1;return m&~16
            def counters(self):return self.n,self.n
            def release_pin(self,p):self.releases.append(p);del self.claims[p];return 0
        mock=Fake();result=benchmark(mock,[2,3,4,5,6,7],2,True)
        self.assertEqual(result["steady_nominal_frames"],{"scalar":12,"group":2})
        self.assertEqual(result["timing"]["scalar"]["request_attempts"],12)
        self.assertEqual(result["timing"]["group"]["request_attempts"],2)
        self.assertFalse(mock.claims);self.assertEqual(mock.releases,[7,6,5,4,3,2])
