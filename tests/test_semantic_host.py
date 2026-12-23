import unittest
from unittest.mock import patch
import test_batch_host as base
from test_batch_host import MockWire, fake_client
from nlp_batch import SEMANTIC, QUERY, READ, OPEN, COMMIT, RESULT, BYTES, Status, parse, BatchUncertain
from nlp_io import IO


class SemanticWire(MockWire):
    def write(self, line):
        raw=bytes.fromhex(line[7:].decode());owner,target,kind,seq,payload=parse(raw)
        if kind!=SEMANTIC:return super().write(line)
        assert (owner,target)==(1,2)
        self.sent.append(raw)
        self.lines.append(f"IO TX OK {seq}\n".encode())
        token=int.from_bytes(payload[:4],"big")
        if self.stale_once:
            self.stale_once=False;self.next+=1;self.result(seq,token,Status.STALE);return
        if token==self.ticket and self.done:
            self.result(seq,token,Status.DONE,size=len(self.output));return
        if token!=self.next:
            self.result(seq,token,Status.STALE);return
        assert payload[4:]==bytes((0,payload[5],0,0)) and payload[5] in (6,8)
        self.ticket=token;self.next=token+1;self.done=True;self.executions+=1
        if self.drop_commit_once:self.drop_commit_once=False;return
        self.result(seq,token,Status.DONE,size=len(self.output))
        for slot in range((len(self.output)+3)//4):
            if slot!=self.drop_return:self.response(BYTES,slot,token,self.output[slot*4:slot*4+4])


def client(wire):
    io=fake_client(wire);io._semantic_supported=True
    return io


class SemanticTests(unittest.TestCase):
    setUp=base.BatchTests.setUp
    tearDown=base.BatchTests.tearDown

    def test_steady_frame_count_and_typed_payload(self):
        wire=SemanticWire();io=client(wire);wire.output=bytes(14)
        io.batch(6);wire.sent.clear();wire.received.clear()
        self.assertEqual(io.batch(6),wire.output)
        self.assertEqual(wire.kinds(),[SEMANTIC]);self.assertEqual(len(wire.sent)+len(wire.received),6)
        wire.sent.clear();wire.received.clear();wire.output=bytes(18)
        self.assertEqual(io.batch(8),wire.output)
        self.assertEqual(len(wire.sent)+len(wire.received),7)
        self.assertFalse(any(k in wire.kinds() for k in (OPEN,COMMIT)))

    def test_loss_recovers_missing_fragment(self):
        wire=SemanticWire();wire.output=bytes(range(14));wire.drop_return=2
        self.assertEqual(client(wire).batch(6),wire.output)
        self.assertEqual(wire.executions,1)
        self.assertEqual([parse(f)[3] for f in wire.sent if parse(f)[2]==READ],[2])

    def test_lost_reply_retries_same_ticket(self):
        wire=SemanticWire();wire.output=bytes(range(14));wire.drop_commit_once=True
        self.assertEqual(client(wire).batch(6),wire.output)
        commands=[f for f in wire.sent if parse(f)[2]==SEMANTIC]
        self.assertEqual(commands[0],commands[1]);self.assertEqual(wire.executions,1)

    def test_stale_ticket_negotiates(self):
        wire=SemanticWire();wire.output=bytes(14);wire.stale_once=True
        self.assertEqual(client(wire).batch(6),wire.output)
        self.assertEqual(wire.kinds().count(QUERY),2);self.assertEqual(wire.executions,1)

    def test_invalid_operation_and_result_size(self):
        wire=SemanticWire();io=client(wire);wire.output=bytes(13)
        with self.assertRaises(ValueError):io.semantic_read(2)
        self.assertFalse(wire.sent)
        with self.assertRaises(BatchUncertain):io.semantic_read(6)

    def test_mixed_version_falls_back(self):
        wire=MockWire();io=fake_client(wire);wire.output=bytes(14)
        self.assertEqual(io.batch(6),wire.output);self.assertIn(OPEN,wire.kinds())
        self.assertNotIn(SEMANTIC,wire.kinds())

if __name__=='__main__':unittest.main()
