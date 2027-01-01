# Combined app-v30 profile

English | [Ελληνικά](COMBINED_V30_GR.md)

Historical app-v30 profile. The [current app-v31 guide](COMBINED_V31_EN.md) is separate. To reproduce the original v30 build or runtime package, check out commit 99a5f23657786517f60b1e213e277d013aedb7b6. The build commands below apply to that checkout only.

The app-v30 revision separated the installation now used for development from the published app-v29 measurement deployment. Node1 and Node2 use the exact same normal application binaries as before, with the new application version recorded during authenticated OTA. Node3 uses a combined experimental ATmega328PB image. Stage 0 and Stage 1 remain unchanged. No earlier experiment is relabeled as v30.

| Node | Application image |
|---|---|
| Node1, ATmega328PB | [Normal PB](../firmware/app_atmega328pb.hex) |
| Node2, ATmega328P | [Normal P](../firmware/app_atmega328p.hex) |
| Node3, ATmega328PB | [Combined PB v30](../firmware/app_combined_atmega328pb_v30.hex) |

## Implementation

- The combined profile enables `NLP_TRACE` and `NLP_COMBINED` together. The normal application and trace-only builds retain their original code paths and binaries.
- Node3 provides the existing `mem.shared` service with parameters 2 and 32 (two 32 B blocks), and retains the separate 208 B trace storage for raw edge intervals or one decoded packet at a time. With three memory-capable nodes, the logical distributed capacity is 192 B.
- The memory wire ABI remains protocol 2.6. OPEN, READ, CAS and COPY-IN retain their bounded identity, epoch, version and retry rules. The two trace formats are unchanged.
- Raw-edge capture temporarily takes D8 away from ordinary receive decoding. In the combined profile, a new copy job returns the existing busy status while raw capture is armed or active. A new raw arm is refused while a copy job is active. Status queries and exact transaction replay retain their existing handling. Decoded-frame recording uses the normal receive path.
- A separate dispatch path limits the stack frame used by the regular handler. Compiler resource checks are not a guarantee of stack margin, timing stability or long-duration reliability in operation.

## Build and verification

Use AVR-GCC 7.3.0-atmel3.6.1-arduino7, the same version as the v29 build, in a full Git checkout:

```powershell
.\build_boot.ps1 -Trace -Combined -OutputDir build\combined
```

This opt-in build generates the six existing v29 HEX files and the combined PB v30 image. The combined HEX is restricted to ATmega328PB. A normal build without the switch generates the original profiles. The SHA-256 of the combined image is:

`de7d848d784b45b849e347a9e1a58a11c7644d9457280611f564eb43a89b57a6`

A native guard regression builds the current handler fragments against mocked PHY and UART services. Run it with GCC or Clang on Linux, or from an MSVC developer command prompt on Windows:

```sh
python tools/verify_combined_guard.py
```

This is a software regression, not evidence of physical communication. The [release manifest](NLP_BUS_Release_Manifest.json) records the current profile mapping separately from the historical firmware hashes. The archived [v29 installer](../install/NLP_BUS_2.1.0.zip?raw=true) remains the original measurement deployment, not the v30 installation. The combined image requires the existing authenticated update procedure and appropriate device identity. No duration or performance result from the prior app-v29 deployment is attributed to app-v30.
