import sys,pathlib,unittest,struct
from unittest.mock import patch,Mock
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from node_health import Membership
from adaptive_link import auto_nodes,configure
from queue_diagnostics import parse_queue_diag
A=b'a'*11;B=b'b'*11;C=b'c'*11;X=b'x'*11
class TestMembership(unittest.TestCase):
    def test_missing_is_explicit_and_bounded_rediscovery(self):
        m=Membership(A,[B,C],scan_min=30,scan_max=120)
        found={A.hex():'application',B.hex():'application',C.hex():'boot',X.hex():'application'}
        self.assertEqual(m.baseline_members(found),(B,))
        m.qualified((B,),100)
        self.assertEqual(m.missing,(C,))
        self.assertFalse(m.rediscover_due(129))
        self.assertTrue(m.rediscover_due(130))
        m.qualified((B,),140)
        self.assertEqual(m.next_scan,200)
        m.qualified((B,),210)
        self.assertEqual(m.next_scan,330)
        m.qualified((B,C),340)
        self.assertFalse(m.missing)
        self.assertIsNone(m.next_scan)
    def test_metrics_and_isolated_failure(self):
        m=Membership(A,[B,C]);m.qualified((B,C),0)
        m.health[A].observe(True,True,2,1);m.health[B].observe(False,False,250,1);m.health[C].observe(False,True,43,1)
        self.assertIsNone(m.isolated_failure())
        m.health[B].observe(False,False,251,2)
        self.assertEqual(m.isolated_failure(),B)
        x=m.snapshot(3)
        self.assertEqual(x['node_metrics'][B.hex()]['lost'],2)
        self.assertEqual(x['node_metrics'][C.hex()]['recovered'],1)
        self.assertEqual(x['node_metrics'][C.hex()]['rtt_p50_ms'],43)
        m.qualified((B,C),4)
        self.assertEqual(m.health[B].lost,2)
        self.assertIsNone(m.isolated_failure())
    def test_unknown_node_not_admitted(self):
        m=Membership(A,[B]);self.assertEqual(m.baseline_members({B.hex():'application',C.hex():'application'}),(B,))
    def test_prior_expected_registry_not_silently_removed(self):
        l=Mock();l.discover.return_value={A.hex():'application',B.hex():'application'}
        self.assertEqual(auto_nodes(None,l,A,None,known=[A,B,C]),(A,[B,C]))
        self.assertEqual(auto_nodes(None,l,A,[B],known=[A,B,C]),(A,[B]))
    def test_queue_diag_parser(self):
        self.assertEqual(parse_queue_diag(struct.pack('<4H',3,2,1,7)),{'status':0,'queue_expired':3,'blocked_start':2,'rate_transition_drops':1,'lease_reverts':7})
        with self.assertRaises(ValueError):parse_queue_diag(b'')
    def test_per_member_qualification_report(self):
        serial=Mock();link=Mock();link.listen.return_value=iter([(0xa2,A,bytes([3]))]);report={}
        ok={'ok':12,'sent':12,'raw_losses':0};fail={'ok':11,'sent':12,'raw_losses':1}
        with patch('adaptive_link.send'),patch('adaptive_link.time.sleep'),patch('adaptive_link.check_with_retries',side_effect=[ok,ok,fail]):
            self.assertEqual(configure(serial,link,A,(B,C),48000,500000,found={u.hex():'application' for u in (A,B,C)},report=report),(True,False))
        self.assertEqual(report,{'local':True,'remote':{B:True,C:False}})
