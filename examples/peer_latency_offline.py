#!/usr/bin/env python3
"""Run the exact mocked three-node benchmark only after explicit mock confirmation."""
import argparse,pathlib,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-mock-only",action="store_true",help="No physical GPIO, no USB, no firmware upload")
    args=p.parse_args()
    if not args.confirm_mock_only:p.error("Explicit mock-only confirmation required")
    exe=ROOT/"work"/"peer_test.exe"
    if not exe.is_file():p.error("Compile mock harness first: python work/extract_peer.py then cmd /c work/run_peer_native.cmd")
    print("OFFLINE MODEL: no COM; no hardware GPIO; no bootloader access",flush=True)
    subprocess.run([str(exe)],cwd=ROOT,check=True)
if __name__=="__main__":main()
