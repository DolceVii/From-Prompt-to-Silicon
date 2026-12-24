#!/usr/bin/env python3
"""NLP-BUS v0.9 bounded Agent IO batching. Fallback to v0.8 via IO."""
import collections
import dataclasses
import time
from enum import IntEnum
from nlp_io import IO, Op, Bus, crc8
from nlp_upload import crc16

OPEN, DATA, COMMIT, QUERY, RESULT, READ, BYTES = range(69, 76)
SEMANTIC = 76
FEATURE_SPARSE_SCAN = 0x800
FEATURE_STROBE = 0x1000
FEATURE_SEMANTIC = 0x400
FEATURE_SEMANTIC_QUERY = 0x2000
FEATURE_COMPACT_RESOURCES = 0x4000
FEATURE_TYPED_SCALAR = 0x8000
FEATURE_TYPED_GROUP = 0x10000
FEATURE_PEER_PROFILE = 0x20000
FEATURE_PEER_DIRECTORY = 0x40000
GROUP_OPERATION = 12
SCALAR_GPIO = 0
SCALAR_ADC10 = 1
SCALAR_OPERATION = 11
COMPACT_SUPPORTED_PINS = 0xFDEFC
SEMANTIC_QUERY_MARKER = 1
FEATURE_TINYML = 0x04000000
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
    SPARSE = 9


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


def compact_stream(steps):
    """Typed stream dictionaries interleaved with normal four-byte GPIO steps."""
    out=bytearray()
    for step in steps:
        if not isinstance(step,dict):
            out.extend(compact([step]));continue
        fields={"port","mask","strobe","width_us","gap_us","values"}
        if set(step)!=fields:raise ValueError("Invalid strobe fields")
        a,b,p,w,g=(step[k] for k in ("port","mask","strobe","width_us","gap_us"))
        values=step["values"]
        if (any(type(x)!=int for x in (a,b,p,w,g)) or not 0<=a<=2 or not 1<=b<=255
                or not 2<=p<20 or p==8 or not 1<=w<=255 or not 0<=g<=255
                or ((p>>3)==a and b & (1<<(p&7))) or not isinstance(values,(list,tuple))
                or not 1<=len(values)<=25 or any(type(v)!=int or not 0<=v<=255 or v&~b for v in values)
                or len(values)*(w+g)>8000):raise ValueError("Invalid strobe operation")
        out.extend((0x72,a,b,p,w,g,len(values),*values))
    if not 1<=len(out)<=32:raise ValueError("Compact stream requires 1..32 bytes")
    return bytes(out)

def scalar_header(pin, scalar_type):
    """Canonical on-chip typed read intent. No implicit pin claims."""
    if type(pin) is not int or not 2 <= pin <= 19 or pin in (8,13):
        raise ValueError("Invalid scalar pin")
    if type(scalar_type) is not int or scalar_type not in (SCALAR_GPIO,SCALAR_ADC10) or (scalar_type==SCALAR_ADC10 and pin<14):
        raise ValueError("Invalid scalar type/pin")
    return bytes((SEMANTIC_QUERY_MARKER,SCALAR_OPERATION,pin,scalar_type))

def decode_scalar(reply,pin,scalar_type):
    scalar_header(pin,scalar_type)
    value=(reply.bitmap<<8)|(reply.error&255)
    if reply.status!=Status.SPARSE or reply.size!=(pin|(scalar_type<<5)) or value>(1 if scalar_type==SCALAR_GPIO else 1023):
        raise BatchUncertain("Malformed typed scalar result; no physical value established")
    return value

def group_header(group, mask):
    """Typed ordered GPIO group sample. All requested pins must already be claimed."""
    if type(group) is not int or not 0 <= group <= 2 or type(mask) is not int or not 1 <= mask <= 255:
        raise ValueError("Invalid group/mask")
    if (mask << (8*group)) & ~COMPACT_SUPPORTED_PINS:
        raise ValueError("Group contains a reserved pin")
    return bytes((SEMANTIC_QUERY_MARKER,GROUP_OPERATION,group,mask))


def decode_group(reply,group,mask):
    group_header(group,mask)
    value=reply.error&255
    if reply.status!=Status.SPARSE or reply.size!=group or reply.bitmap!=mask or value&~mask:
        raise BatchUncertain("Malformed typed group result; no physical value established")
    return value


class BatchIO(IO):
    """Fast client for a verified bridge and target. One serial client at a time."""
    def __init__(self, serial, node, bridge):
        super().__init__(serial, node)
        if not 1 <= bridge <= 65533:
            raise ValueError("Verified bridge ID required")
        self.bridge = bridge
        self._batch_supported = None
        self.target_features=None
        self._semantic_supported = False
        self._semantic_query_supported = False
        self._compact_resources_supported = False
        self._scalar_supported = False
        self._group_supported = False
        self._scalar_poisoned = False
        self._sparse_supported = False
        self._strobe_supported = False
        self.semantic_mode = "auto"
        self._next_ticket = None
        self._seq = 0
        self._inbox = collections.deque(maxlen=32)

    def supports_batch(self):
        if self._batch_supported is None:
            gateway = self if self.node == self.bridge else IO(self.ser, self.bridge)
            features = [io.call(Op.MAP, 6) if io.version() == API_BATCH else 0
                        for io in ((self,) if gateway is self else (gateway, self))]
            if any(type(f) is not int or not 0<=f<=0xffffffff for f in features):raise ValueError("Invalid advertised feature mask")
            self._batch_supported = all(f & FEATURE_BATCH for f in features)
            target_features = features[-1]
            self.target_features=target_features
            self._semantic_query_supported = self._batch_supported and (target_features & (FEATURE_SEMANTIC|FEATURE_SEMANTIC_QUERY)) == (FEATURE_SEMANTIC|FEATURE_SEMANTIC_QUERY)
            native_semantic = all(f & FEATURE_SEMANTIC for f in features)
            self._semantic_supported = self._batch_supported and (self._semantic_query_supported or native_semantic)
            self._sparse_supported = self._semantic_supported and bool(target_features & FEATURE_SPARSE_SCAN)
            self._compact_resources_supported = self._semantic_query_supported and bool(target_features & FEATURE_COMPACT_RESOURCES)
            self._scalar_supported = self._semantic_query_supported and bool(target_features & FEATURE_TYPED_SCALAR)
            self._group_supported = self._semantic_query_supported and bool(target_features & FEATURE_TYPED_GROUP)
            self._strobe_supported = self._batch_supported and bool(target_features & FEATURE_STROBE)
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

    def _output(self, ticket, size, *, strict_padding=False):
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
        if strict_padding and any(result[size:]):raise BatchUncertain('Nonzero padding in advisory result')
        return bytes(result[:size])

    def supports_scalar(self):
        return self.supports_batch() and self._scalar_supported

    def supports_group(self):
        return self.supports_batch() and self._group_supported

    def supports_compact_resources(self):
        """Explicitly negotiated compact snapshot; never a cached pin-state view."""
        return (self.supports_batch() and self._compact_resources_supported
                and self.semantic_mode not in ("batch", "basic"))

    def _scalar_exchange(self, raw, ticket):
        # Never resend into an unconfirmed gateway queue. A lost result may
        # retry only the exact frame after the prior TX acknowledgement.
        for attempt in range(2):
            try:
                self._transmit(raw)
            except (TimeoutError,RuntimeError,OSError) as exc:
                self._scalar_poisoned=True
                raise BatchUncertain("Typed scalar TX uncertain; inspect/recover gateway, no retry") from exc
            try:
                return self._result(raw,ticket)
            except ValueError as exc:
                self._scalar_poisoned=True
                raise BatchUncertain("Malformed typed scalar response") from exc
            except TimeoutError as exc:
                if attempt:
                    self._scalar_poisoned=True
                    raise BatchUncertain("Typed scalar outcome unavailable after exact retry") from exc
        raise AssertionError("Unreachable scalar exchange")

    def scalar_read(self,pin,scalar_type=SCALAR_GPIO):
        """Typed chip operation 11: read existing claim, never configure or write.
        Caller must have operator-confirmed ownership, firmware validates mode.
        ADC10 is intentionally NOT an implicit claim; existing scope's adc_sample
        remains legacy claim/read/release.
        """
        return self._typed_read(scalar_header(pin,scalar_type),self.supports_scalar,lambda reply:decode_scalar(reply,pin,scalar_type))

    def group_read(self,group,mask):
        """Typed operation 12: ascending reads of already claimed pins; no write/claim.
        Returns a mask of bits read high. Does NOT promise simultaneous samples.
        """
        return self._typed_read(group_header(group,mask),self.supports_group,lambda reply:decode_group(reply,group,mask))

    def _typed_read(self,suffix,probe,decode):
        if self._scalar_poisoned:raise BatchUncertain("Prior scalar uncertainty; operator recovery required")
        if not probe():raise ValueError("Target does not advertise required typed read capability")
        for attempt in range(2):
            if self._next_ticket is None:
                ready=self._scalar_exchange(self._frame(QUERY,0),0)
                if ready.status!=Status.READY or not ready.ticket or ready.size or ready.bitmap or ready.error:
                    raise RuntimeError("Invalid scalar ticket readiness")
                self._next_ticket=ready.ticket
            ticket=self._next_ticket;self._next_ticket=None
            reply=self._scalar_exchange(self._frame(QUERY,ticket,suffix),ticket)
            if reply.status==Status.STALE and not (reply.size or reply.bitmap or reply.error) and attempt==0:
                # Explicit rejection. Refresh the actual feature profile before
                # issuing any new typed op after a possible target reset.
                self._batch_supported=None
                if not probe():raise ValueError("Target typed read feature disappeared after STALE")
                continue
            if reply.status!=Status.SPARSE:
                if reply.status not in (Status.INVALID,Status.BUSY,Status.STALE):self._scalar_poisoned=True
                raise BatchUncertain(f"Typed scalar rejected/unavailable: {reply.status.name}")
            try:value=decode(reply)
            except BatchUncertain:
                self._scalar_poisoned=True;raise
            self._next_ticket=(ticket+1)&0xffffffff or 1
            return value
        raise BatchUncertain("Typed scalar ticket rejected")

    def read(self,pin):
        if self._scalar_poisoned:raise BatchUncertain("Prior scalar uncertainty; operator recovery required")
        if self.supports_scalar():return self.scalar_read(pin,SCALAR_GPIO)
        return super().read(pin)

    def semantic_read(self, operation):
        """One typed read-only request; no OPEN or separate COMMIT. Ticket remains unique."""
        if operation not in (6, 8) or not self.supports_batch() or not self._semantic_supported:
            raise ValueError("Semantic operation unsupported by bridge/target")
        compact_scan = operation == 6 and self._sparse_supported and self.semantic_mode != "basic"
        if self.semantic_mode == "compact" and operation == 6 and not compact_scan:
            raise ValueError("Compact scan unavailable")
        compact_resources = operation == 8 and self._compact_resources_supported and self.semantic_mode != "basic"
        header = bytes((0, 9 if compact_scan else 10 if compact_resources else operation, 0, 0))
        for attempt in range(2):
            if self._next_ticket is None:
                self._ready()
            ticket = self._next_ticket
            raw = (self._frame(QUERY, ticket, bytes((SEMANTIC_QUERY_MARKER,)) + header[1:])
                   if self._semantic_query_supported else self._frame(SEMANTIC, ticket, header))
            try:
                reply = self._exchange(raw, ticket)
            except (TimeoutError, RuntimeError) as exc:
                try:
                    reply = self._exchange(self._frame(QUERY, ticket), ticket)
                except (TimeoutError, RuntimeError):
                    raise BatchUncertain("Semantic outcome unavailable; no automatic replay under new ticket") from exc
            self._next_ticket = None
            if reply.status == Status.SPARSE:
                if compact_resources:
                    packed = reply.size | (reply.bitmap << 8) | ((reply.error & 255) << 16)
                    mode, mask = packed >> 20, packed & 0xFFFFF
                    if mode > 10 or bool(mode) != bool(mask) or mask & ~(COMPACT_SUPPORTED_PINS | (1 << 13)) or (mask & (1 << 13) and mode != 8):
                        raise BatchUncertain("Malformed compact resource bitmap")
                    modes = [mode if mask & (1 << pin) else 0 for pin in range(20)]
                    self._next_ticket = (ticket + 1) & 0xFFFFFFFF or 1
                    return COMPACT_SUPPORTED_PINS.to_bytes(4,"big") + bytes(4) + bytes(modes[p] | (modes[p+1] << 4) for p in range(0,20,2))
                if not compact_scan:
                    raise BatchUncertain("Unexpected compact scan reply")
                slots = [reply.size, reply.bitmap, reply.error]
                addresses = [a for a in slots if a]
                if (slots != addresses + [0]*(3-len(addresses)) or addresses != sorted(set(addresses))
                        or any(not 8 <= a <= 119 for a in addresses)):
                    raise BatchUncertain("Malformed compact address list")
                bits = bytearray(14)
                for a in addresses: bits[(a-8)//8] |= 1 << ((a-8)%8)
                self._next_ticket = (ticket + 1) & 0xFFFFFFFF or 1
                return bytes(bits)
            if reply.status == Status.DONE:
                expected = 14 if operation == 6 else 18
                if reply.size not in ((10, expected) if compact_resources else (expected,)) or reply.bitmap:
                    raise BatchUncertain("Malformed semantic result")
                self._next_ticket = (ticket + 1) & 0xFFFFFFFF or 1
                data = self._output(ticket, reply.size)
                if compact_resources and reply.size == 10:
                    modes = [(data[p//2] >> (4*(p&1))) & 15 for p in range(20)]
                    if any(mode > 10 or (mode and not COMPACT_SUPPORTED_PINS & (1 << pin) and not (pin == 13 and mode == 8)) for pin,mode in enumerate(modes)):
                        self._next_ticket = None
                        raise BatchUncertain("Malformed compact resource modes")
                    data = COMPACT_SUPPORTED_PINS.to_bytes(4,"big") + bytes(4) + data
                return data
            if reply.status == Status.STALE and attempt == 0:
                # Explicit stale result; only these side-effect-free reads may be reissued.
                continue
            if reply.status == Status.IO_ERROR:
                raise OSError(f"Peripheral status {reply.error}")
            raise BatchUncertain(f"Semantic read rejected or unavailable: {reply.status.name}")
        raise BatchUncertain("Semantic ticket rejected")

    def batch(self, operation, data=b"", a=0, b=0):
        data = bytes(data)
        if not self.supports_batch():
            raise RuntimeError("Fast batch API is not supported on both bridge and target")
        if operation not in (*range(1,9),13,14) or len(data) > MAX_PAYLOAD or not 0 <= a <= 255 or not 0 <= b <= 255:
            raise ValueError("Invalid batch header")
        if operation in (6, 8) and not data and not a and not b and self.semantic_mode != "batch":
            if self._semantic_supported:return self.semantic_read(operation)
            if self.semantic_mode in ("basic", "compact"):raise ValueError("Requested semantic mode unavailable")
        if operation==14 and (not self.target_features & FEATURE_TINYML or len(data)!=4 or a or b):raise ValueError("TinyML feature absent or malformed request")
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
                if operation==14:
                    # Exact firmware OP14 completion is one result byte, one input fragment, no error.
                    if reply.size!=1 or reply.bitmap!=1 or reply.error:raise BatchUncertain("Malformed TinyML completion")
                    return self._output(ticket,1,strict_padding=True)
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

    def tinyml_predict(self, values):
        """Experimental advisory classifier; exactly four signed int8 values."""
        if not isinstance(values,(list,tuple)) or len(values)!=4 or any(type(v) is not int or not -128<=v<=127 for v in values):
            raise ValueError("Four signed int8 features required")
        if not self.supports_batch() or not self.target_features & FEATURE_TINYML:
            raise RuntimeError("TinyML is not advertised by target")
        raw=self.batch(14,bytes(v & 255 for v in values))
        if raw not in (b"\x00",b"\x01"):
            raise BatchUncertain("Malformed TinyML result")
        return raw[0]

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
        return dict(node=self.node, api_version=API_BATCH, features=self.target_features, fast_batch=True,
                    semantic_fast=self._semantic_supported,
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

    def set_semantic_mode(self, mode):
        """Explicit benchmark override for read-only mode; cannot invent features."""
        if mode not in ("auto", "batch", "basic", "compact"):
            raise ValueError("Invalid semantic mode")
        self.semantic_mode = mode

    def supports_strobe(self):
        return self.supports_batch() and self._strobe_supported

    def strobe_sequence(self, steps):
        """Atomically validated stream with ordinary GPIO steps and bounded strobe blocks."""
        if not self.supports_strobe():
            raise ValueError("Strobed stream not supported on bridge and target")
        return self.batch(1, compact_stream(steps))

    def sequence(self, steps):
        steps = list(steps)
        if not self.supports_batch():
            # Only legacy-compatible operations and the original eight-step bound.
            return super().sequence(steps)
        return self.batch(1, compact(steps))
