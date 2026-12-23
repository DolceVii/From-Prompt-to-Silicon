import unittest
import test_batch_host as base
import test_semantic_host as semantic
from nlp_batch import SEMANTIC, QUERY, RESULT, BYTES, Status, parse, frame, BatchUncertain

class SparseWire(semantic.SemanticWire):
    slots=(0,0,0)
    fail=None
    corrupt=False
    def write(self,line):
        raw=bytes.fromhex(line[7:].decode());owner,target,kind,seq,payload=parse(raw)
        if kind != SEMANTIC or payload[5]!=9:return super().write(line)
        if self.slots is None: # dense: same reply as ordinary bitmap, typed op 9 accepted
            original=bytearray(raw);original[12]=6
            from nlp_upload import crc16
            original[15:]=crc16(original[:15]).to_bytes(2,"big")
            return super().write(b"IO RAW "+original.hex().encode()+b"\n")
        self.sent.append(raw);token=int.from_bytes(payload[:4],"big")
        self.lines.append(f"IO TX OK {seq}\n".encode())
        if token!=self.ticket:
            self.ticket=token;self.next=token+1;self.done=True;self.executions+=1
        if self.drop_commit_once:self.drop_commit_once=False;return
        if self.fail is not None:self.result(seq,token,Status.IO_ERROR,error=self.fail);return
        if self.corrupt:
            bad=frame(RESULT,2,1,seq,token.to_bytes(4,"big")+bytes((Status.SPARSE,*self.slots)))
            bad=bad[:-1]+bytes([bad[-1]^1]);self.lines.append(b"IO RX "+bad.hex().encode()+b"\n")
            self.lines.append(b"IO RX "+frame(RESULT,2,1,seq,(token+77).to_bytes(4,"big")+bytes((Status.SPARSE,0,0,0))).hex().encode()+b"\n")
        self.result(seq,token,Status.SPARSE,*self.slots)

def client(wire):
    io=semantic.client(wire);io._sparse_supported=True;return io

class SparseTests(unittest.TestCase):
    setUp=base.BatchTests.setUp;tearDown=base.BatchTests.tearDown
    def test_empty_one_three_and_steady_frames(self):
        wire=SparseWire();io=client(wire)
        for slots,expected in [((0,0,0),[]),((0x27,0,0),[0x27]),((8,39,119),[8,39,119])]:
            wire.slots=slots;wire.sent.clear();wire.received.clear();io._next_ticket=wire.next
            self.assertEqual(io.scan_i2c_fast(),expected)
            self.assertEqual(len(wire.sent)+len(wire.received),2)
            self.assertEqual(parse(wire.sent[0])[4][5],9)
    def test_dense_fallback(self):
        wire=SparseWire();wire.slots=None;wire.output=bytes([0xff]*14);io=client(wire);io._next_ticket=wire.next
        self.assertEqual(io.scan_i2c_fast(),list(range(8,120)))
        self.assertEqual(len(wire.sent)+len(wire.received),6)
    def test_wrong_ticket_and_crc_ignored(self):
        wire=SparseWire();wire.slots=(0x27,0,0);wire.corrupt=True;io=client(wire)
        self.assertEqual(io.scan_i2c_fast(),[0x27]);self.assertEqual(wire.executions,1)
    def test_duplicate_retry_no_reexecution(self):
        wire=SparseWire();wire.slots=(0x27,0,0);wire.drop_commit_once=True;io=client(wire)
        self.assertEqual(io.scan_i2c_fast(),[0x27]);self.assertEqual(wire.executions,1)
        sends=[raw for raw in wire.sent if parse(raw)[2]==SEMANTIC];self.assertEqual(sends[0],sends[1])
    def test_malformed_and_timeout_not_empty(self):
        for slots in [(0,39,0),(39,39,0),(119,8,0),(7,0,0),(120,0,0)]:
            wire=SparseWire();wire.slots=slots
            with self.assertRaises(BatchUncertain):client(wire).scan_i2c_fast()
        wire=SparseWire();wire.fail=-8
        with self.assertRaises(OSError):client(wire).scan_i2c_fast()
    def test_legacy_semantic_fallback(self):
        wire=semantic.SemanticWire();wire.output=bytes(14);io=semantic.client(wire)
        io.scan_i2c_fast();self.assertEqual([parse(f)[4][5] for f in wire.sent if parse(f)[2]==SEMANTIC],[6])

if __name__=='__main__':unittest.main()
