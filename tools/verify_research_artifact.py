"""Run offline research-data checks, including historically pinned artifacts."""
import csv
import hashlib
from collections import Counter
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKS = (
    "verify_research_data.py",
    "verify_v26_data.py",
    "verify_v27_data.py",
    "verify_v28_data.py",
    "verify_e14_data.py",
    "verify_e21_data.py",
    "verify_final_v28_data.py",
    "verify_long_duration_v29.py",
    "verify_release.py",
)


def verify_v29_timer1():
    """Check public derived frame counts and host counters, not raw CRC bytes."""
    directory = ROOT / "experiments/flipper-analyzer/data"
    comparison = json.loads((directory / "V29_48_host_comparison.json").read_text())
    summary = json.loads((directory / "V29_48_full_summary.json").read_text())
    with (directory / "V29_48_full_frames.csv").open(newline="", encoding="utf-8") as file:
        frames = list(csv.DictReader(file))
    requests = comparison["requests"]
    assert len(requests) == 900 and all(r["host_ok"] for r in requests)
    assert [r["sequence"] for r in requests] == list(range(1, 901))
    assert Counter(r["node"] for r in requests) == {2: 450, 3: 450}
    assert len(frames) == comparison["frame_count"] == summary["records"] == 2290
    assert all(int(r["crc_valid"]) == 1 and int(r["rate_bps"]) == 48000 for r in frames)
    assert Counter(r["opcode"] for r in frames) == summary["opcode_counts"]
    assert sum(int(r["rtc_pair"]) for r in frames) == summary["matched_rtc_pairs"] == 148
    counts = Counter(r["opcode"] for r in frames)
    assert counts["0x20"] == counts["0xA0"] == 900
    matching = comparison["comparison"]
    for field in ("host_requests", "host_verified", "observed_requests", "observed_responses"):
        assert matching[field] == 900
    assert not matching["missing_host_verified"] and not matching["additional_observed_responses"]
    assert matching["repeated_requests"] == matching["repeated_responses"] == 0
    usb = json.loads((directory / "V29_gateway_USB_host_stress.json").read_text())
    assert usb["local_usb_verified"] == 1071
    for block in comparison["blocks"] + usb["blocks"]:
        assert len(block["before"]) == len(block["after"]) == 3
        for before, after in zip(block["before"], block["after"]):
            for field in ("bus_crc", "stop_errors", "tx_late"):
                assert before[field] == after[field]
    print("v29: 900 host records, 2290 derived frame rows and USB stress counters verified.")


def verify():
    manifest = json.loads((ROOT / "docs/NLP_BUS_Release_Manifest.json").read_text())
    report = manifest["unified_report"]
    for item in (report, report["english_edition"], manifest["windows_package"], manifest["v29_long_duration"]):
        digest = hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest()
        if digest != item["sha256"]:
            raise ValueError("SHA-256 mismatch: " + item["path"])
    original_pdf = subprocess.check_output(
        ["git", "show", f'{report["source_commit"]}:{report["path"]}'],
        cwd=ROOT,
    )
    if hashlib.sha256(original_pdf).hexdigest() != report["original_sha256"]:
        raise ValueError("Original report SHA-256 mismatch")
    dataset = manifest["v29_long_duration"]
    pinned_csv = subprocess.check_output(
        ["git", "show", f'{dataset["source_commit"]}:{dataset["path"]}'],
        cwd=ROOT,
    )
    if hashlib.sha256(pinned_csv).hexdigest() != dataset["sha256"]:
        raise ValueError("Pinned long-duration dataset SHA-256 mismatch")
    for path, digest in manifest.get("host_maintenance", {}).get("source_sha256", {}).items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError("Host maintenance source SHA-256 mismatch: " + path)
    print("Both current PDF editions, the pinned original report and long-duration dataset verified.")
    for script in CHECKS:
        subprocess.run([sys.executable, str(ROOT / "tools" / script)], cwd=ROOT, check=True)
    verify_v29_timer1()
    print(f"{len(CHECKS)+1}/{len(CHECKS)+1} offline evidence checks passed.")


if __name__ == "__main__":
    verify()
