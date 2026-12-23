import json, tempfile, pathlib, unittest
from relay import build_stage, host_relay

class RelayReleaseTests(unittest.TestCase):
    def setUp(self):
        self.roles=(1,3,2);self.uids=(b'TARGET01',b'WRITER03',b'STORE002')
        self.mcus=('atmega328pb','atmega328pb','atmega328p')
    def test_generic_role_permutations(self):
        for w,s in [(1,2),(2,1)]:
            x=build_stage.choose_split(224,31,self.mcus[w],self.mcus[s]);self.assertTrue(1<=x<=224)
    def test_actual_size_fixture_signature_layout(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            primary=bytes([0x12,0x34])+bytes(range(256))*111+bytes(220)
            self.assertEqual(len(primary),28638)
            backup=bytes([1,2])*1977
            m=build_stage.generate(root,self.roles,self.uids,primary,backup,7,bytes(range(16)),148,self.mcus)
            self.assertEqual(host_relay.validate_meta(m),self.roles)
            self.assertEqual(len(host_relay.auth_message(m,1)),62)
            self.assertNotEqual(host_relay.auth_message(m,1),host_relay.auth_message(m,2))
            self.assertEqual(m['pages'],224);self.assertEqual(m['fallback_pages'],31)
            self.assertEqual(m['remote_pages'],148)
            self.assertFalse((root/'key.h').exists())
    def test_refuse_duplicate_role(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_stage.generate(pathlib.Path(d),(1,1,2),self.uids,b'abc',b'def',7,bytes(range(16)),1,self.mcus)
    def test_refuse_counter_wrap(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):build_stage.generate(pathlib.Path(d),self.roles,self.uids,b'abc',b'def',65534,bytes(range(16)),1,self.mcus)
    def test_refuse_stage_inside_git(self):
        args=['--target-id','1','--target-uid',self.uids[0].hex(),'--target-mcu',self.mcus[0],'--writer-id','3','--writer-uid',self.uids[1].hex(),'--writer-mcu',self.mcus[1],'--storage-id','2','--storage-uid',self.uids[2].hex(),'--storage-mcu',self.mcus[2],'--primary',str(build_stage.ROOT/'firmware/pb_size_compact_peer_agent_8k/application.hex'),'--counter','7','--output',str(build_stage.ROOT/'stage-never-create'),'--plan-only']
        with self.assertRaises(ValueError):build_stage.main(args)
        self.assertFalse((build_stage.ROOT/'stage-never-create').exists())
if __name__=='__main__':unittest.main()
