# NLP-BUS | From Prompt to Silicon

English | [Ελληνικά](README_GR.md)


**Georgios Kourtidis**

NLP-BUS (Neural Language Protocol Bus) is an experimental communication and cooperative computing architecture for resource-constrained microcontrollers. The current firmware revision is **app-v30** on three 16 MHz ATmega328P/PB devices with 2 KiB SRAM per node. Node1 and Node2 use the unchanged normal application binaries, and Node3 uses the combined experimental profile. The published physical measurements below refer to the distinct 2.1.0 / app-v29 deployment. A shared, open-drain 3.3 V data line (D8) allows the nodes to discover services and initiate transactions without continuous host supervision.

## Current architecture

- **Communication and discovery:** asynchronous 8N1 byte transmission carries protocol frames up to 162 B, with an 11 B node identifier and CRC-16. The application uses bounded transmission queues, collision detection, retries and recovery to the safe rate. The demonstrated operating rates are 48 kbit/s on D8 and 500 kbaud over USB.
- **Autonomous cooperation:** a node can assign a defined TinyML prediction job to another node. The worker produces the result locally and returns it over D8, without the computer carrying the task result. This is a bounded service architecture, not arbitrary remote code execution.
- **Distributed shared SRAM:** Each storage node holds two 32 B regions. The measured v29 deployment has two storage nodes (128 B); with the combined v30 profile on Node3, the available logical capacity is 192 B. Version-checked conditional writes (CAS), direct peer copying and bounded transaction identity protect against stale writes and support recovery of lost acknowledgements. The memory is volatile. Node3 retains a separate 208 B digital recording area in the combined profile. Raw-edge capture and an active local copy job are mutually exclusive.
- **Local prediction and time:** a fixed-point logistic regression model estimates delivery probability for a selected rate. The host qualifies rates using actual exchanges. The DS3231 RTC on Node1 supplies a shared software time reference; the remaining nodes can use it for their LCDs.
- **Diagnostics and recovery:** digital edge and decoded-frame recording, CRC and timing counters, bounded retries and I²C recovery. A Flipper Zero may be connected as an independent passive observer. Digital capture does not replace analogue signal measurements.
- **Firmware updates and host software:** the protected Stage 0 validates authenticated application and Stage 1 images; Stage 1 starts the verified application. OTA maintenance is coordinated by the host. The adaptive controller, typed command-line interface and external agent adapter expose the supported services, including D4 GPIO output/blinking and 16×2 LCD operation. Firmware authentication is separate from application traffic, which is not encrypted or cryptographically authenticated.

The contribution is the combination of these mechanisms within the resource limits of the tested microcontrollers. It does not claim individual mechanism novelty, universal reliability, or superiority over other protocols.

The host revision 2.1.0-h2 binds each CLI mailbox request to the active controller session and a monotonic expiry. Expired requests and requests for a previous session are rejected before dispatch. During resource discovery, responses must also carry the requested resource index. Legacy local requests are accepted only while fresh (at most 30 s, not older than the session). A timeout after claim leaves an unknown outcome, so a state-changing command must not be repeated without checking state. The firmware and command handling of the pinned 2.1.0 measurement deployment remain unchanged. Source comments are in English.

## Physical validation of app-v29

| Experiment | Measured result |
|---|---|
| 48 kbit/s D8, 500 kbaud USB, all three applications running v29 (146.969 s) | 900/900 verified requests and responses, 2,290 stored CRC-valid frames observed by Flipper Zero, no recorded CRC, stop-bit or late-compare errors |
| Extended-duration test (approximately 8 hours, 978 snapshots) | 78,384 successful USB/D8 logical communications (26,128 USB and 52,256 D8), one initial D8 failure recovered, no recorded final losses, three nodes present in every snapshot |

These results apply only to the tested three-node installation and its workloads. The extended-duration run does not independently validate every service throughout the entire period, and its counters are not continuous electrical measurements. Prior matched CAS, TinyML, RTC, OTA and endurance experiments remain in the [evidence index](docs/EVIDENCE_INDEX.md) under their actual firmware revisions. They are not presented as new v29 measurements.

## Documentation and downloads

- [Reproducibility guide](REPRODUCIBILITY.md): exact versions, offline tests, hardware prerequisites and experiment boundaries.
- [Experimental data and evidence](docs/EVIDENCE_INDEX.md): machine-readable results, archived measurement summaries and analysis code.
- [Technical and scientific report (PDF, English)](docs/NLP_BUS_Research_Analysis_EN.pdf) | [Ελληνικά (PDF)](docs/NLP_BUS_Experimental_Report_20261225.pdf).
- [Installation and hardware instructions](docs/README_EN.md): wiring, build, operation, protocol and maintenance.
- [Combined app-v30 profile](docs/COMBINED_V30_EN.md), source and build instructions.
- [Current Windows runtime (app-v30)](install/NLP_BUS_v30_Runtime.zip?raw=true).
- [Archived Windows package for reproducing the app-v29 measurements](install/NLP_BUS_2.1.0.zip?raw=true).

## Repository layout

| Directory | Contents |
|---|---|
| `src/` | Application, physical layer, bootloader and protocol implementation |
| `firmware/` | Six preserved v29 firmware profiles and the combined v30 PB image, with hashes and scope in the release manifest |
| `tools/`, `tests/` | Host utilities, analysis, data verifiers and offline tests |
| `ml/` | Measured training data, fixed-point regression model and historical challenger |
| `docs/` | Technical documentation, research data, figures and experiment index |
| `experiments/flipper-analyzer/` | Passive independent digital observation, captures and historical analyzer versions |
| `install/` | Windows deployment package |

![Experimental prototype with synchronized LCDs and oscilloscope](docs/media/nlp-bus-oscilloscope-20261228.jpg)

[Additional prototype photographs and video](docs/media/) and the [separate Flipper Analyzer repository](https://github.com/DolceVii/NLP-BUS-Flipper-Analyzer).

## Citation and license

**Project reference:** Georgios Kourtidis, *From Prompt to Silicon (NLP-BUS)*, measurement deployment 2.1.0 / app-v29. [Citation metadata](CITATION.cff).

The original software and associated documentation are distributed under the [MIT license](LICENSE). The author’s original public research data, plots, photographs and media are available under [CC BY 4.0](licenses/CC-BY-4.0.txt). The [license and attribution notice](NOTICE_EN.md) explains the separate terms for data, media and third-party material. The [bibliography](docs/BIBLIOGRAPHY_EN.md) and [evidence index](docs/EVIDENCE_INDEX.md) connect scientific claims to their sources.

A separate [D8 Flipper application transfer example](experiments/d8-flipper-fap/README.md) documents a 15,768-byte FAP transferred over D8 with authenticated chunks and identical SHA-256 readback. The USB connection prepared the receiver and verified execution, not the FAP payload. This example used a mixed v29/v30 installation and is not an all-v30 endurance test.
