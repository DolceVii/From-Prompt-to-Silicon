# Reproducibility

English | [Ελληνικά](REPRODUCIBILITY_GR.md)


This repository supports evaluation of three physical ATmega nodes. Offline checks recompute published statistics and validate the software; they do not remotely reproduce electrical experiments. The current firmware is app-v31, described in the [combined profile guide](docs/COMBINED_V31_EN.md). Published physical measurements retain their original deployment versions, including app-v29 and earlier studies.

The physical evidence refers to the original deployment. The current source includes host revision 2.1.0-h3, with session-bound local requests, explicit timeout outcomes and resource-index matching. To run it, use both host scripts from the same checkout; the [current runtime](install/NLP_BUS_v31_Runtime.zip?raw=true) is separate from the archived app-v29 installer and app-v30 runtime. The additional regression tests exercise local software, not new physical measurements.

## Obtain the source and verify published evidence

Verification requires a full Git clone because historical firmware and the deployment archive are checked against their original revisions.

```sh
git clone https://github.com/DolceVii/From-Prompt-to-Silicon.git
cd From-Prompt-to-Silicon
git checkout main
git rev-parse HEAD
python -m venv .venv
```

The environment is activated with `source .venv/bin/activate` (Linux/macOS) or `.venv\Scripts\Activate.ps1` (Windows PowerShell), followed by installation of the tested serial dependency:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python tools/verify_research_artifact.py
```

The latter checks the archived datasets and pinned deployment ZIP. It does not communicate with hardware, perform OTA, edit data, or invoke the graphical report tools. Python 3.12 and pySerial 3.5 were used in the independent Linux check; the Windows release was built using the compiler version listed in the manifest.

For native C suites, the same eight source-level tests in `VERIFY_OFFLINE.ps1` can be executed on Linux with GCC:

```sh
mkdir -p build/native
for t in test_maintenance_lease test_shared_mem test_packet_trace test_twi_bus_clear test_rtc_recovery_integration test_rtc_probe_retry test_tx_queue_deadline test_phy_rate_recovery; do
  gcc -std=c11 -Itests/fake_avr "tests/$t.c" -o "build/native/$t" && "build/native/$t" || exit 1
done
```

These use fake AVR registers or portable functions; they are not cycle-accurate simulation. Windows users with Visual Studio Build Tools and the documented AVR-GCC toolchain can use `VERIFY_OFFLINE.ps1` for native and AVR build checks in a full Git checkout. Run also `python tools/verify_combined_guard.py` for the combined-profile regression, and `python tools/build_v31_runtime.py --check` to verify the current runtime package. Host tests do not constitute new physical measurements.

## Evidence for app-v29

The [48 kbit/s validation](docs/NLP_BUS_v29_Timer1_EN.md) and [extended-duration test](docs/NLP_BUS_v29_LongDuration_EN.md) are the principal physical evidence for the previous app-v29 installation, not an endurance result for app-v31. The first verified 900/900 responses; the second recorded 78,384 successful incremental USB/D8 logical communications, one recovered initial D8 failure and no final losses. The [evidence index](docs/EVIDENCE_INDEX.md) retains the earlier measurements with their original firmware versions. Source-level testing and historical datasets do not substitute for physical validation on app-v31.

## Physical setup and acquisition

- Three 16 MHz devices: Node1 ATmega328PB, Node2 ATmega328P, Node3 ATmega328PB combined trace and shared-memory profile; each has 2 KiB SRAM.
- D8 is open drain on a common 3.3 V data line with shared ground. Voltage and wiring precautions are documented in the [hardware guide](docs/HARDWARE_EN.md) and [tutorial](docs/TUTORIAL_EN.md).
- Node1 has an external DS3231 RTC (I²C); Node2 has an I²C LCD, Node3 a parallel LCD. The Flipper analyzer is an optional passive observer.
- The operating targets, previously demonstrated on app-v29, are 48 kbit/s on D8 and 500 kbaud over USB. Recovery rates are 12 kbit/s and 250 kbaud. The trace 328P firmware was compiled, not verified on the physical three-node installation.

The documented Windows setup uses the adaptive controller. Provisioning a new MCU requires initial bootloader installation and private local credentials. Provisioning and active tests require deliberate operator action, with only one serial controller active. The public release excludes the private root HEX, keys and EEPROM. Initial provisioning and historical hardware probes are not all reproducible from the public artifact alone.

The [evidence index](docs/EVIDENCE_INDEX.md) lists the available live experiment utilities, frozen datasets and analysis. Live probes require the protocol, maintenance and hardware prerequisites. The [release manifest](docs/NLP_BUS_Release_Manifest.json) identifies the pinned deployment version, firmware and data hashes, and the download checksums. Historical verification requires a full Git clone because the deployment archive lacks historical Git objects.

## Availability and limitations

The public GitHub repository contains source code, the three current v31 application HEX images and preserved v29/v30 firmware, anonymized measurements, analysis and test scripts. Full raw addressed packet bytes can contain private identifiers or credentials; only non-identifying measurement tables and selected verified broadcast waveforms are public. The archived Flipper CSVs contain the CRC results derived before anonymization, so independent CRC recomputation from those CSVs is not claimed. Physical traces and test summaries are not substitutes for raw data where raw files are unavailable.

The current technical report is available in matched [English](docs/NLP_BUS_Research_Analysis_EN.pdf) and [Greek](docs/NLP_BUS_Experimental_Report_20261225.pdf) editions. The reports distinguish the current app-v31 design from previously measured deployments. Charts are based on the recorded measurements; the Timer1 capture retains its actual waveform. The [original 47-page Greek report](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/191a8cf56ab0e418daa8148bddf23715320763e2/docs/NLP_BUS_Experimental_Report_20261225.pdf) remains in Git history. The current 56-page matched editions can be rebuilt from a full Git checkout with the [report renderer](tools/render_v29_focused_report.py), using Python, PyMuPDF 1.26.6, ReportLab 4.4.10 and Liberation Serif/Mono. The historical source PDFs are read from the pinned commit 328d5854f182144c1531717f53af26d3702e2240.

```sh
python tools/render_v29_focused_report.py --repo . --out build/v29_report
```

Data availability: The code, anonymized research data and offline verification scripts are available in the public repository at https://github.com/DolceVii/From-Prompt-to-Silicon. The experiment index identifies the recorded datasets and immutable source revisions. Raw addressed captures and provisioning secrets are not publicly distributed because they contain device identifiers or authentication material. Some hardware-run details are available as experimental summaries only, as identified in the index.
