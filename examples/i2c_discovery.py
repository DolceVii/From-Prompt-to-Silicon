#!/usr/bin/env python3
"""Scan verified standard-I2C wires on chosen NLP-BUS nodes.

An ACK gives an address, NOT a part number. No I2C payload writes are used.
Only connect voltage-compatible buses with external pull-ups.
"""
import argparse
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_io import IO, Bus

MASK = (1 << 18) | (1 << 19)  # Arduino A4/SDA and A5/SCL


def scan_nodes(serial, nodes):
    for node in nodes:
        io = IO(serial, node)
        if io.version() not in (0x0800, 0x0900):
            yield node, None, "v0.8 or v0.9 API required"
            continue
        if io.maps()["free"] & MASK != MASK:
            yield node, None, "I2C pins already claimed"
            continue
        io.configure(Bus.I2C)  # 100 kHz
        try:
            yield node, io.scan_i2c_fast(), None
        except OSError as exc:
            yield node, None, str(exc)
        finally:
            io.release_bus(Bus.I2C)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--nodes", nargs="+", type=int, required=True)
    parser.add_argument("--allow-write", action="store_true",
                        help="Allow I2C pin claims and address probes on known wiring")
    args = parser.parse_args()
    if not args.allow_write:
        parser.error("Use --allow-write only after verifying standard I2C wiring and voltage")
    if any(n < 1 or n > 65533 for n in args.nodes):
        parser.error("Invalid node ID")

    import serial
    with serial.Serial(port=None, baudrate=115200, timeout=.2, write_timeout=2) as link:
        link.dtr = False
        link.rts = False
        link.port = args.port
        link.open()
        time.sleep(.8)
        link.reset_input_buffer()
        for node, addresses, error in scan_nodes(link, args.nodes):
            if error:
                print(f"NODE {node}: scan unavailable ({error})")
            else:
                print(f"NODE {node}: I2C ACK {[hex(a) for a in addresses]}")


if __name__ == "__main__":
    main()
