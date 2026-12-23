import unittest
from unittest.mock import patch
from nlp_batch import BatchIO,BatchUncertain,QUERY,Status,API_BATCH,group_header,decode_group,parse
from nlp_io import IO,Op
import test_batch_host as base
import test_mcp_scope_ops as scope_base

class GroupWire(base.MockWire):
    def __init__(self):
        super().__init__();self.features={1:0x3ff,2:0x1ffff}
        self.cached=None;self.no_ack=False;self.drop_all=False;self.bad=None;self.downgrade=False
    def write(self,line):
        raw=bytes.fromhex(line[7:]);src,dst,kind,seq,payload=parse(raw);assert (src,dst,kind)==(1,2,QUERY)
        self.sent.append(raw);ticket=int.from_bytes(payload[:4],'big')
        if not self.no_ack:self.lines.append(f'IO TX OK {seq}\n'.encode())
        if not ticket:
            assert payload[4:]==bytes(4);self.result(seq,self.next,Status.READY);return
        assert payload[4:6]==bytes((1,12));group,mask=payload[6:];group_header(group,mask)
        if self.stale_once:
            self.stale_once=False;self.next+=1
            if self.downgrade:self.features[2]=0xffff
            self.result(seq,ticket,Status.STALE);return
        if ticket==self.next:
            self.next+=1;self.executions+=1;self.cached=(ticket,group,mask,mask&0xaa)
        elif self.cached is None or self.cached[:3]!=(ticket,group,mask):self.result(seq,ticket,Status.STALE);return
        if self.drop_all:return
        if self.drop_commit_once:self.drop_commit_once=False;return
        fields=(group,mask,self.cached[3]) if self.bad is None else self.bad
        self.result(seq,ticket,Status.SPARSE,*fields)

class GroupTests(unittest.TestCase):
    setUp=base.BatchTests.setUp;tearDown=base.BatchTests.tearDown
    def prepare(self):
        w=GroupWire();io=BatchIO(w,2,1)
        def version(obj):return API_BATCH
        def call(obj,op,a=0,*_):assert op==Op.MAP and a==6;return w.features[obj.node]
        p1=patch.object(IO,'version',version);p2=patch.object(IO,'call',call);p1.start();p2.start();self.addCleanup(p1.stop);self.addCleanup(p2.stop)
        return w,io
    def test_group_grammar_exhaustive(self):
        for g in range(256):
            for m in range(256):
                good=g<=2 and m and not ((m<<(g*8))&~0xfdefc)
                if good:self.assertEqual(group_header(g,m),bytes((1,12,g,m)))
                else:
                    with self.assertRaises(ValueError):group_header(g,m)
        for g,m in [(False,4),(0,True),(-1,4),(0,-1),(0,256),(1,1)]:
            with self.assertRaises(ValueError):group_header(g,m)
    def test_two_steady_frames_six_pins(self):
        w,io=self.prepare();self.assertEqual(io.group_read(0,0xfc),0xa8);self.assertEqual(len(w.sent)+len(w.received),4)
        w.sent.clear();w.received.clear();self.assertEqual(io.group_read(1,0xde),0x8a)
        self.assertEqual(len(w.sent)+len(w.received),2);self.assertEqual(parse(w.sent[0])[4][4:],bytes((1,12,1,0xde)))
    def test_old_target_never_sends(self):
        w,io=self.prepare();w.features[2]=0xffff
        with self.assertRaises(ValueError):io.group_read(0,4)
        self.assertFalse(w.sent)
    def test_lost_reply_exact_cache(self):
        w,io=self.prepare();io._next_ticket=w.next;w.drop_commit_once=True
        self.assertEqual(io.group_read(0,0xfc),0xa8);self.assertEqual(w.sent[0],w.sent[1]);self.assertEqual(w.executions,1)
    def test_uncertain_transmit(self):
        w,io=self.prepare();io._next_ticket=w.next;w.no_ack=True
        for _ in range(2):
            with self.assertRaises(BatchUncertain):io.group_read(0,4)
        self.assertEqual(len(w.sent),1)
    def test_malformed_result_poison_no_retry(self):
        for bad in ((1,4,0),(0,8,0),(0,4,8)):
            w,io=self.prepare();w.bad=bad;io._next_ticket=w.next
            for _ in range(2):
                with self.assertRaises(BatchUncertain):io.group_read(0,4)
            self.assertEqual(len(w.sent),1)
    def test_stale_revalidate_no_downgrade_fallback(self):
        w,io=self.prepare();io._next_ticket=w.next;w.stale_once=True;w.downgrade=True
        with self.assertRaises(ValueError):io.group_read(0,4)
        self.assertEqual(len(w.sent),1)

class GroupHardware(scope_base.Hardware):
    def supports_group(self):return True
    def group_read(self,g,m):
        self.calls.append(("group",g,m));return sum((self.values.get(g*8+b,0)&1)<<b for b in range(8) if m&(1<<b))

class ScopeGroupTests(unittest.TestCase):
    make=scope_base.Tests.make;factory=scope_base.Tests.factory;tool=scope_base.Tests.tool
    def test_scope_and_order(self):
        self.make(GroupHardware(batch=True),gpio_in=[(7,4),(7,6)])
        def seq(pins):return self.tool("gpio_sequence",{"node":7,"steps":[{"op":"read","pin":p} for p in pins]})
        self.assertTrue(seq([4,6])["isError"])
        for p in (4,6):self.tool("gpio_read",{"node":7,"pin":p})
        self.fake.values[6]=1
        self.assertEqual(seq([4,6])["structuredContent"]["reads"],[0,1])
        self.assertIn(("group",0,0x50),self.fake.calls)
        self.assertEqual(seq([6,4])["structuredContent"]["reads"],[1,0])
        self.assertEqual(seq([4,4])["structuredContent"]["reads"],[0,0])
        before=self.fake.calls.count(("group",0,0x50))
        self.assertTrue(seq([4,5,6])["isError"]);self.assertEqual(self.fake.calls.count(("group",0,0x50)),before)
    def test_uncertain_result_no_fallback(self):
        self.make(GroupHardware(batch=True),gpio_in=[(7,4),(7,6)])
        for p in (4,6):self.tool("gpio_read",{"node":7,"pin":p})
        args={"node":7,"steps":[{"op":"read","pin":4},{"op":"read","pin":6}]}
        with patch.object(self.fake,"group_read",return_value=1) as call:
            self.assertTrue(self.tool("gpio_sequence",args)["isError"])
            self.assertTrue(self.tool("gpio_sequence",args)["isError"]);call.assert_called_once()
        self.assertFalse(any(c[0]=="sequence" for c in self.fake.calls))
