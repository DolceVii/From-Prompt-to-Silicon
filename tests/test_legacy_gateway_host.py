import unittest
from unittest.mock import patch

import test_batch_host as base
import test_semantic_host as semantic
import test_sparse_host as sparse
from nlp_batch import (BatchIO, BatchUncertain, SEMANTIC, QUERY, OPEN, COMMIT,
                       DATA, READ, Status, API_BATCH, parse, frame)
from nlp_io import IO, Op
from nlp_upload import crc16

V08_FEATURES=0x1FF
V09_FEATURES=0x3FF
V010_FEATURES=0x1FFF
V011_FEATURES=0x3FFF

class LegacyGatewayWire(sparse.SparseWire):
    """Mock v0.9 gateway accepts only kinds 69/70/71/72/74.
    Target consumes extended QUERY as the canonical semantic operation.
    The actual target C++ implementation is covered by the native harness.
    """
    def write(self,line):
        raw=bytes.fromhex(line[7:].decode());owner,target,kind,seq,payload=parse(raw)
        assert kind in (OPEN,DATA,COMMIT,QUERY,READ), "legacy gateway rejects non-whitelisted kind"
        if kind==QUERY and payload[4:]:
            if payload[4:]==bytes(4):
                return super().write(line)
            assert payload[4]==1 and payload[5] in (6,8,9) and payload[6:]==bytes(2)
            equivalent=frame(SEMANTIC,owner,target,seq,payload[:4]+bytes((0,payload[5],0,0)))
            sent_before=len(self.sent)
            super().write(b"IO RAW "+equivalent.hex().encode()+b"\n")
            assert len(self.sent)==sent_before+1
            self.sent[-1]=raw  # preserve actual on-wire kind and CRC
            return
        return super().write(line)

def negotiated(wire, gw, target, gw_api=API_BATCH, target_api=API_BATCH):
    io=BatchIO(wire,2,1)
    def version(self):return gw_api if self.node==1 else target_api
    def call(self,op,a=0,*_):
        assert op==Op.MAP and a==6
        return gw if self.node==1 else target
    with patch.object(IO,"version",version),patch.object(IO,"call",call):
        io.supports_batch()
    return io

class LegacyGatewayTests(unittest.TestCase):
    setUp=base.BatchTests.setUp
    tearDown=base.BatchTests.tearDown

    def test_old_gateway_new_target_sparse_steady_two_frames(self):
        wire=LegacyGatewayWire();wire.slots=(0x27,0,0)
        io=negotiated(wire,V09_FEATURES,V011_FEATURES)
        self.assertTrue(io._semantic_query_supported and io._sparse_supported and io._strobe_supported)
        self.assertEqual(io.scan_i2c_fast(),[0x27])
        wire.sent.clear();wire.received.clear()
        self.assertEqual(io.scan_i2c_fast(),[0x27])
        self.assertEqual(wire.kinds(),[QUERY])
        self.assertEqual(parse(wire.sent[0])[4][4:],bytes((1,9,0,0)))
        self.assertEqual(len(wire.sent)+len(wire.received),2)

    def test_frame_equivalence_and_native_compatibility(self):
        wire=LegacyGatewayWire();wire.output=bytes(range(18))
        io=negotiated(wire,V09_FEATURES,V011_FEATURES);io._next_ticket=wire.next
        self.assertEqual(io.batch(8),wire.output)
        actual=wire.sent[0];owner,target,kind,seq,payload=parse(actual)
        self.assertEqual((kind,payload[4:]),(QUERY,bytes((1,8,0,0))))
        canon=frame(SEMANTIC,owner,target,seq,payload[:4]+bytes((0,8,0,0)))
        modern=semantic.SemanticWire();modern.output=wire.output
        modern_target=negotiated(modern,V010_FEATURES,V010_FEATURES)
        modern_target._next_ticket=modern.next
        self.assertEqual(modern_target.batch(8),wire.output)
        self.assertEqual(canon,modern.sent[0])
        self.assertEqual(wire.received,modern.received)

    def test_old_target_never_receives_extended_query(self):
        for target in (V09_FEATURES,V010_FEATURES):
            wire=base.MockWire();wire.output=bytes(14)
            io=negotiated(wire,V09_FEATURES,target)
            self.assertFalse(io._semantic_query_supported)
            self.assertEqual(io.batch(6),wire.output)
            self.assertIn(OPEN,wire.kinds());self.assertNotIn(SEMANTIC,wire.kinds())
            self.assertTrue(all(parse(raw)[4][4:]==bytes(4) for raw in wire.sent if parse(raw)[2]==QUERY))

    def test_old_gateway_new_target_fallback_when_target_bit_missing(self):
        wire=base.MockWire();wire.output=bytes(14)
        io=negotiated(wire,V09_FEATURES,V010_FEATURES)
        self.assertFalse(io._semantic_supported)
        self.assertTrue(io._strobe_supported) # opaque compact payload, target consumes opcode
        self.assertEqual(io.scan_i2c_fast(),[])
        self.assertIn(OPEN,wire.kinds())

    def test_v08_gateway_detected_no_batch_no_extended_query(self):
        wire=base.MockWire()
        io=negotiated(wire,V08_FEATURES,V011_FEATURES,0x0800,API_BATCH)
        self.assertFalse(io.supports_batch())
        self.assertFalse(io._semantic_query_supported)
        with self.assertRaises(RuntimeError):io.batch(6)
        self.assertFalse(wire.sent)

    def test_incomplete_target_feature_mask_no_extension(self):
        wire=base.MockWire();wire.output=bytes(14)
        io=negotiated(wire,V09_FEATURES,0x23FF) # query bit without semantic bit
        self.assertFalse(io._semantic_query_supported)
        self.assertEqual(io.scan_i2c_fast(),[])
        self.assertIn(OPEN,wire.kinds())

    def test_loss_resends_identical_encoded_query(self):
        wire=LegacyGatewayWire();wire.slots=(0x27,0,0);wire.drop_commit_once=True
        io=negotiated(wire,V09_FEATURES,V011_FEATURES)
        self.assertEqual(io.scan_i2c_fast(),[0x27])
        commands=[r for r in wire.sent if parse(r)[2]==QUERY and parse(r)[4][4:]==bytes((1,9,0,0))]
        self.assertEqual(commands[0],commands[1])
        self.assertEqual(wire.executions,1)

    def test_dense_and_missing_return_fragment(self):
        wire=LegacyGatewayWire();wire.slots=None;wire.output=bytes([0xff]*14);wire.drop_return=2
        io=negotiated(wire,V09_FEATURES,V011_FEATURES)
        self.assertEqual(io.scan_i2c_fast(),list(range(8,120)))
        self.assertEqual(wire.executions,1)
        self.assertEqual([parse(f)[3] for f in wire.sent if parse(f)[2]==READ],[2])

    def test_strobe_new_target_does_not_depend_on_gateway_feature(self):
        wire=base.MockWire();io=negotiated(wire,V09_FEATURES,V011_FEATURES)
        block=dict(port=0,mask=0xE8,strobe=11,width_us=2,gap_us=50,values=[0x20,0x48])
        self.assertTrue(io.supports_strobe());self.assertEqual(io.strobe_sequence([block]),b"")
        self.assertEqual(wire.executions,1)
        self.assertTrue(all(k in (OPEN,DATA,COMMIT,QUERY,READ) for k in wire.kinds()))

if __name__=="__main__":unittest.main()
