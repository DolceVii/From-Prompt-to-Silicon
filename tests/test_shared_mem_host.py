import pathlib,sys,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import nlp_shared_mem as m
class HostSharedMemTests(unittest.TestCase):
    def call(self):
        with patch.object(m.secrets,'randbits',return_value=99):return m.start_copy(None,None,b'A'*11,b'B'*11,3,0,1,7,9)
    @staticmethod
    def st(ticket,state=2,status=0,operation=None):return {'ticket':ticket,'state':state,'status':status,'operation_id':(99 if ticket in (2,0) else 42) if operation is None else operation}
    def test_normal(self):
        with patch.object(m,'job_status',return_value=self.st(1)),patch.object(m,'job_request',return_value=self.st(2,1)):
            self.assertFalse(self.call()['ack_reconciled'])
    def test_lost_accepted(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(2)]),patch.object(m,'job_request',side_effect=TimeoutError()) as send:
            self.assertTrue(self.call()['ack_reconciled']);self.assertEqual(send.call_count,1)
    def test_lost_not_accepted(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(1)]),patch.object(m,'job_request',side_effect=[TimeoutError(),self.st(2,1)]) as send:
            self.assertEqual(self.call()['start_attempts'],2);self.assertEqual(send.call_count,2)
    def test_ambiguous_never_replay(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(8)]),patch.object(m,'job_request',side_effect=TimeoutError()) as send:
            with self.assertRaises(RuntimeError):self.call()
            self.assertEqual(send.call_count,1)
    def test_wrap(self):
        with patch.object(m,'job_status',side_effect=[self.st(65535),self.st(0)]),patch.object(m,'job_request',side_effect=TimeoutError()):
            self.assertTrue(self.call()['ack_reconciled'])
    def test_cas_reconcile(self):
        with patch.object(m,'request',return_value={'status':m.CONFLICT,'attempts':2,'version':10}),patch.object(m,'read',return_value={'status':0,'version':10,'data':b'abc'}):
            r=m.cas(None,None,b'A'*11,5,7,0,9,b'abc');self.assertEqual(r['status'],m.OUTCOME_UNKNOWN);self.assertFalse(r['operation_verified']);self.assertTrue(r['state_verified'])
    def test_cas_stale(self):
        with patch.object(m,'request',return_value={'status':m.CONFLICT,'attempts':1,'version':10}),patch.object(m,'read') as rd:
            self.assertEqual(m.cas(None,None,b'A'*11,5,7,0,9,b'abc')['status'],m.CONFLICT)
            rd.assert_not_called()
    def test_same_ticket_different_operation_never_replay(self):
        with patch.object(m,'job_status',side_effect=[self.st(1),self.st(2,operation=100)]),patch.object(m,'job_request',side_effect=TimeoutError()) as send:
            with self.assertRaises(RuntimeError):self.call()
            self.assertEqual(send.call_count,1)
if __name__=='__main__':unittest.main()
