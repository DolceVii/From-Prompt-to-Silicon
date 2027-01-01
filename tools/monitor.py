"""Passively record PHY test output without sending bus commands."""
import argparse
import re
import time

FRAME = re.compile(r"^(RX|TX) ([123]) (\d+) (\d+) (\d+)$")

class Monitor:
    def __init__(self):
        self.hello = set()
        self.pending = {}
        self.results = {}
        self.collisions = 0

    def feed(self, line, now):
        match = FRAME.fullmatch(line)
        if not match:
            if line.startswith("COLLISION "):
                self.collisions += 1
            return
        _, kind, source, dest, seq = match.groups()
        kind, source, dest, seq = map(int, (kind, source, dest, seq))
        self.pending = {k: t for k, t in self.pending.items() if now - t < 5}
        if kind == 1 and dest == 255:
            self.hello.add(source)
        elif kind == 2:
            self.pending[source, dest, seq] = now
        elif kind == 3:
            key = (dest, source, seq)
            if key in self.pending:
                self.pending.pop(key)
                pair = (dest, source)
                self.results[pair] = self.results.get(pair, 0) + 1

    def missing(self, nodes=(1, 2, 3), minimum=3):
        return [(a, b) for a in nodes for b in nodes
                if a != b and self.results.get((a, b), 0) < minimum]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    parser.add_argument("--baud", type=int, default=57600)
    parser.add_argument("--seconds", type=float, default=90)
    parser.add_argument("--minimum", type=int, default=3)
    args = parser.parse_args()
    import serial
    monitor = Monitor()
    with serial.Serial(args.port, args.baud, timeout=0.25) as port:
        start = time.monotonic()
        while time.monotonic() - start < args.seconds:
            line = port.readline().decode("ascii", "replace").strip()
            if line:
                print(line, flush=True)
                monitor.feed(line, time.monotonic())
    print("HELLO:", sorted(monitor.hello))
    for a in (1, 2, 3):
        for b in (1, 2, 3):
            if a != b:
                print(f"{a} -> {b}: {monitor.results.get((a,b),0)} PING/PONG")
    missing = monitor.missing(minimum=args.minimum)
    print("Missing:", missing, "Local collisions:", monitor.collisions)
    return 1 if missing or monitor.hello != {1,2,3} else 0

if __name__ == "__main__":
    raise SystemExit(main())
