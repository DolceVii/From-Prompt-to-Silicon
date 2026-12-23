import collections
import unittest
from unittest.mock import patch

from nlp_batch import BatchIO, BatchUncertain, Status, OPEN, DATA, COMMIT, QUERY, RESULT, READ, BYTES, frame, parse, compact
from nlp_io import IO, Op, Bus
from nlp_upload import crc16
from nlp_agent_io import execute, TOOLS
from examples.batch_lcd_clock import lcd_batches

class MockWire:
    """Mock gateway + target. The target's actual C++ logic is tested separately."""
    def __init__(self):
        self.lines=collections.deque();self.sent=[];self.received=[]
        self.next=100;self.ticket=None;self.header=None;self.fragments={}
        self.done=False;self.executions=0
        self.drop_data_once=None;self.drop_commit_once=False;self.drop_all_commit=False
        self.drop_return=None;self.output=b"";self.stale_once=False
    def flush(self):pass
    def readline(self):return self.lines.popleft() if self.lines else b""
    def result(self,seq,ticket,status,size=0,bitmap=0,error=0):
        self.response(RESULT,seq,ticket,bytes((status,size,bitmap,error&255)))
    def response(self,kind,seq,ticket,data):
        r=frame(kind,2,1,seq,ticket.to_bytes(4,"big")+data.ljust(4,b"\0"))
        self.received.append(r);self.lines.append(b"IO RX "+r.hex().encode()+b"\n")
    def write(self,line):
        assert line.startswith(b"IO RAW ")
        raw=bytes.fromhex(line[7:].decode());self.sent.append(raw)
        owner,target,kind,seq,payload=parse(raw);assert(owner,target)==(1,2)
        token=int.from_bytes(payload[:4],"big")
        self.lines.append(f"IO TX OK {seq}\n".encode())
        if kind==QUERY and not token:
            self.result(seq,self.next,Status.READY);return
        if kind==OPEN:
            if self.stale_once:
                self.stale_once=False;self.next+=1;self.result(seq,token,Status.STALE);return
            if token!=self.next:
                if token==self.ticket and self.header==payload[4:]:self.result(seq,token,Status.OPENED)
                else:self.result(seq,token,Status.STALE)
                return
            self.ticket=token;self.next=token+1;self.header=payload[4:];self.fragments={};self.done=False
            self.result(seq,token,Status.OPENED);return
        if kind==DATA:
            if self.drop_data_once==seq:
                self.drop_data_once=None;return
            self.fragments[seq]=payload[4:];return
        if kind==COMMIT:
            if self.drop_all_commit:
                self.done=True
                if self.executions==0:self.executions+=1
                return # model reset / cannot establish outcome
            size=self.header[0];bitmap=sum(1<<n for n in self.fragments);mask=(1<<((size+3)//4))-1
            if bitmap!=mask:
                self.result(seq,token,Status.MISSING,bitmap=bitmap);return
            payload_data=b"".join(self.fragments[i] for i in range((size+3)//4))[:size]
            assert int.from_bytes(payload[4:6],"big")==crc16(self.header+payload_data)
            if not self.done:self.done=True;self.executions+=1
            if self.drop_commit_once:self.drop_commit_once=False;return
            self.result(seq,token,Status.DONE,size=len(self.output))
            for slot in range((len(self.output)+3)//4):
                if slot!=self.drop_return:self.response(BYTES,slot,token,self.output[slot*4:slot*4+4])
            return
        if kind==QUERY:
            self.result(seq,token,Status.UNKNOWN if self.drop_all_commit else Status.DONE,size=len(self.output));return
        if kind==READ:
            self.response(BYTES,seq,token,self.output[seq*4:seq*4+4]);return
        raise AssertionError(kind)
    def kinds(self):return [parse(raw)[2] for raw in self.sent]

def fake_client(mock):
    io=BatchIO(mock,2,1);io._batch_supported=True;io.target_features=0x3ff # fixture supplies negotiated metadata
    return io

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.t=0
        def monotonic():
            self.t+=.01
            return self.t
        self.patch=patch('nlp_batch.time.monotonic',side_effect=monotonic);self.patch.start()
    def tearDown(self):self.patch.stop()

    def test_loss_resends_only_missing_fragment(self):
        wire=MockWire();wire.drop_data_once=1
        self.assertEqual(fake_client(wire).batch(2,b"0123456789ab",0x27,0),b"")
        self.assertEqual(wire.executions,1)
        slots=[parse(raw)[3] for raw in wire.sent if parse(raw)[2]==DATA]
        self.assertEqual(slots,[0,1,2,1])

    def test_lost_commit_ack_idempotent(self):
        wire=MockWire();wire.drop_commit_once=True
        fake_client(wire).batch(2,b"1234",0x27,0)
        self.assertEqual(wire.executions,1)
        self.assertEqual(wire.kinds().count(COMMIT),2)
        self.assertEqual(wire.kinds().count(OPEN),1)

    def test_unknown_commit_no_new_ticket(self):
        wire=MockWire();wire.drop_all_commit=True
        with self.assertRaises(BatchUncertain):fake_client(wire).batch(2,b"1234",0x27,0)
        self.assertEqual(wire.executions,1)
        self.assertEqual(wire.kinds().count(OPEN),1)

    def test_missing_result_only_reads_missing_slot(self):
        wire=MockWire();wire.output=bytes(range(14));wire.drop_return=2
        self.assertEqual(fake_client(wire).batch(6),wire.output)
        self.assertEqual([parse(f)[3] for f in wire.sent if parse(f)[2]==READ],[2])
        self.assertEqual(wire.executions,1)

    def test_stale_ticket_negotiates_before_any_effect(self):
        wire=MockWire();wire.stale_once=True
        fake_client(wire).batch(2,b"abcd",0x27,0)
        self.assertEqual(wire.kinds().count(OPEN),2)
        self.assertEqual(wire.executions,1)

    def test_binary_crc_and_compact_validation(self):
        raw=frame(QUERY,1,2,4,bytes(8))
        self.assertEqual(parse(raw)[:4],(1,2,QUERY,4))
        with self.assertRaises(ValueError):parse(raw[:-1]+bytes([raw[-1]^1]))
        self.assertEqual(compact([(Op.WRITE,3,0,1),(33,11,0,2),(Op.READ,3,0,0)]),bytes((0x23,0x71,11,2,0x43)))
        with self.assertRaises(ValueError):compact([(33,3,0,0)])
        with self.assertRaises(ValueError):compact([(Op.WRITE,3,0,1)]*33)
        with self.assertRaises(ValueError):compact([(32,0,8,0)])

    def test_lcd_one_char_exact_32_bytes(self):
        batches=lcd_batches(0,11,"3")
        self.assertEqual(len(batches),1)
        self.assertEqual(len(compact(batches[0])),32)
        self.assertTrue(all(len(compact(s))<=32 for s in lcd_batches(0,0,"ABCDEFG")))

    def test_resource_snapshot_and_discovery(self):
        wire=MockWire();io=fake_client(wire)
        supported=(1<<2)|(1<<3)|(1<<18)|(1<<19)
        wire.output=supported.to_bytes(4,"big")+bytes(4)+bytes([0,0x43]+[0]*7+[0x77])
        result=io.resources()
        self.assertEqual(result["maps"]["raw_claimed"],supported)
        self.assertEqual(result["pins"][2]["mode"],"OUTPUT")
        self.assertEqual(result["pins"][18]["mode"],"I2C")
        bits=bytearray(14);addr=0x27;bits[(addr-8)//8]|=1<<((addr-8)%8)
        wire.output=bytes(bits)
        self.assertEqual(io.scan_i2c_fast(),[0x27])

    def test_legacy_fallback_no_raw(self):
        wire=MockWire();io=fake_client(wire);io._batch_supported=False
        with patch.object(IO,"xfer",return_value=b"legacy") as old:
            self.assertEqual(io.xfer(Bus.I2C,b"x",0x27,1),b"legacy")
            old.assert_called_once()
        with patch.object(IO,"resources",return_value={"legacy":True}):
            self.assertEqual(io.resources(),{"legacy":True})
        self.assertFalse(wire.sent)

    def test_agent_schema_and_write_guard(self):
        self.assertTrue(any(x["name"]=="batch_resources" for x in TOOLS))
        with self.assertRaises(PermissionError):
            execute(None,"batch_i2c_scan",{"node":2,"bridge":1})

    def test_steady_state_frame_counts(self):
        wire=MockWire();io=fake_client(wire)
        io.batch(2,b"0123456789ab",0x27,0) # first negotiation
        wire.sent.clear();wire.received.clear()
        io.batch(2,b"0123456789ab",0x27,0)
        self.assertEqual(len(wire.sent)+len(wire.received),7) # 18 old request/ACK frames
        wire.sent.clear();wire.received.clear();wire.output=bytes(14)
        io.batch(6)
        self.assertEqual(len(wire.sent)+len(wire.received),8) # 34 old frames
        wire.sent.clear();wire.received.clear();wire.output=bytes(18)
        io.batch(8)
        self.assertEqual(len(wire.sent)+len(wire.received),9)


if __name__=="__main__":unittest.main()
