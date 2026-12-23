import json
import pathlib
import tempfile
import unittest

from nlp_agent import Agent, ROOT, plan_hash
from nlp_build import digest
from nlp_upload import load_hex


class MockAgent(Agent):
    def lines(self, command, seconds):
        return {
            "DISCOVER": [
                "NLP-BUS v0.6 NODE 1 UID 0000000000000001",
                "MCU NODE 1 atmega328pb PHY 8000",
                "READY NODE 1 COUNT 0 PROFILE 0",
                "NODE 2 UID 0000000000000002",
                "MCU NODE 2 atmega328p PHY 8000",
                "CAPABILITY NODE 2 RED DRIVER GPIO_OUT PIN 4 TYPE BOOL ACCESS GET SET UNIT -",
                "DESCRIBE DONE NODE 2 COUNT 1 PROFILE 0",
            ],
            "GET 2 RED": ["ANSWER NODE 2 RED OFF"],
            "SET 2 RED 1": ["ANSWER NODE 2 RED ON"],
        }.get(command, [])


class ReleaseTest(unittest.TestCase):
    def test_application_hex(self):
        for profile in ("size_compact_peer_agent_12k", "pb_size_compact_peer_agent_12k"):
            d = ROOT / "firmware" / profile
            manifest = json.loads((d / "manifest.json").read_text())
            hx = d / "application.hex"
            self.assertEqual(digest(hx), manifest["hex_sha256"])
            data = load_hex(hx)
            self.assertEqual(min(data), 0)
            self.assertLess(max(data), 0x7000)
            self.assertEqual(manifest["blink_ms"], 0)
            self.assertEqual(manifest["drivers"], ["IO_RAW"])
            self.assertLessEqual(manifest["static_sram"], 1536)

    def test_discovery_and_output_guard(self):
        a = MockAgent()
        d = a.discover()
        self.assertEqual(d["bridge"], 1)
        self.assertEqual(a.hardware[2], ("atmega328p", 8000))
        self.assertFalse(a.read(2, "RED")["value"])
        with self.assertRaises(PermissionError):
            a.write(2, "RED", True)
        with self.assertRaises(PermissionError):
            a.deploy({}, "", pathlib.Path("unused"))

    def test_approval_changes_with_counter(self):
        self.assertNotEqual(plan_hash({"counter": 1}), plan_hash({"counter": 2}))

