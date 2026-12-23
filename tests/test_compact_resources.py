import unittest
import test_batch_host as base
import test_legacy_gateway_host as legacy
from nlp_batch import QUERY, OPEN, COMMIT, DATA, READ, BYTES, Status, parse, BatchUncertain

SUPPORT=0xFDEFC
class ResourceWire(legacy.LegacyGatewayWire):
    slots_resource=(0,0,0)
    def write(self,line):
        raw=bytes.fromhex(line[7:].decode());_,_,kind,seq,payload=parse(raw)
        if kind!=QUERY or payload[4:]!=bytes((1,10,0,0)):
            return super().write(line)
        self.sent.append(raw); ticket=int.from_bytes(payload[:4],"big")
        self.lines.append(f"IO TX OK {seq}\n".encode())
        if ticket!=self.ticket:
            self.ticket=ticket; self.next=ticket+1; self.done=True; self.executions+=1
        if self.drop_commit_once:self.drop_commit_once=False;return
        if self.slots_resource is not None:
            self.result(seq,ticket,Status.SPARSE,*self.slots_resource);return
        self.result(seq,ticket,Status.DONE,size=len(self.output))
        for slot in range((len(self.output)+3)//4):
            if slot!=self.drop_return:self.response(BYTES,slot,ticket,self.output[slot*4:slot*4+4])

def expected(modes):
    return SUPPORT.to_bytes(4,"big")+bytes(4)+bytes(modes.get(p,0)|(modes.get(p+1,0)<<4) for p in range(0,20,2))

class CompactResourcesTests(unittest.TestCase):
    setUp=base.BatchTests.setUp;tearDown=base.BatchTests.tearDown
    def test_uniform_blank_i2c_parallel_spi(self):
        for pins,mode in [([],0),([18,19],7),([3,5,6,7,11,12],3),([10,11,12,13],8)]:
            wire=ResourceWire(); packed=sum(1<<p for p in pins)|(mode<<20)
            wire.slots_resource=tuple(packed.to_bytes(3,"little")); io=legacy.negotiated(wire,0x3FF,0x7FFF);io._next_ticket=wire.next
            self.assertEqual(io.batch(8),expected(dict.fromkeys(pins,mode)))
            self.assertEqual(wire.kinds(),[QUERY]);self.assertEqual(len(wire.sent)+len(wire.received),2)
    def test_mixed_and_repair(self):
        wire=ResourceWire();wire.slots_resource=None;wire.output=expected({3:1,5:3,18:7,19:7})[8:]
        io=legacy.negotiated(wire,0x3FF,0x7FFF);io._next_ticket=wire.next
        self.assertEqual(io.batch(8),expected({3:1,5:3,18:7,19:7}));self.assertEqual(len(wire.sent)+len(wire.received),5)
        wire.drop_return=1;wire.sent.clear();self.assertEqual(io.batch(8),expected({3:1,5:3,18:7,19:7}));self.assertEqual(wire.kinds(),[QUERY,READ])
    def test_older_target(self):
        wire=legacy.LegacyGatewayWire();wire.output=expected({18:7});io=legacy.negotiated(wire,0x3FF,0x3FFF);io._next_ticket=wire.next
        self.assertFalse(io._compact_resources_supported); self.assertEqual(io.batch(8),wire.output);self.assertEqual(parse(wire.sent[0])[4][5],8)
    def test_full_fallback(self):
        wire=ResourceWire();wire.slots_resource=None;wire.output=expected({3:3});wire.output=wire.output[:4]+(4).to_bytes(4,'big')+wire.output[8:]
        io=legacy.negotiated(wire,0x3FF,0x7FFF);io._next_ticket=wire.next
        self.assertEqual(io.batch(8),wire.output)
    def test_malformed_bitmap_and_mixed_modes(self):
        for packed in [(1<<0)|(3<<20), (1<<8)|(3<<20),(1<<13)|(3<<20),(1<<3)|(15<<20),1<<3,3<<20]:
            wire=ResourceWire();wire.slots_resource=tuple(packed.to_bytes(3,"little"));io=legacy.negotiated(wire,0x3FF,0x7FFF);io._next_ticket=wire.next
            with self.assertRaises(BatchUncertain):io.batch(8)
        for output in [bytes([0x03])+bytes(9),bytes([0xF0])+bytes(9)]:
            wire=ResourceWire();wire.slots_resource=None;wire.output=output;io=legacy.negotiated(wire,0x3FF,0x7FFF);io._next_ticket=wire.next
            with self.assertRaises(BatchUncertain):io.batch(8)
    def test_replay_exact(self):
        wire=ResourceWire();wire.drop_commit_once=True;io=legacy.negotiated(wire,0x3FF,0x7FFF);io._next_ticket=wire.next
        self.assertEqual(io.batch(8),expected({}));self.assertEqual(wire.sent[0],wire.sent[1]);self.assertEqual(wire.executions,1)

if __name__=='__main__':unittest.main()
