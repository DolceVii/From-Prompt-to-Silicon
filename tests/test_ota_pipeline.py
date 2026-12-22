"""No hardware/COM: gateway queue, target page buffer and delivery faults."""
import collections
import pathlib
import struct
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock
import zlib

import nlp_upload as u
from nlp_ota_pipeline import PipelineTransport, PipelineUncertain


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def add(self, seconds): self.t += seconds


class MockGateway:
    """Models one parsed USB line (42B), FIFO and OTA target, not physical pulses."""
    def __init__(self, clock, key=b"test fixture key", uid=b"testuid!", *, loss_slots=(),
                 missing_tx=False, drop_queued=False, queue_full=False, drop_reply=False,
                 collision_retries=0, short_write=False, force_crc_match=False, stale_tx=False, gateway_reset=False, wrong_counter=False):
        self.clock=clock; self.key=key; self.uid=uid
        self.loss_slots=set(loss_slots); self.missing_tx=missing_tx; self.drop_queued=drop_queued
        self.queue_full=queue_full; self.drop_reply=drop_reply; self.collision_retries=collision_retries
        self.short_write=short_write; self.force_crc_match=force_crc_match
        self.stale_tx=stale_tx;self.gateway_reset=gateway_reset;self.wrong_counter=wrong_counter
        self.q=collections.deque(); self.lines=collections.deque(); self.admission_needed=False
        self.high_water=0; self.frames=[]; self.dropped=[]; self.burst_count=collections.Counter();
        self.control_count=collections.Counter(); self.page=0; self.uploaded={}; self.bitmap=0
        self.buffer=bytearray(b"\xff"*128);self.manifest_halves={};self.page_halves={}
        self.authorized=False;self.finished=False;self.commit_count=0;self.size=0;self.counter=0

    def write(self, data):
        assert len(data)==42, (len(data),data[:7])
        assert not self.admission_needed, "Blind USB write could overflow 63B RX ring"
        raw=bytes.fromhex(data[7:].decode().strip());assert u.valid(raw)
        self.clock.add(.004) # model 42 bytes at 115200 baud + parser overhead
        if self.short_write:return len(data)-1
        if self.gateway_reset and raw[3]==u.BURST:
            self.lines.append((b"NLP-BUS v0.8 rebooted\n",False));return len(data)
        if self.stale_tx and raw[3]==u.BURST:
            self.lines.append((f"FW TX OK {(raw[6]-20)&255}\n".encode(),False));return len(data)
        self.admission_needed=True
        if self.queue_full and raw[3]==u.BURST:
            self.lines.append((b"QUEUE FULL\n",True));return len(data)
        if len(self.q)>=8:
            self.lines.append((b"QUEUE FULL\n",True));return len(data)
        self.q.append(raw);self.high_water=max(self.high_water,len(self.q))
        if not (self.drop_queued and raw[3]==u.BURST):self.lines.append((b"FW QUEUED\n",True))
        return len(data)

    def _reply(self, raw, status=0, value=0):
        if self.drop_reply and raw[3]==u.QUERY:
            self.drop_reply=False;return
        r=u.packet(u.ACK if status==0 else u.ERROR,int.from_bytes(raw[4:6],"big"),int.from_bytes(raw[:2],"big"),raw[6],(raw[3]<<8)|status,(self.page+1 if self.wrong_counter and raw[3]==u.QUERY and int.from_bytes(raw[7:9],"big")<0xFFFE else self.page),value.to_bytes(4,"big"))
        self.lines.append((b"FW RX "+r.hex().upper().encode()+b"\n",False))

    def _target(self, raw):
        kind=raw[3];arg=int.from_bytes(raw[7:9],"big");aux=int.from_bytes(raw[9:11],"big");value=raw[11:15]
        if kind==u.BURST:
            page,offset=divmod(arg,128);slot=offset//6
            assert self.authorized and page==self.page and offset%6==0
            self.burst_count[page,slot]+=1
            if (page,slot) in self.loss_slots:
                self.loss_slots.remove((page,slot)); self.dropped.append((page,slot));return
            self.buffer[offset:min(offset+6,128)]=raw[9:15][:min(6,128-offset)];self.bitmap|=1<<slot;return
        self.control_count[kind]+=1
        if kind==u.ENTER:self._reply(raw);return
        if kind==u.QUERY and arg>=0xFFFE:self._reply(raw);return
        if kind==u.BEGIN:
            self.size=arg;self.counter=aux;self.crc=int.from_bytes(value,"big");self._reply(raw);return
        if kind in (u.AUTH_LO,u.AUTH_HI):
            self.manifest_halves[kind]=value
            if len(self.manifest_halves)==2:
                manifest=self.uid+struct.pack(">HHI",self.counter,self.size,self.crc)
                self.authorized=self.manifest_halves[u.AUTH_LO]+self.manifest_halves[u.AUTH_HI]==u.nlp_mac(self.key,manifest)
                assert self.authorized
            self._reply(raw);return
        assert self.authorized
        if kind==u.QUERY:
            assert arg&0x7FFF==self.page
            if arg&0x8000:
                self.bitmap=0;self.buffer[:]=b"\xff"*128
                if self.force_crc_match:
                    self.bitmap=u.BURST_MASK
                    self.force_crc_match=False
            self._reply(raw,value=self.bitmap);return
        if kind in (u.PAGE_LO,u.PAGE_HI):
            assert self.bitmap==u.BURST_MASK and arg==self.page
            self.page_halves[kind]=value
            if len(self.page_halves)==2:
                tag=self.page_halves[u.PAGE_LO]+self.page_halves[u.PAGE_HI]
                expected=u.nlp_mac(self.key,self.uid+struct.pack(">HH",self.counter,self.page)+self.buffer)
                if tag!=expected:
                    self.bitmap=0;self.page_halves={};self.buffer[:]=b"\xff"*128;self._reply(raw,status=3);return
                self.uploaded[self.page]=bytes(self.buffer);self.commit_count+=1;self.page+=1
                self.bitmap=0;self.page_halves={};self.buffer[:]=b"\xff"*128
            self._reply(raw);return
        if kind==u.FINISH:
            img=b"".join(self.uploaded[p] for p in range(self.page))[:self.size]
            assert zlib.crc32(img)&0xffffffff==self.crc
            self.finished=True;self._reply(raw);return
        raise AssertionError(f"unexpected kind {kind}")

    def readline(self):
        if self.lines:
            b,admitted=self.lines.popleft();self.clock.add(.001)
            if admitted:self.admission_needed=False
            return b
        if self.q:
            raw=self.q.popleft();kind=raw[3];self.clock.add(.0255)
            if self.collision_retries:
                # Retry arbitration at gateway without claiming a successful TX.
                self.clock.add(.0255+.012);self.collision_retries-=1
            self.frames.append(raw)
            if self.missing_tx and kind==u.BURST:
                self._target(raw);self.clock.add(.001);return b""
            self._target(raw)
            if self.admission_needed:self.admission_needed=False # exact TX OK proof if QUEUED missing
            return f"FW TX OK {raw[6]}\n".encode()
        self.clock.add(.05);return b""


class PipelineTests(unittest.TestCase):
    def upload(self, gateway, *, differential=False, window=4):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td);key=p/'test.key';key.write_bytes(gateway.key)
            image=bytes(range(256));hexfile=p/'app.hex';hexfile.write_text('\n'.join(u.hex_record(i,0,image[i:i+16]) for i in range(0,len(image),16))+'\n'+u.hex_record(0,1)+'\n')
            args=SimpleNamespace(hex=str(hexfile),key=str(key),uid=gateway.uid.hex(),counter=7,bridge=1,target=2,
                                 fast=True,differential=differential,dry_run=False,serial_port=gateway,
                                 pipeline_window=window,progress=lambda _:None)
            factory=lambda port,window:PipelineTransport(port,window,monotonic=gateway.clock,tx_timeout=.4,reply_timeout=.3)
            with mock.patch.object(u,'PipelineTransport',side_effect=factory),mock.patch.object(u.time,'sleep',side_effect=gateway.clock.add):
                u.upload(args)
            return image

    def test_delivery_bitmap_repair_and_arbitration(self):
        g=MockGateway(Clock(),loss_slots={(0,3),(1,21)},collision_retries=4)
        image=self.upload(g)
        self.assertTrue(g.finished);self.assertEqual(g.commit_count,2);self.assertEqual(b''.join(g.uploaded.values()),image)
        self.assertEqual(g.burst_count[0,3],2);self.assertEqual(g.burst_count[1,21],2)
        self.assertEqual(sum(g.burst_count.values()),46);self.assertLessEqual(g.high_water,4);self.assertGreater(g.high_water,1)

    def test_missing_tx_ack_aborts_before_page_commit(self):
        g=MockGateway(Clock(),missing_tx=True)
        with self.assertRaises(PipelineUncertain):self.upload(g)
        self.assertEqual(g.commit_count,0);self.assertFalse(g.finished)

    def test_queue_full_is_uncertain_not_retried(self):
        g=MockGateway(Clock(),queue_full=True)
        with self.assertRaises(PipelineUncertain):self.upload(g)
        self.assertEqual(g.commit_count,0);self.assertFalse(g.finished)

    def test_lost_admission_exact_tx_proof(self):
        g=MockGateway(Clock(),drop_queued=True)
        self.upload(g);self.assertTrue(g.finished);self.assertEqual(g.commit_count,2)

    def test_target_ack_retry_after_gateway_tx(self):
        g=MockGateway(Clock(),drop_reply=True)
        self.upload(g);self.assertTrue(g.finished);self.assertGreater(g.control_count[u.QUERY],5)

    def test_fake_crc_match_needs_mac_and_full_repair(self):
        g=MockGateway(Clock(),force_crc_match=True)
        image=self.upload(g,differential=True)
        self.assertEqual(b''.join(g.uploaded.values()),image);self.assertEqual(g.commit_count,2)
        self.assertEqual(sum(g.burst_count.values()),44)

    def test_short_serial_write_abort(self):
        g=MockGateway(Clock(),short_write=True)
        with self.assertRaises(PipelineUncertain):self.upload(g)
        self.assertFalse(g.finished);self.assertEqual(g.commit_count,0)

    def test_stale_tx_or_gateway_reset_never_commit(self):
        for fault in ('stale_tx','gateway_reset'):
            with self.subTest(fault=fault):
                g=MockGateway(Clock(),**{fault:True})
                with self.assertRaises(PipelineUncertain):self.upload(g)
                self.assertEqual(g.commit_count,0)
    def test_wrong_expected_page_rejected_before_burst(self):
        g=MockGateway(Clock(),wrong_counter=True)
        with self.assertRaisesRegex(RuntimeError,'Unexpected page counter'):self.upload(g)
        self.assertEqual(g.commit_count,0);self.assertEqual(sum(g.burst_count.values()),0)
    def test_in_window_wrap(self):
        clock=Clock();g=MockGateway(clock);g.authorized=True
        t=PipelineTransport(g,4,monotonic=clock)
        raws=[u.packet(u.BURST,1,2,seq,i*6,0,b'\0'*4) for i,seq in enumerate((254,255,0,1,2))]
        t.send_bursts(raws);self.assertEqual(t.pending,set());self.assertEqual(t.peak_pending,4)


if __name__=='__main__':unittest.main()
