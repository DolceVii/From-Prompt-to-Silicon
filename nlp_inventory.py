#!/usr/bin/env python3
"""NLP-BUS host inventory. No unsolicited electrical pin probes."""
from __future__ import annotations

import argparse
import copy
import json
import time
from collections import Counter
from nlp_io import IO, Bus, Op, crc8

API_V08 = 0x0800
API_V09 = 0x0900
FULL_V08_FEATURES = 0x1FF
PIN_MASK = (1 << 20) - 1
I2C_PINS = (18, 19)
SPI_PINS = (10, 11, 12, 13)
I2C_MASK = sum(1 << x for x in I2C_PINS)
MODES = {1: "input", 2: "pullup", 3: "output", 4: "open_drain",
         5: "pwm", 6: "adc", 7: "i2c", 8: "spi", 9: "onewire", 10: "uart"}
BASE_FEATURE_NAMES = ["gpio", "masked_port", "pwm", "adc", "i2c",
                      "spi", "onewire", "uart", "bounded_sequence"]
I2C_HINTS = {
    # Deliberately non-exhaustive hypotheses: no unique identity from ACK.
    0x27: ["PCF8574-compatible GPIO expander (common LCD backpack address)"],
    0x3F: ["PCF8574A-compatible GPIO expander (common LCD backpack address)"],
    0x3C: ["SSD1306/SH1106-compatible display controller"],
    0x3D: ["SSD1306/SH1106-compatible display controller"],
    0x48: ["ADC or temperature sensor (multiple device families)"],
    0x50: ["24xx-compatible serial EEPROM"],
    0x68: ["RTC or inertial sensor (multiple device families)"],
    0x76: ["BMP/BME-compatible environmental sensor"],
    0x77: ["BMP/BME-compatible environmental sensor"],
}
ONEWIRE_HINTS = {0x28: "DS18B20-compatible temperature-sensor family"}


def _node(n):
    if type(n) is not int or not 1 <= n <= 65533:
        raise ValueError("Node ID must be an integer in 1..65533")
    return n


def _pin(p):
    if type(p) is not int or not 2 <= p <= 19 or p in (8, 13):
        raise ValueError("1-Wire candidate must be a non-reserved pin in D2..D12 or A0..A5")
    return p


def label(p):
    return f"A{p-14}" if p >= 14 else f"D{p}"


def _mask(v):
    if type(v) is not int or not 0 <= v <= PIN_MASK:
        raise ValueError("Invalid 20-bit pin bitmap")
    return v


def _err(code, detail, action, uncertain=False):
    return {"code": code, "detail": detail, "recommended_action": action,
            "state_uncertain": uncertain,
            "recovery": {"action": "inspect_resources", "tool": "inventory",
                         "args": {"fresh": True}, "automatic_retry_allowed": False,
                         "requires_operator_confirmation": uncertain}}


def _error_code(exc):
    if isinstance(exc, TimeoutError):
        return "reply_timeout"
    if isinstance(exc, OSError):
        return "peripheral_or_transport_error"
    return "rejected_or_invalid_reply"


def _report_i2c(addr):
    return {"interface": "i2c", "address": addr, "address_hex": f"0x{addr:02X}",
            "evidence": {"kind": "address_ack", "payload_write": False},
            "identity": {"status": "unverified", "confidence": "none_for_model",
                         "candidate_basis": "non_unique_address", "candidates": I2C_HINTS.get(addr, []),
                         "candidate_list_exhaustive": False},
            "recommended_action": "Verify module markings, datasheet and wiring before device-specific operations."}


def _report_rom(pin, rom):
    return {"interface": "onewire", "pin": pin, "rom_hex": rom.hex().upper(),
            "evidence": {"kind": "rom_search", "crc8_valid": True, "family_code": rom[0]},
            "identity": {"status": "family_code_verified_model_unverified",
                         "confidence": "family_code_only", "candidate_basis": "crc_checked_rom",
                         "candidates": [ONEWIRE_HINTS[rom[0]]] if rom[0] in ONEWIRE_HINTS else []},
            "recommended_action": "Verify model and supply mode; CRC verifies ROM integrity, not authenticity."}


def _next_actions(features, node=None):
    return [
        {"interface": "i2c", "action": "declare_wiring", "pins": list(I2C_PINS),
         "future_scan": {"tool": "inventory", "args": {"nodes": [node], "i2c_nodes": [node]},
                         "trusted_preconditions": ["allow_write", "wiring_verified"]},
         "requires": ["voltage compatibility", "external pull-ups", "known standard SDA/SCL wiring",
                      "explicit electrical-scan permission"],
         "note": "A free pin in the resource map is not proof of wiring."},
        {"interface": "onewire", "action": "declare_candidate_pins",
         "future_scan": {"tool": "inventory", "args_template": {"nodes": [node], "onewire_candidates": [[node, "<verified_pin>"]]},
                         "trusted_preconditions": ["allow_write", "wiring_verified"]},
         "requires": ["known 1-Wire pin", "external pull-up", "voltage compatibility",
                      "explicit electrical-scan permission"],
         "note": "Do not search arbitrary GPIO."},
        {"interface": "matrix_keypad", "action": "declare_wiring",
         "requires": ["explicit distinct row and column pins", "passive matrix wiring"],
         "note": "Passive keys have no device ID. Scan only after verifying row/column wiring."},
        {"interface": "spi", "action": "declare_wiring",
         "pins": list(SPI_PINS), "requires": ["device model", "CS pin", "SPI mode", "clock", "wiring"],
         "note": "No safe universal model probe; do not drive clocks, MOSI or chip select blindly."},
        {"interface": "uart", "action": "declare_wiring",
         "requires": ["RX/TX pins", "baud", "logic levels", "device framing"],
         "note": "No blind transmission; USB serial D0/D1 is reserved."},
        {"interface": "gpio_adc_pwm", "action": "declare_wiring",
         "requires": ["pin", "electrical load or input source", "voltage/current limits"],
         "note": "No blind output toggling or analog/pull-up probing."},
    ] if features else [{"action": "verify_firmware", "note": "Feature map unavailable; no active probes performed."}]


class Inventory:
    """One host session. io_factory may supply a v0.9 accelerated, v0.8-compatible IO.
    
    Cache only metadata in this object, never device presence; cache hits always say age/staleness.
    Invalidate after external writes or reset and establish a new object for a new serial session.
    """
    def __init__(self, serial, *, io_factory=IO, ttl_s=5.0, now=time.monotonic):
        if not 0 <= ttl_s <= 30:
            raise ValueError("Metadata TTL must be 0..30 s")
        self.serial, self.io_factory, self.ttl_s, self.now = serial, io_factory, ttl_s, now
        self.cache = {}
        self.clients = {}

    def client(self, node):
        if node not in self.clients:
            self.clients[node] = self.io_factory(self.serial, node)
        return self.clients[node]

    def invalidate(self, node=None):
        if node is None:
            self.cache.clear()
        else:
            n = _node(node)
            for k in list(self.cache):
                if k[0] == n:
                    self.cache.pop(k)

    def _maps(self, io, node, detailed_modes=False, fresh=False):
        cached = self.cache.get((node, detailed_modes))
        if not fresh and cached and self.ttl_s and self.now()-cached[0] < self.ttl_s:
            prior = copy.deepcopy(cached[1])
            return dict(prior, source="session_cache", age_s=round(self.now()-cached[0], 3),
                        original_remote_calls=prior["metadata_remote_calls"], metadata_remote_calls=0)
        # Negotiated fast snapshot is optional. No retries on uncertain batch results.
        if callable(getattr(io, "supports_batch", None)) and io.supports_batch():
            raw_bytes = io.batch(8)
            if len(raw_bytes) != 18:
                raise ValueError("Invalid resource snapshot length")
            supported = _mask(int.from_bytes(raw_bytes[:4], "big"))
            named = _mask(int.from_bytes(raw_bytes[4:8], "big"))
            modes = [(raw_bytes[8 + p//2] >> (4*(p&1))) & 15 for p in range(20)]
            if any(m and m not in MODES for m in modes):
                raise ValueError("Invalid compact resource mode")
            raw = sum(1 << p for p,m in enumerate(modes) if m)
            free = supported & ~(raw | named)
            if raw & named or (raw & ~supported) & ~(1 << 13):
                raise ValueError("Inconsistent compact resource ownership")
            pins = []
            for p,m in enumerate(modes):
                b=1<<p
                owner="raw_claim" if raw&b else "named_claim" if named&b else "free" if free&b else "reserved_or_unsupported"
                pins.append({"pin":p,"label":label(p),"owner":owner,
                             "mode":MODES.get(m), "gpio_supported":bool(supported&b),"mode_not_read":False})
            # Read actual advertised feature mask; do not assume future bits.
            features=io.call(Op.MAP,6)
            if type(features) is not int or not 0 <= features <= 0xFFFFFFFF or (features&0x3FF!=0x3FF and not (features&0x20000 and features&0x3FF==0x37F)):
                raise ValueError("Inconsistent negotiated feature bitmap")
            info={"api_version":API_V09,"api_version_hex":"0x0900",
                  "feature_mask":features,"feature_mask_hex":f"0x{features:X}",
                  "base_v08_feature_profile_present":bool(features&0x1FF==0x1FF),"known_base_features":[name for i,name in enumerate(BASE_FEATURE_NAMES) if features&(1<<i)],
                  "peer_semantic_readonly":bool(features&0x20000),"peer_directory_hint":bool(features&0x40000),"software_uart_available":bool(features&0x80),
                  "unknown_extra_feature_bits":features&~0x3FF,"batch_feature":True,
                  "generic_gpio_mask":supported,"maps":{"free":free,"raw_claimed":raw,"named_claimed":named},
                  "pins":pins,"source":"live","age_s":0.0,"metadata_remote_calls":None,
                  "transport":"batch_resource_snapshot", "batch_transactions":1,
                  "ownership_is_electrical_wiring":False,"snapshot_atomic":True,
                  "note":"One target-side snapshot; verify electrical wiring and live ownership before claims."}
            self.cache[(node,detailed_modes)]=(self.now(),copy.deepcopy(info))
            return info
        version = io.version()
        if version not in (API_V08, API_V09):
            raise ValueError(f"Unsupported API 0x{version:04X}; v0.8 or v0.9 compatible map required")
        # Six remote calls total (version + 3 masks + supported + features), regardless of claims.
        maps = {k: _mask(v) for k, v in io.maps().items()}
        if set(maps) != {"free", "raw_claimed", "named_claimed"}:
            raise ValueError("Incomplete map")
        supported = _mask(io.call(Op.MAP, 5))
        features = io.call(Op.MAP, 6)
        if type(features) is not int or not 0 <= features <= 0xFFFFFFFF:
            raise ValueError("Invalid feature bitmap")
        free, raw, named = maps["free"], maps["raw_claimed"], maps["named_claimed"]
        if free != (supported & ~(raw | named)) or raw & named:
            raise ValueError("Inconsistent ownership bitmaps; state may have changed during observation")
        # D13 may be dynamically owned by SPI although it is not exposed as generic GPIO.
        if (raw & ~supported) & ~(1 << 13):
            raise ValueError("Unexpected raw ownership outside generic GPIO/SPI D13")
        full_features = features & FULL_V08_FEATURES == FULL_V08_FEATURES
        pins = []
        calls = 6
        for p in range(20):
            b = 1 << p
            owner = ("raw_claim" if raw & b else "named_claim" if named & b else
                     "free" if free & b else "reserved_or_unsupported")
            mode = None
            if detailed_modes and raw & b:
                m = io.call(Op.MAP, 3, p); calls += 1
                mode = MODES.get(m)
                if mode is None:
                    raise ValueError("Claimed-pin mode inconsistent with ownership map")
            pins.append({"pin": p, "label": label(p), "owner": owner,
                         "mode": mode, "gpio_supported": bool(supported & b),
                         "mode_not_read": owner == "raw_claim" and not detailed_modes})
        info = {"api_version": version, "api_version_hex": f"0x{version:04X}",
                "feature_mask": features, "feature_mask_hex": f"0x{features:X}",
                "base_v08_feature_profile_present": full_features,
                "known_base_features": BASE_FEATURE_NAMES if full_features else [],
                "unknown_extra_feature_bits": features & ~FULL_V08_FEATURES,
                "generic_gpio_mask": supported, "maps": maps, "pins": pins,
                "source": "live", "age_s": 0.0, "metadata_remote_calls": calls,
                "ownership_is_electrical_wiring": False,
                "snapshot_atomic": False,
                "transport": "legacy_map",
                "note": "Firmware resource ownership only; verify wiring and re-read free mask before claims."}
        self.cache[(node, detailed_modes)] = (self.now(), copy.deepcopy(info))
        return info

    def _fresh_free(self, io, pins, info):
        mask = sum(1 << p for p in pins)
        if not info["base_v08_feature_profile_present"]:
            return _err("feature_profile_unknown", "Base feature profile was not advertised",
                        "Verify firmware feature assignment; do not probe")
        if mask & info["generic_gpio_mask"] != mask:
            return _err("pin_unsupported", "Requested pins are not supported as generic GPIO",
                        "Use a verified compatible node and wiring")
        try:
            # One cheap MAP command instead of refetching all pin modes.
            fresh = _mask(io.call(Op.MAP, 0))
        except Exception as exc:
            return _err(_error_code(exc), str(exc), "Re-observe node; do not probe")
        if mask & fresh != mask:
            return _err("pin_conflict", "At least one requested pin is unavailable",
                        "Check current owner; do not release another client's pins")
        return None

    def _probe(self, node, io, info, bus, pins, scan):
        record = {"interface": "i2c" if bus == Bus.I2C else "onewire", "pins": list(pins),
                  "devices": [], "status": "not_run", "cleanup": "not_required", "errors": []}
        conflict = self._fresh_free(io, pins, info)
        if conflict:
            record["errors"].append(conflict)
            record["status"] = "blocked"
            return record
        # Invalidates cache for both detail levels after any claim attempt.
        self.invalidate()
        try:
            io.configure(bus, pins[0] if bus == Bus.ONEWIRE else 0, 0)
        except Exception as exc:
            record["status"] = "error"
            record["cleanup"] = "claim_state_uncertain"
            record["errors"].append(_err(_error_code(exc), str(exc),
                "Claim reply unavailable/rejected; verify ownership, do not release blindly", True))
            return record
        try:
            record["devices"] = scan()
            for device in record["devices"]:
                device["node"] = node
                device["next_action"] = {"kind": "verify_device_identity", "requires_operator_or_verified_datasheet": True,
                    "automatic_device_specific_write_allowed": False, "args": {"node": node,
                    **({"address": device["address"]} if bus == Bus.I2C else {"pin": device["pin"], "rom_hex": device["rom_hex"]})}}
            record["status"] = "observed" if record["devices"] else "no_response_observed"
        except Exception as exc:
            record["status"] = "error"
            record["errors"].append(_err(_error_code(exc), str(exc),
                "Check wiring, pull-up, device supply and exclusive serial access; empty bus not established"))
        finally:
            try:
                io.release_bus(bus)
                record["cleanup"] = "release_acknowledged"
            except Exception as exc:
                record["status"] = "error"
                record["cleanup"] = "release_uncertain"
                record["errors"].append(_err(_error_code(exc), str(exc),
                    "Release reply failed; inspect ownership before any further active probing", True))
        return record

    @staticmethod
    def _i2c(io):
        addrs = io.scan_i2c_fast()
        if not isinstance(addrs, list) or any(type(a) is not int or not 8 <= a <= 119 for a in addrs) or len(set(addrs)) != len(addrs):
            raise ValueError("Invalid I2C address scan reply")
        return [_report_i2c(a) for a in sorted(addrs)]

    @staticmethod
    def _onewire(io, pin, maximum):
        roms = io.search_onewire(max_devices=maximum)
        seen = set(); result = []
        for raw in roms:
            rom = bytes(raw)
            if len(rom) != 8 or not rom[0] or crc8(rom[:7]) != rom[7] or rom in seen:
                raise ValueError("Invalid or duplicate 1-Wire ROM / CRC")
            seen.add(rom)
            result.append(_report_rom(pin, rom))
        if len(result) > maximum or len(seen) != len(result):
            raise ValueError("Exceeded 1-Wire search limit")
        return result

    def observe(self, nodes, *, i2c_nodes=(), onewire_candidates=(), detailed_modes=False,
                allow_write=False, wiring_verified=False, fresh=False, max_onewire_devices=16):
        nodes = [_node(n) for n in nodes]
        if not 1 <= len(nodes) <= 64 or len(set(nodes)) != len(nodes):
            raise ValueError("Select 1..64 distinct directed nodes")
        i2c_nodes = [_node(n) for n in i2c_nodes]
        ow = [(_node(n), _pin(p)) for n, p in onewire_candidates]
        if len(set(i2c_nodes)) != len(i2c_nodes) or len(set(ow)) != len(ow):
            raise ValueError("Duplicate probe declaration")
        if any(n not in nodes for n in i2c_nodes) or any(n not in nodes for n,p in ow):
            raise ValueError("Every probe must refer to a selected node")
        if any(n in i2c_nodes and p in I2C_PINS for n,p in ow):
            raise ValueError("I2C and 1-Wire probe declarations overlap")
        if type(max_onewire_devices) is not int or not 1 <= max_onewire_devices <= 64:
            raise ValueError("1-Wire device limit 1..64")
        if any((v is not True and v is not False) for v in (allow_write, wiring_verified, detailed_modes, fresh)):
            raise ValueError("Boolean options must be booleans")
        active = bool(i2c_nodes or ow)
        if active and not (allow_write and wiring_verified):
            raise PermissionError("Active scans require separate explicit electrical-write permission and verified wiring")
        result = {"schema_version": 1, "selected_nodes": nodes, "active_scan": active,
                  "read_only_metadata": not active, "nodes": [],
                  "warning": "Observations are not electrical wiring, model identity, or a permanent claim."}
        for node in nodes:
            rec = {"node": node, "status": "observed", "resources": None, "probes": [],
                   "errors": [], "next_actions": []}
            result["nodes"].append(rec)
            io = self.client(node)
            try:
                info = self._maps(io, node, detailed_modes=detailed_modes, fresh=fresh or active)
                rec["resources"] = info
                rec["next_actions"] = _next_actions(info["base_v08_feature_profile_present"], node)
            except Exception as exc:
                self.invalidate()
                rec["status"] = "unavailable"
                rec["errors"].append(_err(_error_code(exc), str(exc),
                    "Verify node ID/firmware, gateway, power and shared line; no device probe was run"))
                rec["next_actions"] = _next_actions(False, node)
                continue
            jobs = []
            if node in i2c_nodes:
                jobs.append((Bus.I2C, I2C_PINS, lambda: self._i2c(io)))
            for n,p in ow:
                if n == node:
                    jobs.append((Bus.ONEWIRE, (p,), lambda p=p: self._onewire(io, p, max_onewire_devices)))
            for bus,pins,scan in jobs:
                pr = self._probe(node, io, info, bus, pins, scan)
                rec["probes"].append(pr)
                if pr["status"] in ("error", "blocked"):
                    rec["status"] = "partial"
                if pr["cleanup"] in ("claim_state_uncertain","release_uncertain"):
                    rec["errors"].append(_err("further_probes_stopped", "Bus ownership uncertain",
                        "Inspect node resource ownership and resolve before new operations", True))
                    break
            if jobs:
                # The snapshot preceded temporary claims, and may not be current after a failed cleanup.
                info["snapshot_precedes_probes"] = True
        for rec in result["nodes"]:
            for err in rec["errors"] + [e for p in rec["probes"] for e in p["errors"]]:
                err["recovery"]["args"]["nodes"] = [rec["node"]]
        result["summary"] = dict(Counter(n["status"] for n in result["nodes"]))
        return result


TOOL_SCHEMA = {
    "name": "inventory", "description": "Observe selected NLP-BUS v0.8/v0.9 nodes and optionally perform address/ROM scans on explicitly verified wiring. Never infer unique model from address ACK.",
    "parameters": {
        "type": "object", "additionalProperties": False, "required": ["nodes"],
        "properties": {
            "nodes": {"type": "array", "minItems": 1, "maxItems": 64, "uniqueItems": True,
                      "items": {"type": "integer", "minimum": 1, "maximum": 65533}},
            "detailed_modes": {"type": "boolean", "default": False},
            "fresh": {"type": "boolean", "default": False},
            "i2c_nodes": {"type": "array", "uniqueItems": True,
                          "description": "Selected node IDs with verified voltage-compatible A4/A5 I2C wiring and external pull-ups",
                          "items": {"type": "integer", "minimum": 1, "maximum": 65533}},
            "onewire_candidates": {"type": "array", "uniqueItems": True,
                "description": "Explicit known-safe [node,pin] pairs only; external pull-ups verified",
                "items": {"type": "array", "minItems": 2, "maxItems": 2,
                    "prefixItems": [{"type": "integer","minimum":1,"maximum":65533},
                                    {"type":"integer","minimum":2,"maximum":19}],
                    "items": False}},
            "max_onewire_devices": {"type":"integer","minimum":1,"maximum":64,"default":16},
        }
    },
    "authorization": {"source": "operator policy, never model arguments",
                      "metadata": "read-only map/status commands",
                      "active_scan": "requires explicit allow_write AND verified_wiring from trusted caller"}
}


def execute(inventory, args, *, allow_write=False, wiring_verified=False):
    allowed = set(TOOL_SCHEMA["parameters"]["properties"])
    if not isinstance(args, dict) or "nodes" not in args or set(args)-allowed:
        raise ValueError("Invalid inventory tool arguments")
    if any(not isinstance(args.get(k, []), list) for k in ("nodes", "i2c_nodes", "onewire_candidates")):
        raise ValueError("Node and candidate declarations must be arrays")
    if any(not isinstance(p, list) or len(p) != 2 for p in args.get("onewire_candidates", [])):
        raise ValueError("1-Wire candidates must be [node,pin] arrays")
    return inventory.observe(**args, allow_write=allow_write, wiring_verified=wiring_verified)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", action="store_true", help="Print JSON tool schema; no serial access")
    parser.add_argument("--port", help="Exclusive serial gateway")
    parser.add_argument("--nodes", nargs="+", type=int)
    parser.add_argument("--detailed-modes", action="store_true")
    parser.add_argument("--i2c-node", action="append", type=int, default=[], help="Declare verified SDA/SCL node")
    parser.add_argument("--onewire", action="append", nargs=2, type=int, metavar=("NODE", "PIN"), default=[])
    parser.add_argument("--max-onewire-devices", type=int, default=16)
    parser.add_argument("--allow-write", action="store_true", help="Authorize pin claims and address/ROM probes")
    parser.add_argument("--verified-wiring", action="store_true", help="Confirm actual wiring, supply, voltage and pull-ups")
    a = parser.parse_args()
    if a.schema:
        print(json.dumps(TOOL_SCHEMA, indent=2))
        return
    if not a.port or not a.nodes:
        parser.error("--port and --nodes are required (or use --schema)")
    if (a.i2c_node or a.onewire) and not (a.allow_write and a.verified_wiring):
        parser.error("Active scan requires --allow-write and --verified-wiring")
    import serial
    with serial.Serial(port=None, baudrate=115200, timeout=.2, write_timeout=2) as link:
        link.dtr = False; link.rts = False; link.port = a.port
        link.open(); time.sleep(.8); link.reset_input_buffer()
        inventory = Inventory(link)
        result = inventory.observe(a.nodes, i2c_nodes=a.i2c_node, onewire_candidates=a.onewire,
                                   detailed_modes=a.detailed_modes, allow_write=a.allow_write,
                                   wiring_verified=a.verified_wiring, max_onewire_devices=a.max_onewire_devices)
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
