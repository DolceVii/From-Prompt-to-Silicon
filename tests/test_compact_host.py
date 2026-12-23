import unittest
from unittest.mock import patch
from collections import deque
from nlp_compact_usb import *
from nlp_batch import BatchIO
from nlp_io import IO,Op
from nlp_agent import Agent

class Clock:
    def __init__(self):self.t=0.
    def __call__(self):self.t+=.005;return self.t

class Gateway:
    def __init__(self,bridge,*,answer_raw=True):
        self.bridge=bridge;self.rx=bytearray();self.sent=[];self.ticket=100;self.answer_raw=answer_raw;self.closed=False;self.executions=0
    @property
    def in_waiting(self):return len(self.rx)
    def read(self,n):
        n=min(n,7,len(self.rx));out=bytes(self.rx[:n]);del self.rx[:n];return out
    def flush(self):pass
    def close(self):self.closed=True
    def push(self,raw):self.rx.extend(SYNC+raw)
    def ack(self,raw,status=0,*,wrong=False):
        src,dst,k,seq,p=parse(raw)
        field=bytes((k,status))+dst.to_bytes(2,"big")+raw[-2:]+bytes(2)
        if wrong:field=field[:4]+bytes((field[4]^1,field[5]))+field[6:]
        self.push(wire(ACK,self.bridge,0,seq,field))
    def write(self,data):
        assert data[:2]==SYNC and len(data)==19
        raw=data[2:];src,dst,k,seq,p=parse(raw);self.sent.append(raw)
        if k==HELLO:
            assert src==dst==0 and p==bytes(8)
            self.push(wire(IDENTITY,self.bridge,0,seq,self.bridge.to_bytes(8,"big")))
            self.push(wire(INFO,self.bridge,0,seq,(0xfffff).to_bytes(4,"big")+(0x900).to_bytes(2,"big")+bytes((2,8))))
            return len(data)
        assert src==self.bridge
        if k in (50,51):
            assert dst in (1,2,3) and int.from_bytes(p[:4],"big")==0x61e8fcb1
            op,a,b,c=p[4:]
            if k==50:v=0xfdefc
            elif op==Op.MAP:v={0:0xfdefc,1:0,2:0,4:0x900,5:0xfdefc,6:0xfffff,7:0x921,8:0x11234}.get(a,0)
            else:v=c
            self.push(wire(53,dst,self.bridge,seq,p[:4]+v.to_bytes(4,"big")))
        elif k in IB_REQUESTS:
            if not self.answer_raw:return len(data)
            self.ack(raw,1)
            ticket=int.from_bytes(p[:4],"big")
            if not ticket:result=self.ticket.to_bytes(4,"big")+bytes((0,0,0,0))
            else:
                assert ticket==self.ticket;self.ticket+=1;self.executions+=1
                marker,op,a,b=p[4:];assert marker==1
                if op==11:fields=(9,a|(b<<5),0,1)
                elif op==12:fields=(9,a,b,b&0xaa)
                else:raise AssertionError(op)
                result=ticket.to_bytes(4,"big")+bytes(fields)
            self.push(wire(73,dst,self.bridge,seq,result));self.ack(raw)
        elif k in FW_REQUESTS:
            self.ack(raw);self.push(wire(38,dst,self.bridge,seq,bytes((k,0,0,0,0,0,0,0))))
        elif k in (1,67):
            self.ack(raw,1)
            targets=[x for x in (1,2,3) if x!=self.bridge] if k==1 else [dst]
            for i in targets:
                self.push(wire(21,i,i,1,i.to_bytes(8,"big")))
                key=fnv("IO").to_bytes(4,"big")
                chunks=[b"IO\0\0",bytes(4),bytes(4),bytes(4),b"RAW\0",bytes((8,0,2,3))]
                for j,chunk in enumerate(chunks):self.push(wire(56+j,i,self.bridge,seq,key+chunk))
                self.push(wire(68,i,self.bridge,seq,bytes(4)+bytes((1,0,2,8))))
        elif k==CONTROL:
            self.push(wire(CONTROL_RESULT,self.bridge,0,seq,bytes((p[0],1 if p[0]==1 else 0))+bytes(6)))
        else:raise AssertionError(k)
        return len(data)

class Tests(unittest.TestCase):
    def make(self,id=1,answer_raw=True):
        raw=Gateway(id,answer_raw=answer_raw);clk=Clock();link=CompactLink(raw,now=clk)
        ident=link.establish(timeout=2,expected_gateway=id);self.assertEqual(ident.node,id)
        return raw,link
    def test_all_gateway_typed_io_and_batch(self):
        for bridge in (1,2,3):
            raw,link=self.make(bridge);target=bridge%3+1
            io=IO(link,target);self.assertEqual(io.maps(),{"free":0xfdefc,"raw_claimed":0,"named_claimed":0})
            self.assertEqual(io.version(),0x900)
            batch=BatchIO(link,target,bridge)
            self.assertTrue(batch.supports_group());self.assertEqual(batch.scalar_read(4),1);self.assertEqual(batch.group_read(0,0xfc),0xa8)
            self.assertEqual(raw.executions,2)
            self.assertTrue(all(parse(x)[0]==bridge for x in raw.sent[1:]))
    def test_discovery_identity_and_descriptors(self):
        for bridge in (1,2,3):
            raw,link=self.make(bridge)
            with patch("nlp_client.time.monotonic",side_effect=Clock()):
                result=Agent(connection=link).discover(seconds=3)
            self.assertEqual(result["bridge"],bridge);self.assertEqual([x["node"] for x in result["nodes"]],[1,2,3])
            self.assertFalse(result["warnings"]);self.assertTrue(all(x["capabilities"][0]["driver"]=="IO_RAW" for x in result["nodes"]))
    def test_raw_ota_frames_opaque_and_actual_ack(self):
        raw,link=self.make(3);f=wire(30,3,2,65,bytes.fromhex("0102030405060708"))
        link.write(b"FW RAW "+f.hex().upper().encode()+b"\n")
        lines=[]
        for _ in range(50):
            line=link.readline()
            if line:lines.append(line)
        self.assertIn(b"FW TX OK 65\n",lines);self.assertTrue(any(x.startswith(b"FW RX ") for x in lines));self.assertEqual(raw.sent[-1],f)
        n=len(raw.sent)
        with self.assertRaises(ValueError):link.write(b"FW RAW "+wire(30,3,3,1).hex().encode()+b"\n")
        with self.assertRaises(ValueError):link.write(b"FW RAW "+wire(30,1,2,1).hex().encode()+b"\n")
        self.assertEqual(len(raw.sent),n)
    def test_ack_exact_and_uncertain_no_reuse(self):
        raw,link=self.make(1,False);f=wire(72,1,2,7)
        link.write(b"IO RAW "+f.hex().encode()+b"\n")
        raw.ack(f,wrong=True)
        for _ in range(30):self.assertEqual(link.readline(),b"")
        with self.assertRaises(RuntimeError):link.write(b"IO RAW "+wire(72,1,2,7,b"\x00"*7+b"\x01").hex().encode()+b"\n")
        raw.ack(f)
        lines=[link.readline() for _ in range(30)]
        self.assertIn(b"IO TX OK 7\n",lines)
    def test_legacy_fails_closed(self):
        class Legacy:
            def __init__(self):self.sent=[];self.rx=bytearray(b"NLP-BUS v0.9 NODE 2 UID 0000000000000002\n")
            @property
            def in_waiting(self):return len(self.rx)
            def read(self,n):out=bytes(self.rx[:n]);del self.rx[:n];return out
            def write(self,d):self.sent.append(d)
            def flush(self):pass
        raw=Legacy();link=CompactLink(raw,now=Clock())
        with self.assertRaises(CompactUnavailable):link.establish(timeout=.2)
        with self.assertRaises(CompactUnavailable):link.write(b"SET 2 IO 1\n")
        self.assertEqual(len(raw.sent),1);self.assertEqual(parse(raw.sent[0][2:])[2],HELLO)
    def test_parser_resync_partial_bad(self):
        f=wire(73,1,2,5);broken=bytearray(SYNC+f);broken[4]^=1
        d=StreamDecoder();self.assertEqual(d.feed(b"junk"+bytes(broken)+SYNC[:1]),[])
        self.assertEqual(d.feed(SYNC[1:]+f[:5]),[])
        self.assertEqual(d.feed(f[5:]),[f])
    def test_operator_control_guard(self):
        raw,link=self.make(1);n=len(raw.sent)
        with self.assertRaises(PermissionError):link.operator_control(2,3)
        self.assertEqual(len(raw.sent),n)
        link.write(b"FIRMWARE INFO\n")
        self.assertIn(b"BOOTLOADER PRESENT\n",[link.readline() for _ in range(20)])

    def test_gateway_mismatch_and_explicit_legacy(self):
        raw=Gateway(2);link=CompactLink(raw,now=Clock())
        with self.assertRaises(CompactUnavailable):link.establish(timeout=2,expected_gateway=1)
        self.assertEqual(len(raw.sent),1)
        with self.assertRaises(CompactUnavailable):link.write(b"SET 2 IO 1\n")
        dummy=object()
        class Verified:
            def __init__(self,connection):self.connection=connection
            def discover(self):return {"bridge":3,"nodes":[{"node":3}],"warnings":[]}
        with patch("nlp_agent.Agent",Verified):
            port,bridge=select_transport(dummy,"legacy",expected_gateway=3)
            self.assertIs(port,dummy);self.assertEqual(bridge,3)
            with self.assertRaises(CompactUnavailable):select_transport(dummy,"legacy",expected_gateway=2)
        with self.assertRaises(ValueError):select_transport(dummy,"auto")

    def test_readonly_handshake_retries_until_joined(self):
        class Joining(Gateway):
            def write(self,data):
                if not self.sent:
                    self.sent.append(data[2:]);return len(data)
                return super().write(data)
        raw=Joining(2);link=CompactLink(raw,now=Clock());self.assertEqual(link.establish(timeout=2).node,2)
        self.assertGreaterEqual(len(raw.sent),2)
        self.assertTrue(all(x==raw.sent[0] and parse(x)[2]==HELLO for x in raw.sent))
