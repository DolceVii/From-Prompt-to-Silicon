import unittest
import json
from pathlib import Path
from nlp_batch import decode_result,decode_scalar
from nlp_chip_language import *
from nlp_batch import BatchUncertain
from nlp_inventory import Inventory
from nlp_mcp_inventory import Scope
from nlp_intent_scheduler import IntentScheduler,Policy
from test_inventory import FakeIO
from test_mcp_scope_ops import Hardware

class ChipCodecTests(unittest.TestCase):
    def args(self,op=11,**kw):
        return dict(source=1,target=2,sequence=7,ticket=0x12345678,op=op,gateway_api=0x900,target_api=0x900,gateway_features=0x3ff,target_features=0xffff,**kw)
    def test_exact_scalar_example_and_native_roundtrip(self):
        raw=encode_semantic(**self.args(arg_a=4,arg_b=0));self.assertEqual(raw.hex(),'0001024800020712345678010b040094ab')
        d=decode_semantic(raw);self.assertEqual(d['operation'],11);self.assertEqual(d['argument_a'],4);self.assertEqual(d['argument_b'],0)
        native=frame(SEMANTIC,1,2,7,bytes.fromhex('12345678000b0400'));self.assertTrue(decode_semantic(native)['native_kind76'])
    def test_existing_typed_semantics_same_frame(self):
        for op in (6,8,9,10):
            raw=encode_semantic(**self.args(op));self.assertEqual(parse(raw)[4][4:],bytes((1,op,0,0)));self.assertEqual(decode_semantic(raw)['operation'],op)
    def test_explicit_feature_and_invalid_arguments(self):
        for change in ({'target_features':0x7fff},{'target_features':0x83ff},{'gateway_features':0x1ff},{'target_api':0x800},{'ticket':0},{'arg_a':8},{'arg_a':4,'arg_b':1},{'arg_a':4,'arg_b':2},{'op':12}):
            args=self.args(arg_a=4,arg_b=0);args.update(change)
            with self.assertRaises(ValueError):encode_semantic(**args)
    def test_malformed_binary_no_canonical_parse(self):
        for marker,op,a,b in ((0,11,4,0),(2,11,4,0),(1,8,1,0),(1,11,8,0),(1,11,4,2)):
            raw=frame(QUERY,1,2,7,bytes.fromhex('12345678')+bytes((marker,op,a,b)))
            with self.assertRaises(ValueError):decode_semantic(raw)
        raw=encode_semantic(**self.args(arg_a=4,arg_b=0));bad=raw[:-1]+bytes([raw[-1]^1])
        with self.assertRaises(ValueError):decode_semantic(bad)
    def test_machine_schema_matches_execution_codec_and_vectors(self):
        d=json.loads((Path(__file__).resolve().parents[1]/'tests/fixtures/typed_scalar.json').read_text(encoding='utf-8-sig'))
        self.assertEqual(d['negotiation']['typed_scalar_target_required_mask'],required_features(11))
        self.assertEqual(d['physical_wire']['frame_bytes'],17)
        for vector,value in zip(d['test_vectors'],(1,1023)):
            request=decode_semantic(bytes.fromhex(vector['request_hex']))
            src,dst,kind,seq,payload=parse(bytes.fromhex(vector['result_hex']))
            self.assertEqual((src,dst,seq),(request['target'],request['source'],request['sequence']))
            self.assertEqual(decode_scalar(decode_result(payload),request['argument_a'],request['argument_b']),value)
    def test_numeric_scope_adapter_no_extra_authorization(self):
        hardware=Hardware();inv=Inventory(None,io_factory=lambda l,n:hardware)
        s=IntentScheduler({'a':Policy(Scope([2],gpio_out=[(2,4)],allow_write=True,wiring_verified=True))},lambda:inv)
        self.addCleanup(s.close);a=s.bind('a')
        with self.assertRaises(PermissionError):submit_scoped(a,1,HostIntent.I2C_TRANSFER,{'node':2,'address':39,'tx':[1],'read':0})
        submit_scoped(a,2,HostIntent.GPIO_WRITE,{'node':2,'pin':5,'value':1});r=scoped_status(a,2,1);self.assertEqual(r['status'],'refused_or_failed');self.assertFalse(hardware.calls)
        submit_scoped(a,3,HostIntent.GPIO_WRITE,{'node':2,'pin':4,'value':1});r=scoped_status(a,3,1);self.assertEqual(r['status'],'completed');self.assertEqual(hardware.values[4],1)
        with self.assertRaises(ValueError):submit_scoped(a,3,HostIntent.GPIO_WRITE,{'node':2,'pin':4,'value':0})
        self.assertEqual(hardware.values[4],1)
        submit_scoped(a,4,HostIntent.GPIO_WRITE,{'node':2,'pin':4,'value':0,'allow_write':True});self.assertEqual(scoped_status(a,4,1)['status'],'refused_or_failed');self.assertEqual(hardware.values[4],1)

if __name__=='__main__':unittest.main()
