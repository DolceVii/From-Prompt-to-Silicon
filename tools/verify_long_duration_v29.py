"""Recompute the anonymized long-duration v29 controller series, without hardware."""
import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs/NLP_BUS_v29_LongDuration_20261231.csv"
SHA256 = "276306c37bef78fb49625a3c4d4e8b1447316deb447bbca0435580ea79659bed"


def verify(path=DATA):
    path = Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Long-duration test dataset SHA-256 mismatch")
    with path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 978
    elapsed = [Decimal(r["elapsed_s"]) for r in rows]
    gaps = [b - a for a, b in zip(elapsed, elapsed[1:])]
    assert elapsed[0] == 0 and elapsed[-1] == Decimal("29311.133")
    assert min(gaps) > 0 and max(gaps) == Decimal("30.008")
    for key, final in {
        "usb_success_delta": 26128,
        "d8_success_delta": 52256,
        "usb_final_loss": 0,
        "d8_final_loss": 0,
        "d8_initial_loss": 1,
        "d8_recovered": 1,
    }.items():
        values = [int(r[key]) for r in rows]
        assert values[0] == 0 and values[-1] == final
        assert all(a <= b for a, b in zip(values, values[1:]))
    for key, value in {
        "nodes_present": 3,
        "bus_baud": 48000,
        "usb_baud": 500000,
        "generation": 1,
        "requalifications": 0,
        "degraded": 0,
    }.items():
        assert all(int(r[key]) == value for r in rows)
    first_failure_s = next(
        r["elapsed_s"] for r in rows if int(r["d8_initial_loss"])
    )
    assert Decimal(first_failure_s) == Decimal("3720.174")
    last_p95 = [Decimal(rows[-1][f"node{i}_p95_ms"]) for i in range(1, 4)]
    assert last_p95 == [Decimal("4.403"), Decimal("40.001"), Decimal("42.028")]
    total = int(rows[-1]["usb_success_delta"]) + int(rows[-1]["d8_success_delta"])
    assert total == 78384
    return {
        "snapshots": len(rows),
        "duration_s": float(elapsed[-1]),
        "maximum_rounded_sample_gap_s": float(max(gaps)),
        "successful_communications": total,
        "initial_d8_failures": 1,
        "recovered_d8_failures": 1,
        "final_losses": 0,
        "last_rolling_p95_ms": list(map(float, last_p95)),
        "verified_sha256": SHA256,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
