import datetime as dt,struct,pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from rtc_time import parse_state,parse_lcd_buffer,parse_stack,parse_event,parse_diag,parse_recovery,utc_calendar_bytes,END_2099
from nlp_agent import resolve
class TestRTC(unittest.TestCase):
    def raw(self,q=2,sec=851524731,ms=200,temp=87,valid=1):
        return struct.pack('<4BIIHIHBBIHH',q,0,0,0,123,sec,ms,250,42,0,0,0,0,1)+struct.pack('<BBBhhhBI',0,1,2,-3,4,temp,valid,200)
    def test_quality_temperature(self):
        x=parse_state(self.raw());self.assertEqual(x['quality_name'],'synchronized');self.assertEqual(x['temperature_c'],21.75);self.assertEqual(x['receiver_residual_ms'],4);self.assertEqual(x['confidence'],2)
        self.assertIsNone(parse_state(self.raw(q=0,sec=0,ms=0,valid=0))['utc']);self.assertEqual(parse_state(self.raw(q=4))['quality_name'],'reacquiring')
    def test_reject_bad_state(self):
        for payload in (self.raw(q=9),self.raw(sec=END_2099),self.raw(ms=1000),self.raw(temp=500),b''):
            with self.assertRaises(ValueError):parse_state(payload)
    def test_lcd_exact_columns(self):
        b=struct.pack('<BBBhB',1,2,1,86,0)+b'25/12/2026 EET  '+b'16:42:57  21.5C ';x=parse_lcd_buffer(b);self.assertEqual(x['lines'],['25/12/2026 EET  ','16:42:57  21.5C ']);self.assertEqual(x['temperature_c'],21.5)
        b=struct.pack('<BBBhB',0,2,1,86,0)+b'MANUAL LCD TEST '+b'TEXT MODE OK    ';self.assertFalse(parse_lcd_buffer(b)['temperature_valid'])
    def test_stack_event(self):
        self.assertEqual(parse_stack(struct.pack('<HHH',1564,287,261))['untouched_watermark'],261)
        raw=struct.pack('<BBBHIIH',1,1,3,59262,1234,851524731,200);x=parse_event(raw);self.assertEqual(x['token'],59262);self.assertEqual(x['kind'],'trace_tx_completion')
    def test_utc_init_payload(self):
        t=dt.datetime(2026,12,25,16,38,51,tzinfo=dt.timezone(dt.timedelta(hours=2)));self.assertEqual(utc_calendar_bytes(t),bytes.fromhex('51 38 14 05 25 12 26'))
        with self.assertRaises(ValueError):utc_calendar_bytes(t.replace(tzinfo=None))
    def test_readback(self):
        b=struct.pack('<BBBHHHBB',0,2,0,42,65534,2,19,0)+bytes.fromhex('51381405251226000000000000001c08001580');x=parse_diag(b);self.assertFalse(x['osf']);self.assertEqual(x['control'],28);self.assertEqual(x['register_status'],8);self.assertEqual(x['transaction_ms'],4)
    def test_recovery_diagnostics(self):
        x=parse_recovery(struct.pack('<HHHBBBB',3,2,1,1,6,3,7));self.assertEqual(x['bus_idle'],2);self.assertEqual(x['pulses'],7);self.assertTrue(x['before_stop_pending']);self.assertTrue(x['after_sda_high'])
        self.assertEqual(parse_recovery(bytes(10))['last_result_name'],'never')
        for raw in (b'',struct.pack('<HHHBBBB',2,1,0,1,6,3,1),struct.pack('<HHHBBBB',1,1,0,1,6,3,10),struct.pack('<HHHBBBB',0,0,0,0,0,0,1)):
            with self.assertRaises(ValueError):parse_recovery(raw)
    def test_physical_source_selection(self):
        inv={'nodes':[{'uid':'a','resources':[{'name':'rtc.time','available':True,'ready':False,'actions':1,'parameter0':0,'parameter1':1}]},{'uid':'b','resources':[{'name':'rtc.time','available':True,'ready':True,'actions':1,'parameter0':2,'parameter1':0}]}]}
        self.assertEqual(resolve(inv,{'resource':'rtc.time','action':'status'})[0]['uid'],'a');self.assertEqual(resolve(inv,{'resource':'rtc.time','action':'status','uid':'b'})[0]['uid'],'b')
        with self.assertRaises(ValueError):resolve(inv,{'resource':'rtc.time','action':'set'})
if __name__=='__main__':unittest.main()
