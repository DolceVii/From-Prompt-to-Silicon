import unittest
from unittest.mock import patch
from nlp_batch import (BatchIO,BatchUncertain,QUERY,Status,API_BATCH,FEATURE_TYPED_SCALAR,
                       SCALAR_GPIO,SCALAR_ADC10,scalar_header,decode_scalar,parse,frame)
from nlp_io import IO,Op
import test_batch_host as base

class ScalarWire(base.MockWire):
    def __init__(self):
        super().__init__();self.features={1:0x3ff,2:0xffff};self.values={4:1,18:1023};self.cached=None
        self.no_ack=False;self.bad_tag=None;self.bad_value=None;self.drop_all=False;self.downgrade=False;self.reject=False
    def write(self,line):
        raw=bytes.fromhex(line[7:]);src,dst,kind,seq,payload=parse(raw);assert (src,dst,kind)==(1,2,QUERY)
        self.sent.append(raw);ticket=int.from_bytes(payload[:4],'big')
        if not self.no_ack:self.lines.append(f'IO TX OK {seq}\n'.encode())
        if not ticket:
            assert payload[4:]==bytes(4);self.result(seq,self.next,Status.READY);return
        assert payload[4:6]==bytes((1,11));pin,typ=payload[6:]
        if self.stale_once:
            self.stale_once=False;self.next+=1
            if self.downgrade:self.features[2]=0x7fff
            self.result(seq,ticket,Status.STALE);return
        if self.reject:self.result(seq,ticket,Status.INVALID);return
        if ticket==self.next:
            self.next+=1;self.executions+=1;self.cached=(ticket,pin,typ,self.values[pin])
        elif self.cached is None or self.cached[:3]!=(ticket,pin,typ):self.result(seq,ticket,Status.STALE);return
        if self.drop_all:return
        if self.drop_commit_once:self.drop_commit_once=False;return
        value=self.cached[3] if self.bad_value is None else self.bad_value
        tag=pin|(typ<<5) if self.bad_tag is None else self.bad_tag
        self.result(seq,ticket,Status.SPARSE,tag,value>>8,value&255)

class ScalarTests(unittest.TestCase):
    setUp=base.BatchTests.setUp;tearDown=base.BatchTests.tearDown
    def prepare(self):
        w=ScalarWire();io=BatchIO(w,2,1)
        def version(obj):return API_BATCH
        def call(obj,op,a=0,*_):assert op==Op.MAP and a==6;return w.features[obj.node]
        p1=patch.object(IO,'version',version);p2=patch.object(IO,'call',call);p1.start();p2.start();self.addCleanup(p1.stop);self.addCleanup(p2.stop)
        return w,io
    def test_numeric_chip_grammar_and_two_steady_frames(self):
        w,io=self.prepare();self.assertEqual(io.scalar_read(4),1);self.assertEqual(len(w.sent)+len(w.received),4)
        w.sent.clear();w.received.clear();self.assertEqual(io.scalar_read(18,SCALAR_ADC10),1023)
        self.assertEqual(len(w.sent)+len(w.received),2);self.assertEqual(parse(w.sent[0])[4][4:],bytes((1,11,18,1)))
        self.assertEqual(io.read(4),1);self.assertEqual(w.executions,3)
    def test_old_target_never_sends_new_opcode_and_read_falls_back(self):
        for features in (0x7fff,0x83ff,0xa3ff):
            w,io=self.prepare();w.features[2]=features
            with self.assertRaises(ValueError):io.scalar_read(4)
            with patch.object(IO,'read',return_value=0) as f:self.assertEqual(io.read(4),0);f.assert_called_once_with(4)
            self.assertFalse(w.sent)
    def test_exact_duplicate_lost_result_no_resample(self):
        w,io=self.prepare();io._next_ticket=w.next;w.drop_commit_once=True;self.assertEqual(io.scalar_read(4),1)
        self.assertEqual(w.sent[0],w.sent[1]);self.assertEqual(w.executions,1)
    def test_no_tx_ack_never_retries_even_if_result_received(self):
        w,io=self.prepare();io._next_ticket=w.next;w.no_ack=True
        with self.assertRaises(BatchUncertain):io.scalar_read(4)
        self.assertEqual(len(w.sent),1)
        with self.assertRaises(BatchUncertain):io.scalar_read(4)
        self.assertEqual(len(w.sent),1)
    def test_all_results_lost_same_ticket_only_then_poison(self):
        w,io=self.prepare();io._next_ticket=w.next;w.drop_all=True
        with self.assertRaises(BatchUncertain):io.scalar_read(4)
        self.assertEqual(w.sent[0],w.sent[1]);self.assertEqual(w.executions,1)
        with self.assertRaises(BatchUncertain):io.scalar_read(4)
        self.assertEqual(len(w.sent),2)
    def test_explicit_stale_revalidate_and_downgrade(self):
        w,io=self.prepare();io._next_ticket=w.next;w.stale_once=True;self.assertEqual(io.scalar_read(4),1)
        self.assertEqual(len(w.sent),3);self.assertEqual(parse(w.sent[1])[4],bytes(8));self.assertNotEqual(parse(w.sent[0])[4][:4],parse(w.sent[2])[4][:4])
        w.sent.clear();w.stale_once=True;w.downgrade=True
        with self.assertRaises(ValueError):io.scalar_read(4)
        self.assertEqual(len(w.sent),1)
    def test_malformed_intent_fields_refuse_before_transport(self):
        w,io=self.prepare()
        for pin,typ in [(8,0),(13,0),(0,0),(20,0),(4,1),(4,2),(4,False),(True,0)]:
            with self.assertRaises(ValueError):io.scalar_read(pin,typ)
        self.assertFalse(w.sent)
    def test_malformed_result_no_guessed_value(self):
        for pin,typ,tag,value in [(4,0,5,1),(4,0,4|32,1),(4,0,4,2),(18,1,18|32,1024),(18,1,18|64,1)]:
            w,io=self.prepare();w.bad_tag=tag;w.bad_value=value;io._next_ticket=w.next
            with self.assertRaises(BatchUncertain):io.scalar_read(pin,typ)
            self.assertEqual(len(w.sent),1)
    def test_unclaimed_rejected_never_legacy_fallback(self):
        w,io=self.prepare();w.reject=True;io._next_ticket=w.next
        with patch.object(IO,'read') as f:
            with self.assertRaises(BatchUncertain):io.read(4)
            f.assert_not_called()
        self.assertEqual(len(w.sent),1)

if __name__=='__main__':unittest.main()
