#!/usr/bin/env python3
"""Two HD44780 clocks on distinct NLP-BUS v0.8 nodes, driven from the host.

One 16x2 LCD via standard PCF8574 backpack; another via parallel GPIO.
See examples/README.md for required wiring. No LCD-specific firmware is used.
"""
import argparse
import datetime
import pathlib
import signal
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_io import Bus, IO, Mode, Op, ParallelLCD


class ClockLCD(ParallelLCD):
    """Fixed example GPIO layout; RS and E changes are safely ordered."""
    def _nibble(self, n, next_rs=None):
        value = sum(((n >> i) & 1) << p for i, p in enumerate(self.data))
        if getattr(self, "last_data", None) != value:
            self.io.port(0, 0xE8, value)
            self.last_data = value
        self.io.write(self.e, 1)
        if next_rs is None:
            self.io.write(self.e, 0)
        else:
            # Logical port 1, bit 3 = D11 (E), bit 4 = D12 (RS).
            # Firmware writes bits in ascending pin order; E falls before RS changes.
            self.io.port(1, 0x18, int(next_rs) << 4)
            self.rs_state = next_rs

    def send(self, value, rs):
        if getattr(self, "rs_state", None) != rs:
            self.io.write(self.rs, rs)
            self.rs_state = rs
        self._nibble(value >> 4)
        self._nibble(value & 15)
        if rs == 0 and value in (1, 2):
            time.sleep(.005)

    def put(self, row, col, chars):
        if not chars:
            return
        if getattr(self, "rs_state", None) != 0:
            self.io.write(self.rs, 0)
            self.rs_state = 0
        addr = 0x80 + row * 0x40 + col
        self._nibble(addr >> 4)
        self._nibble(addr & 15, 1)
        for i, char in enumerate(chars):
            self._nibble(ord(char) >> 4)
            self._nibble(ord(char) & 15, 0 if i == len(chars) - 1 else None)

    def initialize(self, reuse=False):
        if (self.rs, self.e, tuple(self.data), self.rw) != (12, 11, (7, 6, 5, 3), 2):
            raise ValueError("This optimized example requires the documented fixed wiring")
        mask = sum(1 << pin for pin in self.pins)
        resources = self.io.maps()
        if resources["named_claimed"] & mask or (resources["raw_claimed"] | resources["free"]) & mask != mask:
            raise RuntimeError("Parallel LCD pin conflict")
        for pin in self.pins:
            if resources["raw_claimed"] & (1 << pin):
                if not reuse or self.io.call(Op.MAP, 3, pin) != Mode.OUT:
                    raise RuntimeError("Pins already claimed; use --reuse-parallel only for this known wiring")
        for pin in (self.e, self.rw, self.rs, *self.data):
            self.io.mode(pin, Mode.OUT, 0)
        self.last_data = None
        self.rs_state = 0
        time.sleep(.15)
        self._nibble(3)
        time.sleep(.02)
        self._nibble(3)
        time.sleep(.005)
        self._nibble(3)
        self._nibble(2)
        for cmd in (0x28, 0x08, 0x01, 0x06, 0x0C):
            self.send(cmd, 0)


class I2CLCD:
    """Common YwRobot-style PCF8574 backpack wiring.

    P0 RS, P1 RW, P2 E, P3 BL (active high), P4–P7 LCD D4–D7.
    The controller must be verified by the operator; ACK alone is insufficient.
    """
    def __init__(self, io, address):
        self.io = io
        self.address = address

    def write(self, data):
        if not 1 <= len(data) <= 12:
            raise ValueError("Maximum 12 expander bytes per transfer, below 2.5 ms firmware timeout")
        if self.io.i2c(self.address, bytes(data)) != b"":
            raise RuntimeError("Unexpected PCF8574 reply")

    def nibble(self, n, rs=0):
        val = ((n & 15) << 4) | 8 | rs
        return bytes((val, val | 4, val))

    def encode(self, value, rs=0):
        return self.nibble(value >> 4, rs) + self.nibble(value & 15, rs)

    def send(self, value, rs=0):
        self.write(self.encode(value, rs))
        if not rs and value in (1, 2):
            time.sleep(.005)

    def initialize(self):
        self.write(b"\x08")
        time.sleep(.15)
        self.write(self.nibble(3))
        time.sleep(.02)
        self.write(self.nibble(3))
        time.sleep(.005)
        self.write(self.nibble(3))
        time.sleep(.001)
        self.write(self.nibble(2))
        self.write(self.encode(0x28) + self.encode(0x08))
        self.send(1)
        self.write(self.encode(0x06) + self.encode(0x0C))

    def put(self, row, col, chars):
        data = self.encode(0x80 + row * 0x40 + col) + b"".join(self.encode(ord(c), 1) for c in chars)
        for i in range(0, len(data), 12):
            self.write(data[i:i+12])

    def address_read(self, address):
        self.send(0x80 | address)
        value = 0
        try:
            for _ in range(2):
                # Release data pins (quasi-bidirectional high), RW high, E rises after setup.
                self.write(bytes((0xFA, 0xFE)))
                value = (value << 4) | (self.io.i2c(self.address, read=1)[0] >> 4)
                self.write(b"\xFA")
        finally:
            self.write(bytes((0xFA, 0xF8, 0x08)))  # E falls, RW falls, then data outputs drive.
        return value


def fields(now):
    return [now.strftime("    %H:%M:%S    "), now.strftime("   %d/%m/%Y   ")]


def update(devices, old, new):
    # Both displays receive one wall-clock snapshot. Changed spans only; shared bus is sequential.
    for row in (0, 1):
        changed = [i for i, (a, b) in enumerate(zip(old[row], new[row])) if a != b]
        if changed:
            lo, hi = min(changed), max(changed) + 1
            for device in devices:
                device.put(row, lo, new[row][lo:hi])


def main(batch=False, lcd_class=ClockLCD):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    if batch:
        parser.add_argument("--bridge", required=True, type=int, help="Verified USB gateway node ID")
    parser.add_argument("--i2c-node", type=int, required=True)
    parser.add_argument("--parallel-node", type=int, required=True)
    parser.add_argument("--address", type=lambda x: int(x, 0), default=0x27)
    parser.add_argument("--duration", type=float, default=60, help="seconds, 0 runs until Ctrl+C")
    parser.add_argument("--allow-write", action="store_true")
    parser.add_argument("--reuse-parallel", action="store_true", help="reuse previous claims only on the documented, unchanged LCD wiring")
    args = parser.parse_args()
    if not args.allow_write:
        parser.error("Use --allow-write only with the verified wiring and PCF8574 pin mapping")
    if args.parallel_node == args.i2c_node or not all(1 <= n <= 65533 for n in (args.i2c_node, args.parallel_node)):
        parser.error("Two distinct verified node IDs are required")
    if not 8 <= args.address < 120 or args.duration < 0:
        parser.error("Invalid I2C address or duration")

    # Graceful Ctrl+C: finish any in-flight LCD byte and release I2C normally.
    stop_requested = False
    def request_stop(_signum, _frame):
        nonlocal stop_requested
        stop_requested = True
    signal.signal(signal.SIGINT, request_stop)
    import serial
    with serial.Serial(port=None, baudrate=115200, timeout=.2, write_timeout=2) as link:
        link.dtr = False
        link.rts = False
        link.port = args.port
        link.open()
        time.sleep(.8)
        link.reset_input_buffer()
        if batch:
            from nlp_batch import BatchIO
            io_i2c = BatchIO(link, args.i2c_node, args.bridge)
            io_parallel = BatchIO(link, args.parallel_node, args.bridge)
            print("Batch support:", io_i2c.supports_batch(), io_parallel.supports_batch(), flush=True)
        else:
            io_i2c = IO(link, args.i2c_node)
            io_parallel = IO(link, args.parallel_node)
        if io_i2c.version() not in (0x0800, 0x0900) or io_parallel.version() not in (0x0800, 0x0900):
            raise RuntimeError("v0.8 or v0.9 API required")
        mask = (1 << 18) | (1 << 19)
        if io_i2c.maps()["free"] & mask != mask:
            raise RuntimeError("I2C pins unavailable")
        io_i2c.configure(Bus.I2C)  # Std-mode, 100 kHz
        try:
            if args.address not in io_i2c.scan_i2c_fast():
                raise RuntimeError("Expected backpack does not ACK")
            i2c = I2CLCD(io_i2c, args.address)
            i2c.initialize()
            for address in (0x01, 0x40, 0x48):
                observed = i2c.address_read(address)
                if observed != address:
                    raise RuntimeError("LCD backpack mapping not confirmed")
            lcd = lcd_class(io_parallel, rw=2)
            lcd.initialize(reuse=args.reuse_parallel)
            devices = (i2c, lcd)
            old = fields(datetime.datetime.now())
            for dev in devices:
                dev.put(1, 3, old[1][3:13])
            now = datetime.datetime.now()
            old[0] = fields(now)[0]
            for dev in devices:
                dev.put(0, 4, old[0][4:12])
            previous_sec = int(now.timestamp())
            deadline = time.monotonic() + args.duration if args.duration else float("inf")
            print("Both displays initialized; updates share the bus", flush=True)
            while not stop_requested and time.monotonic() < deadline:
                now = datetime.datetime.now()
                sec = int(now.timestamp())
                if sec == previous_sec:
                    time.sleep(.02)
                    continue
                new = fields(now)
                start = time.monotonic()
                update(devices, old, new)
                print(f"{new[0].strip()} | cycle {time.monotonic()-start:.3f}s | "
                      f"skipped {max(0, sec-previous_sec-1)} seconds", flush=True)
                previous_sec, old = sec, new
        except KeyboardInterrupt:
            print("Clock stopped")
        finally:
            # Leave parallel GPIO claimed with E and RW low; explicit reuse/reset required.
            # Release the I2C interface; backpack retains its last latched output.
            io_i2c.release_bus(Bus.I2C)


if __name__ == "__main__":
    main()


