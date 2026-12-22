#!/usr/bin/env python3
"""Windows PC metrics on two NLP-BUS v0.8 16x2 LCDs.

I2C: CPU load and physical RAM load; parallel: disk capacity used and uptime.
Uses Windows counters without third-party packages beyond pyserial.
No CPU temperature is inferred from unsupported sensor providers.
"""
import argparse
import ctypes
from ctypes import wintypes
import math
import os
import pathlib
import shutil
import signal
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from nlp_io import IO, Bus
from examples.dual_lcd_clock import I2CLCD, ClockLCD


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
    ] + [(name, ctypes.c_ulonglong) for name in (
        "total", "available", "totalPage", "availablePage",
        "totalVirtual", "availableVirtual", "availableExt",
    )]


def cpu_load(previous, current):
    idle, kernel, user = (end - start for start, end in zip(previous, current))
    total = kernel + user  # Windows kernel time includes idle time.
    if min(idle, kernel, user) < 0 or total <= 0 or idle > total:
        return None
    return round(100 * (total - idle) / total)


def used_capacity(used, total):
    return round(100 * used / total) if 0 <= used <= total and total > 0 else None


def metric_text(value):
    return "N/A" if value is None else f"{value:3d}%"


def format_rows(cpu, ram, disk, uptime_minutes, disk_label):
    days, rem = divmod(uptime_minutes, 1440)
    hours, minutes = divmod(rem, 60)
    # A shorter long-uptime representation avoids overflowing the 16-column LCD.
    uptime = f"UP {days}d {hours:02d}h {minutes:02d}m" if days < 1000 else f"UP {days}d {hours:02d}h"
    label = disk_label if len(disk_label) <= 3 else "DSK"
    lines = [
        [f"CPU: {metric_text(cpu)}", f"RAM: {metric_text(ram)}"],
        [f"{label}: {metric_text(disk)} used".replace("::", ":"), uptime],
    ]
    return [[line[:16].ljust(16) for line in monitor] for monitor in lines]


class WindowsMetrics:
    def __init__(self, disk):
        if os.name != "nt":
            raise RuntimeError("This example requires Windows")
        self.disk = disk
        # Derive a compact display label; never assume the selected volume is C:.
        drive = pathlib.Path(disk).drive.rstrip(":")
        self.disk_label = drive if len(drive) == 1 else "DSK"
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.GetSystemTimes.argtypes = [ctypes.POINTER(wintypes.FILETIME)] * 3
        self.kernel.GetSystemTimes.restype = wintypes.BOOL
        self.kernel.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(MemoryStatus)]
        self.kernel.GlobalMemoryStatusEx.restype = wintypes.BOOL
        self.kernel.GetTickCount64.argtypes = []
        self.kernel.GetTickCount64.restype = ctypes.c_ulonglong
        self.previous = self.cpu_ticks()

    def cpu_ticks(self):
        times = [wintypes.FILETIME() for _ in range(3)]
        if not self.kernel.GetSystemTimes(*(ctypes.byref(t) for t in times)):
            raise ctypes.WinError(ctypes.get_last_error())
        return tuple((t.dwHighDateTime << 32) | t.dwLowDateTime for t in times)

    def sample(self):
        ticks = self.cpu_ticks()
        cpu = cpu_load(self.previous, ticks)
        self.previous = ticks
        memory = MemoryStatus()
        memory.dwLength = ctypes.sizeof(memory)
        if not self.kernel.GlobalMemoryStatusEx(ctypes.byref(memory)):
            raise ctypes.WinError(ctypes.get_last_error())
        d = shutil.disk_usage(self.disk)
        return {
            "cpu": cpu,
            "ram": int(memory.dwMemoryLoad),
            "disk": used_capacity(d.used, d.total),
            "uptime_minutes": self.kernel.GetTickCount64() // 60000,
        }


def update(devices, old, new):
    # Each display has different content; send only edited contiguous spans.
    for index, device in enumerate(devices):
        for row in (0, 1):
            changed = [i for i, (a, b) in enumerate(zip(old[index][row], new[index][row])) if a != b]
            if changed:
                lo, hi = min(changed), max(changed) + 1
                device.put(row, lo, new[index][row][lo:hi])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True)
    parser.add_argument("--i2c-node", type=int, required=True)
    parser.add_argument("--parallel-node", type=int, required=True)
    parser.add_argument("--address", type=lambda x: int(x, 0), default=0x27)
    parser.add_argument("--disk", default=os.environ.get("SystemDrive", "C:") + "\\",
                        help="Directory on the Windows volume to measure (capacity, not I/O activity)")
    parser.add_argument("--duration", type=float, default=60, help="seconds, 0 until Ctrl+C")
    parser.add_argument("--interval", type=float, default=3, help="seconds between completed updates")
    parser.add_argument("--allow-write", action="store_true")
    parser.add_argument("--reuse-parallel", action="store_true")
    args = parser.parse_args()
    if not args.allow_write:
        parser.error("Use --allow-write only with the verified wiring and PCF8574 mapping")
    if args.parallel_node == args.i2c_node or not all(1 <= n <= 65533 for n in (args.i2c_node, args.parallel_node)):
        parser.error("Two distinct verified node IDs are required")
    if (not 8 <= args.address < 120 or not math.isfinite(args.duration) or args.duration < 0
            or not math.isfinite(args.interval) or args.interval <= 0):
        parser.error("Invalid I2C address, duration or interval")
    if os.name != "nt":
        parser.error("This example requires Windows")

    metrics = WindowsMetrics(args.disk)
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
        io_i2c, io_parallel = IO(link, args.i2c_node), IO(link, args.parallel_node)
        if io_i2c.version() not in (0x0800, 0x0900) or io_parallel.version() not in (0x0800, 0x0900):
            raise RuntimeError("v0.8 or v0.9 API required")
        mask = (1 << 18) | (1 << 19)
        if io_i2c.maps()["free"] & mask != mask:
            raise RuntimeError("I2C pins unavailable")
        io_i2c.configure(Bus.I2C)
        try:
            if args.address not in io_i2c.scan_i2c_fast():
                raise RuntimeError("Expected backpack does not ACK")
            i2c = I2CLCD(io_i2c, args.address)
            i2c.initialize()
            for address in (0x01, 0x40, 0x48):
                if i2c.address_read(address) != address:
                    raise RuntimeError("LCD backpack mapping not confirmed")
            lcd = ClockLCD(io_parallel, rw=2)
            lcd.initialize(reuse=args.reuse_parallel)
            devices = i2c, lcd
            old = format_rows(**metrics.sample(), disk_label=metrics.disk_label)
            for i, device in enumerate(devices):
                for row in (0, 1):
                    device.put(row, 0, old[i][row].rstrip())
            deadline = time.monotonic() + args.duration if args.duration else float("inf")
            print("Both displays initialized (CPU temperature not measured)", flush=True)
            while not stop_requested and time.monotonic() < deadline:
                next_sample = time.monotonic() + args.interval
                while not stop_requested and time.monotonic() < min(next_sample, deadline):
                    time.sleep(.05)
                if stop_requested or time.monotonic() >= deadline:
                    break
                values = metrics.sample()
                new = format_rows(**values, disk_label=metrics.disk_label)
                update(devices, old, new)
                old = new
                print(values, flush=True)
        finally:
            # Release I2C, leave the parallel LCD output claims configured.
            io_i2c.release_bus(Bus.I2C)


if __name__ == "__main__":
    main()
