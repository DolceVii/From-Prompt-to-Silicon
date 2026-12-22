#!/usr/bin/env python3
"""NLP-BUS v0.9 bounded Agent IO batching. Fallback to v0.8 via IO."""
import collections
import dataclasses
import time
from enum import IntEnum
from nlp_io import IO, Op, Bus, crc8
from nlp_upload import crc16

OPEN, DATA, COMMIT, QUERY, RESULT, READ, BYTES = range(69, 76)
FEATURE_BATCH = 0x200
API_BATCH = 0x0900
MAX_PAYLOAD = 32


class Status(IntEnum):
    READY = 0
    OPENED = 1
    MISSING = 2
    DONE = 3
    INVALID = 4
    BUSY = 5
    STALE = 6
    IO_ERROR = 7
    UNKNOWN = 8


class BatchUncertain(RuntimeError):
    """The transaction may have executed. Do not retry under a new ticket."""


@dataclasses.dataclass(frozen=True)
class Result:
    ticket: int
    status: Status
    size: int
    bitmap: int
    error: int


def frame(kind, src, dst, seq, payload):
    if not (1 <= src <= 65533 and 1 <= dst <= 65533 and 0 <= seq <= 255 and len(payload) == 8):
        raise ValueError("Invalid batch frame")
    raw = src.to_bytes(2, "big") + bytes((2, kind)) + dst.to_bytes(2, "big") + bytes((seq,)) + payload
    return raw + crc16(raw).to_bytes(2, "big")


def parse(raw):
    if len(raw) != 17 or raw[2] != 2 or crc16(raw[:15]) != int.from_bytes(raw[15:], "big"):
        raise ValueError("Invalid batch response CRC")
    return int.from_bytes(raw[:2], "big"), int.from_bytes(raw[4:6], "big"), raw[3], raw[6], raw[7:15]


def decode_result(payload):
    return Result(int.from_bytes(payload[:4], "big"), Status(payload[4]), payload[5], payload[6],
                  int.from_bytes(payload[7:8], "big", signed=True))


def compact(steps):
    """Encode validated pin operations. Opcode 33 = local high pulse (us 1..255)."""
    out = bytearray()
    for step in steps:
        if len(step) != 4 or any(type(v) not in (int, Op) or not 0 <= int(v) <= 255 for v in step):
            raise ValueError("Each sequence step consists of four bytes")
        op, a, b, c = map(int, step)
        if op == Op.WRITE and 2 <= a <= 19 and b == 0 and c in (0, 1):
            out.append(a | (c << 5))
        elif op == Op.READ and 2 <= a <= 19 and b == c == 0:
            out.append(0x40 | a)
        elif op == Op.PORT and a in (0, 1, 2):
            out.extend((0x60 + a, b, c))
        elif op == Op.PORT and a in (128, 129, 130) and c == 0:
            out.extend((0x63 + a - 128, b))
        elif op == 32 and a == 0 and (b << 8 | c) <= 2000:
            out.extend((0x70, b, c))
        elif op == 33 and 2 <= a <= 19 and b == 0 and c > 0:
            out.extend((0x71, a, c))
        else:
            raise ValueError("Unsupported compact sequence operation")
    if not 1 <= len(out) <= MAX_PAYLOAD:
        raise ValueError("Compact sequence requires 1..32 encoded bytes")
    return bytes(out)


class BatchIO(IO):
    """Fast client for a verified bridge and target. One serial client at a time."""
    def __init__(self, serial, node, bridge):
        super().__init__(serial, node)
        if not 1 <= bridge <= 65533:
            raise ValueError("Verified bridge ID required")
        self.bridge = bridge
        self._batch_supported = None
        self._next_ticket = None
        self._seq = 0
        self._inbox = collections.deque(maxlen=32)

    def supports_batch(self):
        if self._batch_supported is None:
            gateway = self if self.node == self.bridge else IO(self.ser, self.bridge)
            self._batch_supported = all(io.version() == API_BATCH and io.call(Op.MAP, 6) & FEATURE_BATCH
                                        for io in (gateway, self))
        return self._batch_supported

    def _new_seq(self):
        self._seq = (self._seq + 1) & 255
        return self._seq

    def _frame(self, kind, ticket, suffix=b"", seq=None):
        sequence = self._new_seq() if seq is None else seq
        if not 0 <= ticket <= 0xFFFFFFFF or len(suffix) > 4:
            raise ValueError("Invalid batch ticket/payload")
        return frame(kind, self.bridge, self.node, sequence,
                     ticket.to_bytes(4, "big") + suffix.ljust(4, b"\0"))

    def _line(self):
        line = self.ser.readline().decode("ascii", "replace").strip()
        if line.startswith("IO RX "):
            try:
                parsed = parse(bytes.fromhex(line[6:]))
            except ValueError:
                return ""
            if parsed[0] == self.node and parsed[1] == self.bridge and parsed[2] in (RESULT, BYTES):
                self._inbox.append(parsed)
        return line

    def _transmit(self, raw):
        self.ser.write(b"IO RAW " + raw.hex().upper().encode("ascii") + b"\n")
        self.ser.flush()
        end = time.monotonic() + 2.5
        expected = f"IO TX OK {raw[6]}"
        while time.monotonic() < end:
            line = self._line()
            if line == expected:
                return
            if line in ("QUEUE FULL", "IO INVALID", "JOIN IN PROGRESS"):
                raise RuntimeError(line)
        raise TimeoutError("Bridge has not confirmed transmission")

    def _take(self, predicate, timeout):
        end = time.monotonic() + timeout
        while True:
            for i, item in enumerate(self._inbox):
                if predicate(item):
                    del self._inbox[i]
                    return item
            if time.monotonic() >= end:
                raise TimeoutError("No matching batch response")
            self._line()

    def _result(self, raw, ticket, timeout=2.5):
        _, _, _, _, payload = self._take(
            lambda f: f[2] == RESULT and f[3] == raw[6]
            and (int.from_bytes(f[4][:4], "big") == ticket or ticket == 0),
            timeout)
        return decode_result(payload)

    def _exchange(self, raw, ticket):
        # The same exact frame and ticket can be retried safely. A COMMIT cannot
        # be retried under a new ticket; the target caches outcomes until timeout.
        failure = None
        for _ in range(2):
            try:
                self._transmit(raw)
                return self._result(raw, ticket)
            except TimeoutError as exc:
                failure = exc
        raise failure

    def _ready(self):
        reply = self._exchange(self._frame(QUERY, 0), 0)
        if reply.status != Status.READY or not reply.ticket:
            raise RuntimeError(f"Batch endpoint not ready: {reply.status.name}")
        self._next_ticket = reply.ticket

    def _open(self, header):
        if self._next_ticket is None:
            self._ready()
        for attempt in range(2):
            ticket = self._next_ticket
            reply = self._exchange(self._frame(OPEN, ticket, header), ticket)
            if reply.status == Status.OPENED:
                self._next_ticket = (ticket + 1) & 0xFFFFFFFF or 1
                return ticket
            if reply.status == Status.STALE and attempt == 0:
                # This is explicitly rejected before any bytes or side effects.
                self._ready()
                continue
            raise RuntimeError(f"Batch open rejected: {reply.status.name}")
        raise RuntimeError("Cannot open a batch")

    def _data(self, ticket, data, missing):
        for slot in range((len(data) + 3) // 4):
            if not missing & (1 << slot):
                continue
            raw = self._frame(DATA, ticket, data[slot*4:slot*4+4], seq=slot)
            # DATA has no target ACK. Exact duplicate fragments are harmless.
            for attempt in range(2):
                try:
                    self._transmit(raw)
                    break
                except TimeoutError:
                    if attempt:
                        raise

    def _output(self, ticket, size):
        if not 0 <= size <= MAX_PAYLOAD:
            raise RuntimeError("Invalid batch result size")
        result = bytearray()
        for slot in range((size + 3) // 4):
            def matches(f):
                return f[2] == BYTES and f[3] == slot and int.from_bytes(f[4][:4], "big") == ticket
            try:
                data = self._take(matches, .25)
            except TimeoutError:
                # The initial burst may be incomplete; request only this cached fragment.
                try:
                    self._transmit(self._frame(READ, ticket, seq=slot))
                    data = self._take(matches, 2.5)
                except (TimeoutError, RuntimeError) as exc:
                    raise BatchUncertain("Committed but cached output unavailable") from exc
            result.extend(data[4][4:])
        return bytes(result[:size])

    def batch(self, operation, data=b"", a=0, b=0):
        data = bytes(data)
        if not self.supports_batch():
            raise RuntimeError("Fast batch API is not supported on both bridge and target")
        if not 1 <= operation <= 8 or len(data) > MAX_PAYLOAD or not 0 <= a <= 255 or not 0 <= b <= 255:
            raise ValueError("Invalid batch header")
        header = bytes((len(data), operation, a, b))
        ticket = self._open(header)
        bitmap = (1 << ((len(data) + 3)//4)) - 1
        missing = bitmap
        committed = False
        for attempt in range(4):
            self._data(ticket, data, missing)
            raw = self._frame(COMMIT, ticket, crc16(header + data).to_bytes(2, "big"))
            committed = True
            try:
                reply = self._exchange(raw, ticket)
            except (TimeoutError, RuntimeError) as exc:
                # Query the SAME ticket, never restart an uncertain transaction.
                try:
                    reply = self._exchange(self._frame(QUERY, ticket), ticket)
                except (TimeoutError, RuntimeError):
                    raise BatchUncertain("Commit outcome unknown; do not retry under a new ticket") from exc
            if reply.status == Status.DONE:
                return self._output(ticket, reply.size)
            if reply.status in (Status.MISSING, Status.OPENED):
                if reply.bitmap & ~bitmap:
                    raise BatchUncertain("Invalid fragment bitmap")
                missing = bitmap ^ reply.bitmap
                continue
            if reply.status == Status.IO_ERROR:
                raise OSError(f"Peripheral status {reply.error}")
            if reply.status == Status.INVALID:
                raise RuntimeError("Batch rejected without retry")
            raise BatchUncertain(f"Commit outcome: {reply.status.name}; do not retry under a new ticket")
        if committed:
            raise BatchUncertain("Batch incomplete; do not retry under a new ticket")
        raise RuntimeError("Batch incomplete")

    def xfer(self, bus, data=b"", arg=0, read=0):
        if not self.supports_batch():
            return super().xfer(bus, data, arg, read)
        return self.batch(int(bus) + 1, data, arg, read)

    def scan_i2c_fast(self):
        if not self.supports_batch():
            return super().scan_i2c_fast()
        bits = self.batch(6)
        if len(bits) != 14:
            raise RuntimeError("Invalid scan bitmap")
        return [i+8 for i in range(112) if bits[i>>3] & (1 << (i&7))]

    def resources(self):
        if not self.supports_batch():
            return super().resources()
        raw = self.batch(8)
        if len(raw) != 18:
            raise RuntimeError("Invalid resource snapshot")
        supported = int.from_bytes(raw[:4], "big")
        named = int.from_bytes(raw[4:8], "big")
        modes = [((raw[8 + p//2] >> (4*(p&1))) & 15) for p in range(20)]
        claimed = sum(1 << p for p, mode in enumerate(modes) if mode)
        labels = {0:"FREE", 1:"INPUT", 2:"PULLUP", 3:"OUTPUT", 4:"OPEN_DRAIN", 5:"PWM",
                  6:"ADC", 7:"I2C", 8:"SPI", 9:"ONEWIRE", 10:"UART"}
        pins = [dict(pin=p, label=f"A{p-14}" if p>=14 else f"D{p}",
                     status="CLAIMED" if mode or named&(1<<p) else "RESERVED" if not supported&(1<<p) else "FREE",
                     mode=labels.get(mode,"UNKNOWN"), adc=p>=14, pwm=p in (3,5,6,9,10,11))
                for p,mode in enumerate(modes)]
        return dict(node=self.node, api_version=API_BATCH, features=0x3FF, fast_batch=True,
                    pins=pins, maps=dict(free=supported&~(named|claimed), raw_claimed=claimed, named_claimed=named),
                    i2c_pins=[18,19], spi_pins=[10,11,12,13], usb_uart=[0,1], nlp_bus=8)

    def search_onewire(self, max_devices=32):
        if not self.supports_batch():
            return super().search_onewire(max_devices=max_devices)
        if not 1 <= max_devices <= 64:
            raise ValueError("Bounded device count required")
        previous=b"";seen=[]
        for _ in range(max_devices):
            data=self.batch(7,previous)
            if not data:
                return seen
            if len(data)!=9 or not data[0] or crc8(data[:7])!=data[7] or data[8]>64:
                raise RuntimeError("Invalid 1-Wire ROM or CRC")
            rom=data[:8]
            if rom in seen:
                raise RuntimeError("Duplicate 1-Wire ROM")
            seen.append(rom)
            if data[8]==0:
                return seen
            previous=data
        raise RuntimeError("1-Wire discovery limit reached")

    def sequence(self, steps):
        steps = list(steps)
        if not self.supports_batch():
            # Only legacy-compatible operations and the original eight-step bound.
            return super().sequence(steps)
        return self.batch(1, compact(steps))
