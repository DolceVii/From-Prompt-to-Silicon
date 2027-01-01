# NLP-BUS | From Prompt to Silicon

English | [Ελληνικά](README_GR.md)


**Georgios Kourtidis**

NLP-BUS (Neural Language Protocol Bus) is an experimental communication and cooperative computing architecture for resource-constrained microcontrollers. The prototype connects three 16 MHz ATmega328P/PB devices, each with 2 KiB SRAM, over a shared 3.3 V open-drain data line. Nodes can discover services and initiate transactions without continuous host supervision.

The research studies the integration of bounded communication queues, autonomous peer services, versioned shared memory, local link reliability estimation, digital diagnostics, coordinated firmware updates and network time synchronization on the same small devices. It does not claim that the individual mechanisms are novel or that this implementation outperforms other protocols under equivalent workloads.

## Experimental evidence

| Experiment | Measured result |
|---|---|
| v28 endurance, 150 min | 23,652 successful USB/D8 logical communications (7,884 USB and 15,768 D8), 16,962 completed peer jobs, 280 recovered initial failures, no recorded final host losses |
| E21/E21b, v28 | 80 transactions (64 with the first successful acknowledgement deliberately hidden from the host, 16 controls without concealment). All 32 acknowledgements in the identity-preserving recovery arms were recovered, and none of the 80 transactions produced a duplicate write. |
| E14, v28 | 768 matched workload requests, no final losses; no demonstrated TinyML policy superiority |
| v29 Timer1 correction | 900/900 verified host responses; 2,290 valid frames independently observed by Flipper Zero |
| v29 long-duration test (approximately 8 hours) | 78,384 successful USB/D8 communications; one recovered initial D8 failure, no recorded final losses |

These results are for the tested three-node installation. They are not universal reliability, latency or scalability guarantees. The [evidence index](docs/EVIDENCE_INDEX.md) maps each experiment to its data, implementation, offline verification and limitations.

## Documentation and downloads

- [Reproducibility guide](REPRODUCIBILITY.md): exact versions, offline tests, hardware prerequisites and experiment boundaries.
- [Experimental data and evidence](docs/EVIDENCE_INDEX.md): machine-readable results, archived measurement summaries and analysis code.
- [Technical and scientific report (PDF, English)](docs/NLP_BUS_Research_Analysis_EN.pdf) | [Ελληνικά (PDF)](docs/NLP_BUS_Experimental_Report_20261225.pdf).
- [Installation and hardware instructions](docs/README_EN.md): wiring, build, operation, protocol and maintenance.
- [Windows installation archive, 2.1.0 / app-v29](install/NLP_BUS_2.1.0.zip?raw=true).

## Repository layout

| Directory | Contents |
|---|---|
| `src/` | Application, physical layer, bootloader and protocol implementation |
| `firmware/` | Six validated or compiled firmware profiles, with hashes and coverage in the release manifest |
| `tools/`, `tests/` | Host utilities, analysis, data verifiers and offline tests |
| `ml/` | Measured training data, fixed-point regression model and historical challenger |
| `docs/` | Technical documentation, research data, figures and experiment index |
| `experiments/flipper-analyzer/` | Passive independent digital observation, captures and historical analyzer versions |
| `install/` | Windows deployment package |

![Experimental prototype with synchronized LCDs and oscilloscope](docs/media/nlp-bus-oscilloscope-20261228.jpg)

[Additional prototype photographs and video](docs/media/) and the [separate Flipper Analyzer repository](https://github.com/DolceVii/NLP-BUS-Flipper-Analyzer).

## Citation and license

**Project reference:** Georgios Kourtidis, *From Prompt to Silicon (NLP-BUS)*, version 2.1.0 / app-v29. [Citation metadata](CITATION.cff).

The code is provided under the [MIT license](LICENSE). See [NOTICE](NOTICE_EN.md) for attribution and third-party components. Research data and media are provided as supporting evidence; the code license does not automatically specify separate reuse terms for all data or media.
