import unittest, tempfile, pathlib, binascii
from tools.updater import *
class UpdateHostTest(unittest.TestCase):
    def test_framing_edges(self):
        uid=bytes(range(11));d=Decoder()
        good=make_frame(PAGE,uid,bytes(146))
        bad=bytearray(good);bad[-1]^=1
        self.assertEqual(len(good),162)
        result=[]
        for b in bad+good:result+=d.feed(bytes([b]))
        self.assertEqual(result,[(PAGE,uid,bytes(146))])
        self.assertEqual(d.feed(make_frame(INFO,uid)),[(INFO,uid,b'')])
    def test_manifest(self):
        uid=bytes(range(11));key=bytes(range(16));img=bytes([0xff])*(0x6f80-0x6800)
        m=make_manifest(key,uid,STAGE1,1,128,img)
        self.assertEqual(len(m),50)
        self.assertEqual(m[-16:],mac(key,b'\xb0'+m[:-16]))
        a=make_page(key,m,0,img[:128]);b=make_page(key,m,1,img[:128])
        self.assertEqual(len(a),146);self.assertNotEqual(a[-16:],b[-16:])
        self.assertEqual(a[-16:],mac(key,b'\xb1'+m[-16:]+a[:130]))
    def test_hex_bounds(self):
        def rec(addr,t,data):
            x=bytes([len(data)])+addr.to_bytes(2,'big')+bytes([t])+data
            return ':'+(x+bytes([(-sum(x))&255])).hex()
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp)/'test.hex'
            p.write_text(rec(0x6800,0,b'\x0c\x94')+'\n'+rec(0,1,b'')+'\n')
            img,length=parse_ihex(p,STAGE1)
            self.assertEqual((img[:2],length),(b'\x0c\x94',2))
            with self.assertRaises(ValueError):parse_ihex(p,APP)
            p.write_text(rec(0x6f80,0,b'\x0c\x94')+'\n'+rec(0,1,b'')+'\n')
            with self.assertRaises(ValueError):parse_ihex(p,STAGE1)
if __name__=='__main__':unittest.main()
