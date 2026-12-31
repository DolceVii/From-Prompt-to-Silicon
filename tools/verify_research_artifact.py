"""Run offline research-data checks, including historically pinned artifacts."""
import hashlib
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
    "verify_overnight_v29.py",
    "verify_release.py",
)


def verify():
    manifest = json.loads((ROOT / "docs/NLP_BUS_Release_Manifest.json").read_text())
    for item in (manifest["unified_report"], manifest["windows_package"], manifest["v29_overnight"]):
        digest = hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest()
        if digest != item["sha256"]:
            raise ValueError("SHA-256 mismatch: " + item["path"])
    for script in CHECKS:
        subprocess.run([sys.executable, str(ROOT / "tools" / script)], cwd=ROOT, check=True)
    print(f"{len(CHECKS)}/{len(CHECKS)} offline evidence checks passed.")


if __name__ == "__main__":
    verify()
