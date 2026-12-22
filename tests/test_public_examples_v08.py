import datetime
import unittest
from unittest.mock import patch

from examples import dual_lcd_clock as clock
from examples import i2c_discovery
from nlp_io import Bus


class FakeI2C:
    def __init__(self):
        self.writes = []
        self.reads = iter((0x4F, 0x8F))

    def i2c(self, address, data=b"", read=0):
        self.assert_address(address)
        if read:
            return bytes((next(self.reads),))
        self.writes.append(data)
        return b""

    def assert_address(self, address):
        assert address == 0x27


class Device:
    def __init__(self):
        self.writes = []

    def put(self, row, col, chars):
        self.writes.append((row, col, chars))


class FakeNode:
    def __init__(self, _serial, node):
        self.node = node
        self.actions = []
        self.instances[node] = self

    instances = {}

    def version(self):
        return 0x0800

    def maps(self):
        return {"free": 0 if self.node == 3 else i2c_discovery.MASK}

    def configure(self, bus):
        self.actions.append(("configure", bus))

    def release_bus(self, bus):
        self.actions.append(("release", bus))

    def scan_i2c_fast(self):
        if self.node == 1:
            raise OSError("timeout")
        return [0x27]


class PublicExamplesTest(unittest.TestCase):
    def test_pcf8574_pulses_and_bound(self):
        io = FakeI2C()
        lcd = clock.I2CLCD(io, 0x27)
        self.assertEqual(lcd.encode(0x41, 1), bytes((0x49, 0x4D, 0x49, 0x19, 0x1D, 0x19)))
        lcd.put(1, 3, "22/12/2026")
        self.assertTrue(all(0 < len(chunk) <= 12 and len(chunk) % 6 == 0 for chunk in io.writes))
        self.assertEqual(len(b"".join(io.writes)), 66)
        self.assertEqual(io.writes[0][:6], lcd.encode(0xC3))

    def test_real_address_counter_read_sequence(self):
        io = FakeI2C()
        lcd = clock.I2CLCD(io, 0x27)
        self.assertEqual(lcd.address_read(0x48), 0x48)
        self.assertEqual(io.writes[-1], bytes((0xFA, 0xF8, 0x08)))

    def test_dual_clock_only_changed_characters(self):
        devices = Device(), Device()
        old = clock.fields(datetime.datetime(2026, 12, 22, 21, 5, 52))
        new = clock.fields(datetime.datetime(2026, 12, 22, 21, 5, 53))
        clock.update(devices, old, new)
        self.assertEqual(devices[0].writes, [(0, 11, "3")])
        self.assertEqual(devices[0].writes, devices[1].writes)

    def test_discovery_timeout_not_empty_and_all_claims_released(self):
        with patch.object(i2c_discovery, "IO", FakeNode):
            self.assertEqual(list(i2c_discovery.scan_nodes(None, [1, 2, 3])),
                             [(1, None, "timeout"), (2, [0x27], None), (3, None, "I2C pins already claimed")])
        for node in (1, 2):
            self.assertEqual(FakeNode.instances[node].actions,
                             [("configure", Bus.I2C), ("release", Bus.I2C)])
        self.assertFalse(FakeNode.instances[3].actions)


if __name__ == "__main__":
    unittest.main()
