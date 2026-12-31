# Reproducibility

English | [Ελληνικά](REPRODUCIBILITY_GR.md)


This repository supports evaluation of three physical ATmega nodes. Offline checks recompute published statistics and validate the software; they do not remotely reproduce electrical experiments. The main research and installation versions are distinguished below.

## Obtain the source and verify published evidence

Use a full Git clone (do not use a shallow clone, because historical firmware and the frozen deployment archive are verified against their original Git revisions).

```sh
git clone https://github.com/DolceVii/From-Prompt-to-Silicon.git
cd From-Prompt-to-Silicon
git checkout main
git rev-parse HEAD
python -m venv .venv
```

Activate the environment with `source .venv/bin/activate` (Linux/macOS) or `.venv\Scripts\Activate.ps1` (Windows PowerShell), then install the tested serial dependency:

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

These use fake AVR registers or portable functions; they are not cycle-accurate simulation. Windows users with Visual Studio Build Tools and the documented AVR-GCC toolchain can use `VERIFY_OFFLINE.ps1` for native and AVR build checks in a full Git checkout. Do not equate host tests with new physical measurements.

## Physical setup and acquisition

- Three 16 MHz devices: Node1 ATmega328PB, Node2 ATmega328P, Node3 ATmega328PB trace profile; each has 2 KiB SRAM.
- D8 is open drain on a common 3.3 V data line with shared ground. Follow the [hardware guide](docs/HARDWARE_EN.md) and [tutorial](docs/TUTORIAL_EN.md), including voltage and wiring precautions.
- Node1 has an external DS3231 RTC (I²C); Node2 has an I²C LCD, Node3 a parallel LCD. The Flipper analyzer is an optional passive observer.
- The demonstrated steady operating rates are 48 kbit/s on D8 and 500 kbaud over USB. Recovery rates are 12 kbit/s and 250 kbaud. The trace 328P firmware was compiled, not verified on the physical three-node installation.

Use the documented Windows setup and adaptive controller; provisioning a new MCU requires deliberate initial bootloader installation and private local credentials. Never run provisioning, a second controller or live workload probes against hardware unintentionally. The public release excludes the private root HEX, keys and EEPROM. Initial provisioning and historical hardware probes are not all reproducible from the public artifact alone.

The [evidence index](docs/EVIDENCE_INDEX.md) lists the available live experiment utilities, frozen datasets and analysis. Read the protocol, maintenance and hardware instructions before executing any live probe. For the frozen deployment ZIP, see the source revision and hashes in the [release manifest](docs/NLP_BUS_Release_Manifest.json). The ZIP retains the deployment snapshot and does not change whenever a paper dataset or document is added. Do not run its archived offline scientific verifier from the extracted ZIP: it lacks the historical Git objects and later verifier corrections. Use the full Git clone for all the checks above.

## Availability and limitations

The public GitHub repository contains source code, six firmware HEX profiles, anonymized measurements, analysis and test scripts. Full raw addressed packet bytes can contain private identifiers or credentials; only non-identifying measurement tables and selected verified broadcast waveforms are public. The archived Flipper CSVs contain the CRC results derived before anonymization, so independent CRC recomputation from those CSVs is not claimed. Physical traces and test summaries are not substitutes for raw data where raw files are unavailable.

The technical and scientific report is available in matched [English](docs/NLP_BUS_Research_Analysis_EN.pdf) and [Greek](docs/NLP_BUS_Experimental_Report_20261225.pdf) editions, each with 47 pages. Both retain the original layout, experiments, tables and figures. Charts with available source measurements are rendered in the language of each edition. The Timer1 capture retains its actual waveform, with only the annotations adjusted. The [original PDF](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/191a8cf56ab0e418daa8148bddf23715320763e2/docs/NLP_BUS_Experimental_Report_20261225.pdf) remains in Git history. Earlier rendering scripts do not automatically reproduce the later integrated pages. The journal manuscript is not part of this public artifact.

Proposed data-availability statement for the journal submission: The code, anonymized research data and offline verification scripts are available in the public repository at https://github.com/DolceVii/From-Prompt-to-Silicon. The experiment index identifies the recorded datasets and immutable source revisions. Raw addressed captures and provisioning secrets are not publicly distributed because they contain device identifiers or authentication material. Some hardware-run details are available as experimental summaries only, as identified in the index. A permanent dataset DOI has not been assigned; the submission record must provide the deposited dataset reference.
