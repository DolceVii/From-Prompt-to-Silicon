import unittest
from nlp_read_pipeline import ReadPipeline,PipelineTransportUncertain
from nlp_batch import QUERY,READ,parse,COMPACT_SUPPORTED_PINS
from virtual_pipeline_wire import VirtualWire

class PipelineTests(unittest.TestCase):
    def setup_pipe(self,wire=None,window=2):
        w=wire or VirtualWire();p=ReadPipeline(w,1,w.nodes,window=window,timeout=.25,io_factory=w.io,clock=w.clock)
        return w,p
    def test_two_node_uniform_and_steady_speed(self):
        w,p=self.setup_pipe();r=p.read();self.assertEqual([x['status'] for x in r['nodes']],['ok','ok']);self.assertEqual(w.execs,{2:1,3:1});self.assertEqual(r['stats']['commands_sent'],4)
        w.requests.clear();r=p.read();self.assertEqual(r['stats']['commands_sent'],2);self.assertEqual(w.max_admitted,2)
        self.assertEqual(r['nodes'][0]['maps']['raw_claimed'],1<<4);self.assertEqual(r['nodes'][1]['maps']['raw_claimed'],1<<5)
        self.assertNotEqual(r['nodes'][0]['snapshot_hex'],r['nodes'][1]['snapshot_hex'])
        self.assertEqual([parse(x)[4][4:] for x in w.requests],[bytes((1,10,0,0))]*2)
    def test_result_before_other_target_tx_ack_and_partial_lines(self):
        w,p=self.setup_pipe();w.force_early_result=True;w.partial=True;p.read();w.trace.clear();r=p.read()
        self.assertTrue(all(x['status']=='ok' for x in r['nodes']))
        self.assertLess(next(i for i,e in enumerate(w.trace) if e[0]=='rx' and e[1]==2),next(i for i,e in enumerate(w.trace) if e[0]=='tx' and e[1]==3))
    def test_crc_source_destination_seq_ticket_demux(self):
        w,p=self.setup_pipe();p.read();w.bad_crc=w.wrong_destination=w.wrong_seq=w.wrong_ticket=w.extra_ack=w.wrong_source=True;r=p.read()
        self.assertTrue(all(x['status']=='ok' for x in r['nodes']));self.assertGreaterEqual(r['stats']['ignored'],3);self.assertEqual(r['stats']['invalid_crc_or_frame'],1)
    def test_old_target_negotiation_no_extension(self):
        w,p=self.setup_pipe();w.features[3]=0x3fff;r=p.read();self.assertEqual(r['nodes'][1]['status'],'unsupported');self.assertTrue(all(parse(x)[1]==2 for x in w.requests))
    def test_old_gateway_no_batch_never_sends(self):
        w,p=self.setup_pipe();w.features[1]=0x1ff
        with self.assertRaises(ValueError):p.read()
        self.assertEqual(w.requests,[])
    def test_explicit_stale_new_ticket_only(self):
        w,p=self.setup_pipe();p.read();w.stale.add(2);w.requests.clear();r=p.read()
        self.assertTrue(all(x['status']=='ok' for x in r['nodes']));self.assertEqual(r['stats']['explicit_stale_reissues'],1)
        targets=[parse(x) for x in w.requests if parse(x)[1]==2];self.assertEqual([t[4][4:] for t in targets],[bytes((1,10,0,0)),bytes(4),bytes((1,10,0,0))]);self.assertNotEqual(targets[0][4][:4],targets[-1][4][:4])
    def test_lost_result_exact_duplicate_after_confirmed_tx(self):
        w,p=self.setup_pipe();p.read();w.drop_result.add(2);w.requests.clear();r=p.read();self.assertTrue(all(x['status']=='ok' for x in r['nodes']));self.assertEqual(r['stats']['exact_retries'],1);self.assertEqual(w.execs[2],2)
        sent=[x for x in w.requests if parse(x)[1]==2];self.assertEqual(len(sent),2);self.assertEqual(sent[0],sent[1])
    def test_missing_admission_or_tx_poison_no_retry(self):
        for attr in ('drop_admission','drop_ack'):
            w,p=self.setup_pipe();p.read();getattr(w,attr).add(2);w.requests.clear();r=p.read()
            self.assertTrue(r['transport_uncertain']);self.assertEqual(r['stats']['exact_retries'],0);self.assertEqual(len([x for x in w.requests if parse(x)[1]==2]),1)
            if attr=='drop_admission':self.assertEqual(len(w.requests),1)
            with self.assertRaises(PipelineTransportUncertain):p.read()
    def test_queue_rejection_untagged_stops(self):
        w,p=self.setup_pipe();p.read();w.fail_queue=True;w.requests.clear();r=p.read();self.assertTrue(r['transport_uncertain']);self.assertEqual(len(w.requests),1)
    def test_mixed_named_fallback_and_repair_same_ticket(self):
        w,p=self.setup_pipe();p.read();modes=bytearray(10);modes[1]=0x31
        full=COMPACT_SUPPORTED_PINS.to_bytes(4,'big')+(1<<4).to_bytes(4,'big')+bytes(modes)
        w.dense[2]=bytes(modes);w.dense[3]=full;w.drop_slot={(2,1),(3,4)};w.requests.clear();r=p.read()
        self.assertTrue(all(x['status']=='ok' for x in r['nodes']));self.assertEqual([x['encoding'] for x in r['nodes']],['mixed','full']);self.assertEqual(r['nodes'][1]['snapshot_hex'],full.hex());self.assertEqual(r['nodes'][0]['modes'][3],3)
        self.assertEqual(w.execs,{2:2,3:2});self.assertEqual([parse(x)[2] for x in w.requests[:2]],[QUERY,QUERY]);self.assertIn(READ,[parse(x)[2] for x in w.requests]);
        tickets={parse(x)[1]:parse(x)[4][:4] for x in w.requests[:2]}
        self.assertTrue(all(parse(x)[4][:4]==tickets[parse(x)[1]] for x in w.requests if parse(x)[2]==READ))
    def test_malformed_uniform_and_mode_no_false_free(self):
        for mode,mask in ((0,1<<4),(3,0),(15,1<<4),(3,1<<8),(3,1<<13)):
            w,p=self.setup_pipe();w.uniform[2]=(mode,mask);r=p.read();self.assertEqual(r['nodes'][0]['status'],'read_failed');self.assertTrue(r['nodes'][0]['resource_state_unknown']);self.assertNotIn('maps',r['nodes'][0]);self.assertEqual(r['nodes'][1]['status'],'ok')
    def test_sequence_wrap_after_confirmed_tx_and_distinct_ticket(self):
        w,p=self.setup_pipe();p.read()
        for i in range(140):self.assertTrue(all(x['status']=='ok' for x in p.read()['nodes']))
        self.assertEqual(w.execs,{2:141,3:141});self.assertFalse(p.broken)
    def test_equal_tickets_across_nodes_are_not_confused(self):
        w,p=self.setup_pipe();w.tokens[2]=w.tokens[3]=0x12345678;w.force_early_result=True
        r=p.read();self.assertEqual(r['nodes'][0]['maps']['raw_claimed'],1<<4);self.assertEqual(r['nodes'][1]['maps']['raw_claimed'],1<<5)
    def test_second_target_result_lost_twice_blocks_only_that_target(self):
        w,p=self.setup_pipe();p.read();w.drop_all_result.add(2);w.requests.clear();r=p.read()
        self.assertFalse(r['transport_uncertain']);self.assertEqual(r['nodes'][0]['status'],'read_uncertain');self.assertEqual(r['nodes'][1]['status'],'ok')
        sent=[x for x in w.requests if parse(x)[1]==2];self.assertEqual(len(sent),2);self.assertEqual(sent[0],sent[1]);self.assertEqual(w.execs[2],2)
        w.requests.clear();r=p.read();self.assertEqual(r['nodes'][0]['status'],'blocked');self.assertEqual(r['nodes'][1]['status'],'ok');self.assertTrue(all(parse(x)[1]==3 for x in w.requests))
    def test_stale_revalidate_downgraded_target_never_sends_new_extension(self):
        w,p=self.setup_pipe();p.read();w.stale.add(2);w.downgrade_on_stale.add(2);w.requests.clear();r=p.read()
        self.assertEqual(r['nodes'][0]['status'],'unsupported');self.assertEqual(r['nodes'][1]['status'],'ok');self.assertEqual(len([x for x in w.requests if parse(x)[1]==2]),1)
    def test_bad_dense_modes_fail_closed(self):
        w,p=self.setup_pipe();w.dense[2]=bytes([0x03])+bytes(9);r=p.read();self.assertEqual(r['nodes'][0]['status'],'read_uncertain');self.assertNotIn('maps',r['nodes'][0]);self.assertEqual(r['nodes'][1]['status'],'ok')
    def test_virtual_window_comparison(self):
        elapsed=[]
        for window in (1,2):
            w,p=self.setup_pipe(window=window);p.read();results=[p.read() for _ in range(64)];self.assertTrue(all(not r['transport_uncertain'] for r in results));elapsed.append(sum(r['elapsed_s'] for r in results)/len(results))
        self.assertLess(elapsed[1],elapsed[0]);print('Virtual model mean seconds per two nodes: seq=%.4f window2=%.4f'%(elapsed[0],elapsed[1]))

if __name__=='__main__':unittest.main()
