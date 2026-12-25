import sys,pathlib,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"tools"))
import mailbox_io
class TestMailbox(unittest.TestCase):
    def test_transient_replace(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/"state.json"
            mailbox_io.write_json(p,{"v":1})
            real=mailbox_io.os.replace
            calls=[]
            def flaky(a,b):
                calls.append(1)
                if len(calls)<3:raise PermissionError("locked")
                real(a,b)
            with patch.object(mailbox_io.os,"replace",side_effect=flaky),patch.object(mailbox_io.time,"sleep"):
                mailbox_io.write_json(p,{"v":2})
            self.assertEqual(mailbox_io.read_json(p),{"v":2})
            self.assertEqual(len(calls),3)
            self.assertEqual(list(pathlib.Path(d).glob("*.tmp")),[])
    def test_transient_read(self):
        with patch.object(pathlib.Path,"read_text",side_effect=[PermissionError("locked"),'{"ok":true}']),patch.object(mailbox_io.time,"sleep"):
            self.assertEqual(mailbox_io.read_json("state.json"),{"ok":True})
    def test_bounded_failure(self):
        with patch.object(mailbox_io.time,"sleep"):
            with self.assertRaises(PermissionError):
                mailbox_io.retry_io(lambda:(_ for _ in ()).throw(PermissionError("locked")),3)
