"""Build the portable Windows host package for already-provisioned nodes."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "install/NLP_BUS_v31_Runtime.zip"
MODULES = ("adaptive_link nlpctl nlp_agent updater maintenance mailbox_io "
           "issuer_ledger chaskey speed_probe node_health queue_diagnostics "
           "rtc_time nlp_shared_mem nlp_trace nlp_packet_trace monitor rtc_monitor").split()
FILES = ["LICENSE", "NOTICE_EN.md", "NOTICE.md", "licenses/CC-BY-4.0.txt",
         "CITATION.cff", "RUN_ADAPTIVE.cmd", "requirements.txt",
         "firmware/app_atmega328pb_v31.hex", "firmware/app_atmega328p_v31.hex",
         "firmware/app_combined_atmega328pb_v31.hex"]
FILES += [f"tools/{name}.py" for name in MODULES]
README = """# NLP-BUS app-v31 runtime
Host source 2.1.0-h3. For already provisioned, compatible nodes.
Install Python 3 and run SETUP_RUNTIME.cmd, then RUN_ADAPTIVE.cmd.
Normal PB: Node1. Normal P: Node2. Combined PB: Node3.
The original code is MIT-licensed. Linked AVR-LibC firmware notices are in
NOTICE_EN.md and NOTICE.md. Research datasets are not included in this package.
No private provisioning keys are included. Use the existing authenticated
maintenance procedure with the correct image and a fresh authorized version.
The full source, bootloader, build instructions and measurement evidence are at
https://github.com/DolceVii/From-Prompt-to-Silicon

# Εκτέλεση NLP-BUS app-v31
Λογισμικό υπολογιστή 2.1.0-h3, για ήδη προετοιμασμένους συμβατούς κόμβους.
Εγκατάσταση Python 3, εκτέλεση SETUP_RUNTIME.cmd και μετά RUN_ADAPTIVE.cmd.
Κανονικό PB: Node1. Κανονικό P: Node2. Συνδυασμένο PB: Node3.
Ο αρχικός κώδικας διατίθεται με MIT. Οι άδειες του συνδεδεμένου AVR-LibC
περιλαμβάνονται στα NOTICE.md και NOTICE_EN.md. Δεν περιλαμβάνονται δεδομένα μετρήσεων.
Δεν περιλαμβάνονται ιδιωτικά κλειδιά. Η συντήρηση χρησιμοποιεί την υπάρχουσα
διαδικασία ελέγχου γνησιότητας, τη σωστή εικόνα και νέα εγκεκριμένη έκδοση.
"""
SETUP = "@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\npython -m pip install -r requirements.txt\r\nif errorlevel 1 exit /b 1\r\npython -m serial.tools.list_ports -v\r\n"

def archive():
    entries = {name: (ROOT / name).read_bytes() for name in FILES}
    entries.update({"README.md": README.encode(), "SETUP_RUNTIME.cmd": SETUP.encode()})
    inventory = {name: hashlib.sha256(data).hexdigest() for name, data in entries.items()}
    entries["RUNTIME_SHA256.json"] = (json.dumps(inventory, indent=2, sort_keys=True) + "\n").encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, (2027, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data, compresslevel=9)
    return output.getvalue()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = archive()
    if args.check:
        if OUT.read_bytes() != data:
            raise SystemExit("Runtime package does not match the current sources")
    else:
        OUT.write_bytes(data)
    print(hashlib.sha256(data).hexdigest(), len(data), OUT.name)

if __name__ == "__main__":
    main()
