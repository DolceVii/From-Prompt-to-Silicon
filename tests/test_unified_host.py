import unittest
import test_batch_host as base
import test_semantic_host as semantic
import test_sparse_host as sparse
from nlp_batch import compact_stream, compact, SEMANTIC, OPEN, parse, BatchIO, BatchUncertain
from examples.semantic_benchmark import lcd_strobe_batches, frame_count
from examples.batch_lcd_clock import lcd_batches

class UnifiedTests(unittest.TestCase):
    setUp=base.BatchTests.setUp;tearDown=base.BatchTests.tearDown
    def test_explicit_mode_fallback(self):
        wire=base.MockWire();io=base.fake_client(wire);io._semantic_supported=True;io._sparse_supported=True;io.set_semantic_mode('batch');wire.output=bytes(14)
        self.assertEqual(io.scan_i2c_fast(),[]);self.assertIn(OPEN,wire.kinds());self.assertNotIn(SEMANTIC,wire.kinds())
        wire=semantic.SemanticWire();io=semantic.client(wire);io._sparse_supported=True;io.set_semantic_mode('basic');wire.output=bytes(14)
        self.assertEqual(io.scan_i2c_fast(),[]);self.assertEqual([parse(f)[4][5] for f in wire.sent if parse(f)[2]==SEMANTIC],[6])
        wire=semantic.SemanticWire();io=semantic.client(wire);io.set_semantic_mode('compact')
        with self.assertRaises(ValueError):io.scan_i2c_fast()
        self.assertFalse(any(parse(f)[2]==SEMANTIC for f in wire.sent))
    def test_stream_encoding_and_bounds(self):
        block=dict(port=0,mask=0xE8,strobe=11,width_us=2,gap_us=50,values=[0x20,0x48])
        self.assertEqual(compact_stream([block]),bytes([0x72,0,0xE8,11,2,50,2,0x20,0x48]))
        for update in (dict(strobe=3),dict(strobe=8),dict(mask=0),dict(width_us=0),dict(values=[0x01]),dict(values=[0]*26),dict(width_us=255,gap_us=255,values=[0]*20)):
            with self.assertRaises(ValueError):compact_stream([dict(block,**update)])
        wire=base.MockWire();io=base.fake_client(wire)
        with self.assertRaises(ValueError):io.strobe_sequence([block])
        self.assertFalse(wire.sent)
        io._strobe_supported=True;io.strobe_sequence([block]);self.assertEqual(wire.executions,1)
    def test_lcd_frame_counts(self):
        for n,expected in [(1,(12,9)),(2,(21,10)),(8,(57,19)),(16,(105,23))]:
            old=sum(frame_count(compact(s)) for s in lcd_batches(0,0,'0'*n))
            new=sum(frame_count(compact_stream(s)) for s in lcd_strobe_batches(0,0,'0'*n))
            self.assertEqual((old,new),expected)

if __name__=='__main__':unittest.main()
