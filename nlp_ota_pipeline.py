"""Admission-gated FW RAW transport for existing NLP-BUS gateway/bootloader.

This does NOT change the physical protocol, target authentication, or the page
commit algorithm. It deliberately refuses to proceed after ambiguous serial
admission/transmission. Use with an exclusive, clean serial connection.
"""
import time


class PipelineUncertain(RuntimeError):
    """Stop before committing: gateway delivery or serial state is uncertain."""


class PipelineTransport:
    def __init__(self, port, window=4, *, monotonic=time.monotonic,
                 tx_timeout=5.0, reply_timeout=5.0):
        if not 1 <= window <= 4:
            raise ValueError("pipeline window must be 1..4")
        self.port = port
        self.window = window
        self.monotonic = monotonic
        self.tx_timeout = tx_timeout
        self.reply_timeout = reply_timeout
        self.pending = set()
        self.reply = None
        self.matcher = None
        self.peak_pending = 0
        self.failed = False

    def _abort(self, message):
        self.failed = True
        raise PipelineUncertain(message + "; stop update, keep power on, recover with the same counter after checking the gateway")

    def _usable(self):
        if self.failed:
            self._abort("Transport is poisoned after an ambiguous failure")

    def _line(self, deadline):
        while self.monotonic() < deadline:
            try:
                line = self.port.readline().decode("ascii", errors="replace").strip()
            except Exception as exc:
                self._abort(f"Serial read failed: {type(exc).__name__}")
            if not line:
                continue
            # No automatic retry of QUEUE FULL: it is not sequence-tagged and
            # could have been emitted by unrelated network traffic.
            if (line == "QUEUE FULL" or line.startswith(("FW INVALID", "COMMAND TOO LONG",
                    "JOIN IN PROGRESS", "NLP-BUS ", "JOINING NODE "))):
                self._abort("Gateway reported " + line)
            if line.startswith("FW TX OK "):
                try:
                    seq = int(line[9:])
                except ValueError:
                    self._abort("Malformed FW TX OK")
                if seq not in self.pending:
                    self._abort("Unexpected FW TX OK (stale output or other writer)")
                self.pending.remove(seq)
                return ("tx", seq)
            if line == "FW QUEUED":
                return ("queued", None)
            if line.startswith("FW RX ") and self.matcher is not None:
                try:
                    b = bytes.fromhex(line[6:])
                except ValueError:
                    continue
                if self.matcher(b):
                    self.reply = b
                    return ("reply", None)
            # Unrelated discovery/capability output is not an acknowledgement.
        return ("timeout", None)

    def _admit(self, raw):
        self._usable()
        seq = raw[6]
        if seq in self.pending or len(self.pending) >= self.window:
            self._abort("Window or sequence collision")
        cmd = b"FW RAW " + raw.hex().upper().encode() + b"\n"
        # Gateway AVR serial RX capacity is 63 usable bytes; a line is 42.
        # Never put another line on USB until this one was parsed/admitted
        # (or demonstrably transmitted). This is not a bulk serial write.
        self.pending.add(seq)
        self.peak_pending = max(self.peak_pending, len(self.pending))
        try:
            if self.port.write(cmd) != len(cmd):
                self._abort("Short serial write")
        except PipelineUncertain:
            raise
        except Exception as exc:
            self._abort(f"Serial write failed: {type(exc).__name__}")
        end = self.monotonic() + self.tx_timeout
        while True:
            event, value = self._line(end)
            if event == "queued" or (event == "tx" and value == seq):
                # TX OK for this exact seq also proves admission if QUEUED
                # was lost. Serial output preserves gateway line ordering.
                return
            if event == "timeout":
                self._abort(f"No gateway admission for seq={seq}")

    def _drain(self, *, until_room=False):
        end = self.monotonic() + self.tx_timeout
        while self.pending and (not until_room or len(self.pending) >= self.window):
            event, _ = self._line(end)
            if event == "timeout":
                self._abort("Missing FW TX OK for admitted frame(s)")
            if event == "queued":
                self._abort("Unexpected FW QUEUED without an admission request")

    def send_bursts(self, raws):
        """Send immutable, distinct frames and return only after all TX OK.

        Application-level receipt is separately verified by QUERY bitmap and
        by the authenticated page commit. A missing target burst is repaired
        by the caller using fresh sequence numbers, never by assuming TX OK
        was a target acknowledgement.
        """
        self._usable()
        if self.pending:
            self._abort("Previous batch not drained")
        for raw in raws:
            self._drain(until_room=True)
            self._admit(raw)
        self._drain()

    def send_control(self, raw, matcher, *, retries=4, finish=False, progress=print):
        """Serialize every control frame; retry target ACK only after TX OK."""
        self._usable()
        if self.pending:
            self._abort("Control attempted before burst drain")
        self.matcher = matcher
        try:
            for attempt in range(retries):
                self.reply = None
                self._admit(raw)
                self._drain()
                end = self.monotonic() + (2.0 if finish else self.reply_timeout)
                while self.reply is None:
                    event, _ = self._line(end)
                    if event == "queued":
                        self._abort("Unexpected FW QUEUED while waiting for target")
                    if event == "timeout":
                        break
                if self.reply is not None:
                    return self.reply
                if attempt + 1 < retries:
                    progress(f"Target ACK retry seq={raw[6]}, attempt={attempt+2} (gateway TX confirmed)")
            self._abort(f"Target ACK timeout for seq={raw[6]}")
        finally:
            self.matcher = None
            self.reply = None
