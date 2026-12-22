import copy
import unittest
from nlp_inventory import Inventory, execute, TOOL_SCHEMA, API_V08, API_V09, I2C_MASK
from nlp_io import Op, Bus, crc8

SUPPORTED = 0xFFFFC & ~(1 << 8) & ~(1 << 13)


class FakeIO:
    def __init__(self, *, version=API_V08, raw=0, named=0, features=0x1FF,
                 addrs=None, roms=None, unavailable=False, configure_error=None,
                 scan_error=None, release_error=None):
        self.api = version
        self.raw, self.named, self.features = raw, named, features
        self.addrs = [] if addrs is None else addrs
        self.roms = [] if roms is None else roms
        self.unavailable = unavailable
        self.configure_error, self.scan_error, self.release_error = configure_error, scan_error, release_error
        self.calls = []
        self.free_override = None
        self.active_mask = 0

    def version(self):
        self.calls.append(("version",))
        if self.unavailable:
            raise TimeoutError("no node response")
        return self.api

    def maps(self):
        # Match the three actual v0.8 calls.
        keys = ("free", "raw_claimed", "named_claimed")
        return {k: self.call(Op.MAP, i) for i,k in enumerate(keys)}

    def call(self, op, a=0, b=0, c=0):
        self.calls.append(("call", int(op), a, b, c))
        assert op == Op.MAP
        if a == 0:
            return self.free_override if self.free_override is not None else SUPPORTED & ~(self.raw | self.named)
        if a == 1: return self.raw
        if a == 2: return self.named
        if a == 3: return 8 if b == 13 else 3
        if a == 5: return SUPPORTED
        if a == 6: return self.features
        raise AssertionError(a)

    def configure(self, bus, a=0, b=0):
        self.calls.append(("configure",bus,a,b))
        if self.configure_error:
            raise self.configure_error
        self.active_mask = I2C_MASK if bus == Bus.I2C else 1 << a
        assert not self.active_mask & (self.raw | self.named)
        self.raw |= self.active_mask

    def scan_i2c_fast(self):
        self.calls.append(("scan_i2c",))
        if self.scan_error: raise self.scan_error
        return self.addrs

    def search_onewire(self, *, max_devices):
        self.calls.append(("search_onewire",max_devices))
        if self.scan_error: raise self.scan_error
        return self.roms

    def release_bus(self, bus):
        self.calls.append(("release",bus))
        if self.release_error: raise self.release_error
        self.raw &= ~self.active_mask
        self.active_mask = 0


class Tests(unittest.TestCase):
    def make(self, fake=None, more=None, now=None):
        self.fake = fake or FakeIO()
        fakes = {7:self.fake, **(more or {})}
        self.clock = [100.0]
        self.inv = Inventory(None, io_factory=lambda serial,n:fakes[n],
                             now=now or (lambda:self.clock[0]))
        return self.inv

    def test_map_six_calls_and_correct_named_raw_reserved_owners(self):
        inv = self.make(FakeIO(raw=(1<<3)|(1<<13), named=1<<4))
        r = inv.observe([7])["nodes"][0]["resources"]
        self.assertEqual(len(self.fake.calls), 6)
        self.assertEqual(r["metadata_remote_calls"], 6)
        self.assertEqual(r["pins"][3]["owner"], "raw_claim")
        self.assertEqual(r["pins"][4]["owner"], "named_claim")
        self.assertEqual(r["pins"][13]["owner"], "raw_claim")
        self.assertFalse(r["pins"][13]["gpio_supported"])
        self.assertEqual(r["pins"][8]["owner"], "reserved_or_unsupported")
        self.assertTrue(r["pins"][3]["mode_not_read"])
        self.assertIsNone(r["pins"][3]["mode"])

    def test_explicit_detailed_mode_adds_only_claimed_read_calls(self):
        inv = self.make(FakeIO(raw=(1<<3)|(1<<13)))
        r = inv.observe([7], detailed_modes=True)["nodes"][0]["resources"]
        self.assertEqual(len(self.fake.calls), 8)
        self.assertEqual(r["pins"][3]["mode"], "output")
        self.assertEqual(r["pins"][13]["mode"], "spi")
        self.assertEqual(r["metadata_remote_calls"], 8)

    def test_cache_scoped_ttl_refresh_and_invalidation(self):
        inv = self.make()
        inv.observe([7])
        r = inv.observe([7])["nodes"][0]["resources"]
        self.assertEqual(r["source"], "session_cache")
        self.assertEqual(r["metadata_remote_calls"], 0)
        self.assertEqual(len(self.fake.calls), 6)
        inv.invalidate(7)
        inv.observe([7]); self.assertEqual(len(self.fake.calls),12)
        self.clock[0] += 5.1
        self.assertEqual(inv.observe([7])["nodes"][0]["resources"]["source"], "live")
        self.assertEqual(len(self.fake.calls),18)

    def test_cache_never_used_for_active_scan_and_invalidated(self):
        inv = self.make(FakeIO(addrs=[0x27]))
        inv.observe([7])
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]
        self.assertEqual(r["resources"]["source"], "live")
        self.assertEqual(inv.cache,{})
        self.assertTrue(r["resources"]["snapshot_precedes_probes"])

    def test_v08_and_v09_compatible_maps(self):
        other=FakeIO(version=API_V09,features=0x3FF)
        inv=self.make(more={11:other})
        r=inv.observe([7,11])["nodes"]
        self.assertEqual([x["status"] for x in r],["observed","observed"])
        self.assertEqual(r[1]["resources"]["unknown_extra_feature_bits"],0x200)

    def test_unknown_api_no_probes(self):
        inv=self.make(FakeIO(version=0x0700))
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]
        self.assertEqual(r["status"],"unavailable")
        self.assertEqual(self.fake.calls,[("version",)])

    def test_disconnected_node_does_not_cancel_others(self):
        inv=self.make(FakeIO(unavailable=True),more={9:FakeIO(addrs=[0x27])})
        r=inv.observe([7,9],i2c_nodes=[9],allow_write=True,wiring_verified=True)["nodes"]
        self.assertEqual(r[0]["status"],"unavailable")
        self.assertEqual(r[0]["errors"][0]["code"],"reply_timeout")
        self.assertEqual(r[1]["probes"][0]["status"],"observed")

    def test_i2c_ack_is_not_model(self):
        inv=self.make(FakeIO(addrs=[0x27,0x68,0x19]))
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
        self.assertEqual(r["status"],"observed")
        self.assertEqual(r["cleanup"],"release_acknowledged")
        self.assertEqual([x["address"] for x in r["devices"]],[0x19,0x27,0x68])
        d=r["devices"][1]
        self.assertEqual(d["identity"]["status"],"unverified")
        self.assertEqual(d["identity"]["confidence"],"none_for_model")
        self.assertEqual(d["evidence"],{"kind":"address_ack","payload_write":False})
        self.assertFalse(d["next_action"]["automatic_device_specific_write_allowed"])
        self.assertEqual(self.fake.raw,0)

    def test_empty_scan_vs_error(self):
        inv=self.make()
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
        self.assertEqual(r["status"],"no_response_observed")
        inv=self.make(FakeIO(scan_error=OSError("Peripheral status -8")))
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
        self.assertEqual(r["status"],"error")
        self.assertEqual(r["cleanup"],"release_acknowledged")

    def test_guard_before_any_io(self):
        inv=self.make()
        for kwargs in ({}, {"allow_write":True},{"wiring_verified":True}):
            with self.assertRaises(PermissionError):
                inv.observe([7],i2c_nodes=[7],**kwargs)
        self.assertEqual(self.fake.calls,[])

    def test_guard_cannot_be_authorized_by_tool_args(self):
        inv=self.make()
        with self.assertRaises(ValueError):
            execute(inv,{"nodes":[7],"i2c_nodes":[7],"allow_write":True,"wiring_verified":True})
        with self.assertRaises(PermissionError):
            execute(inv,{"nodes":[7],"i2c_nodes":[7]})
        self.assertEqual(self.fake.calls,[])

    def test_pin_conflict_raw_or_named(self):
        for fake in (FakeIO(raw=1<<18),FakeIO(named=1<<19)):
            inv=self.make(fake)
            r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
            self.assertEqual(r["status"],"blocked")
            self.assertEqual(r["errors"][0]["code"],"pin_conflict")
            self.assertNotIn("configure",[x[0] for x in fake.calls])

    def test_partial_features_no_electrical_scans(self):
        inv=self.make(FakeIO(features=0xFF))
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
        self.assertEqual(r["errors"][0]["code"],"feature_profile_unknown")
        self.assertNotIn("configure",[x[0] for x in self.fake.calls])

    def test_1wire_rom_validated(self):
        first=bytes.fromhex("28AABBCCDDEEFF")
        rom=first+bytes([crc8(first)])
        inv=self.make(FakeIO(roms=[rom]))
        r=inv.observe([7],onewire_candidates=[(7,4)],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
        d=r["devices"][0]
        self.assertTrue(d["evidence"]["crc8_valid"])
        self.assertEqual(d["rom_hex"],rom.hex().upper())
        self.assertEqual(d["identity"]["confidence"],"family_code_only")
        self.assertIn(("configure",Bus.ONEWIRE,4,0),self.fake.calls)

    def test_bad_rom_and_duplicate_do_not_create_identity(self):
        first=bytes.fromhex("28AABBCCDDEEFF"); good=first+bytes([crc8(first)])
        for roms in ([first+b"\x00"],[good,good]):
            inv=self.make(FakeIO(roms=roms))
            r=inv.observe([7],onewire_candidates=[(7,4)],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
            self.assertEqual(r["status"],"error")
            self.assertEqual(r["devices"],[])
            self.assertEqual(r["cleanup"],"release_acknowledged")

    def test_reserved_and_overlapping_pin_validation_before_io(self):
        inv=self.make()
        for pin in (8,13,0,20):
            with self.assertRaises(ValueError):
                inv.observe([7],onewire_candidates=[(7,pin)],allow_write=True,wiring_verified=True)
        with self.assertRaises(ValueError):
            inv.observe([7],i2c_nodes=[7],onewire_candidates=[(7,18)],allow_write=True,wiring_verified=True)
        self.assertEqual(self.fake.calls,[])

    def test_release_failure_prevents_next_probe(self):
        inv=self.make(FakeIO(addrs=[0x27],release_error=TimeoutError("no release ack")))
        r=inv.observe([7],i2c_nodes=[7],onewire_candidates=[(7,4)],allow_write=True,wiring_verified=True)["nodes"][0]
        self.assertEqual(len(r["probes"]),1)
        self.assertEqual(r["probes"][0]["cleanup"],"release_uncertain")
        self.assertTrue(r["errors"][0]["state_uncertain"])
        self.assertEqual(r["errors"][0]["recovery"]["args"]["nodes"],[7])
        self.assertEqual(r["status"],"partial")
        self.assertEqual(len([x for x in self.fake.calls if x[0]=="configure"]),1)

    def test_claim_timeout_no_blind_release(self):
        inv=self.make(FakeIO(configure_error=TimeoutError("no claim ack")))
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]["probes"][0]
        self.assertEqual(r["cleanup"],"claim_state_uncertain")
        self.assertNotIn("release",[x[0] for x in self.fake.calls])

    def test_inconsistent_map_no_claim(self):
        fake=FakeIO(raw=1<<3)
        fake.free_override=SUPPORTED
        inv=self.make(fake)
        r=inv.observe([7],i2c_nodes=[7],allow_write=True,wiring_verified=True)["nodes"][0]
        self.assertEqual(r["status"],"unavailable")
        self.assertNotIn("configure",[x[0] for x in self.fake.calls])

    def test_next_actions_never_automatically_probe_spi_uart_keypad(self):
        inv=self.make()
        r=execute(inv, {"nodes":[7]})["nodes"][0]
        a={x["interface"]:x for x in r["next_actions"]}
        self.assertEqual(a["i2c"]["future_scan"]["args"],{"nodes":[7],"i2c_nodes":[7]})
        for interface in ("spi","uart","matrix_keypad"):
            self.assertEqual(a[interface]["action"],"declare_wiring")
        self.assertEqual(len(self.fake.calls),6)


if __name__ == "__main__":
    unittest.main()
