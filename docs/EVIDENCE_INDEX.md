# Research evidence index

English | [Ελληνικά](EVIDENCE_INDEX_GR.md)


The following index links measured results to the public supporting artifacts. Historical tests retain their original firmware revisions. The current repository contains the app-v31 implementation; this does not retroactively change the historical measurements.

## Controlled D8 measurement on app-v30

[Controlled D8 broadcast pulse capture](NLP_BUS_v30_D8_Pulse_Capture_20270101.json): Node3 measured 62 digital edges at 48 kbit/s using Timer1 at 16 MHz (62.5 ns per tick). The decoded anonymous broadcast V30 matched the expected frame and CRC 0x04FF. This is a separate controlled capture, not the FAP transfer or an extended-duration result.

## Measurements on the app-v29 deployment

These two datasets directly concern the measured app-v29 application. The pre-fix comparison contained in the timing study is separately identified as v28.

| Evidence | Public data and analysis | Interpretation and boundaries |
|---|---|---|
| v29 timing correction | [Host comparison](../experiments/flipper-analyzer/data/V29_48_host_comparison.json), [2,290 anonymized frame rows](../experiments/flipper-analyzer/data/V29_48_full_frames.csv), [post-fix USB stress](../experiments/flipper-analyzer/data/V29_gateway_USB_host_stress.json), [pre-fix pulse image](../experiments/flipper-analyzer/media/nlp-bus-v28-timer1-wrap.png), [analysis](NLP_BUS_v29_Timer1_EN.md) | 900 verified responses, 2,290 recorded CRC-valid frames. Pre-fix UART/RTC stress counts and diagnostic waveform are available as summary/image, not a full public raw capture. |
| v29 long-duration test (approximately 8 hours) | [978 controller snapshots](NLP_BUS_v29_LongDuration_20261231.csv), [measurement summary](NLP_BUS_v29_LongDuration_EN.md), [verifier](../tools/verify_long_duration_v29.py) | 78,384 incremental successful communications, one recovered D8 failure, zero terminal losses, all three nodes at each sampled instant. LCD counts, absolute timestamps and cumulative start/end counts are summary-only; the last P95 values are rolling-window values, not pooled across the run. |


A separate [D8 Flipper application transfer example](../experiments/d8-flipper-fap/README.md) documents a 15,768-byte FAP transferred over D8 with authenticated chunks and identical SHA-256 readback. The USB connection prepared the receiver and verified execution, not the FAP payload. This example used a mixed v29/v30 installation and is not an all-v30 endurance test.

## Earlier mechanism-level experiments

The following datasets retain their original revisions and measurement boundaries. Model training and selected verification runs support the implementation, but they are not new physical measurements of app-v29.

| Evidence | Public data and analysis | Interpretation and boundaries |
|---|---|---|
| Communication rate and recovery, v25 and earlier | [E1-E5 results](NLP_BUS_Research_Results_20261226.json), [10,900 request rows](NLP_BUS_Research_Trials_20261226.csv), [trial manifest](NLP_BUS_Research_Trial_Manifest_20261226.json), [verifier](../tools/verify_research_data.py), [analysis](NLP_BUS_Research_Analysis_EN.md) | Qualification and rate recovery in the specific setup; failed and unfinished tests are retained. |
| OTA, rejoin and lease, v26/v27 | [E07/E08](NLP_BUS_E07_E08_Validation_20261226.json), [E09](NLP_BUS_E09_Validation_20261226.json), [v26 verifier](../tools/verify_v26_data.py), [v27 verifier](../tools/verify_v27_data.py), [boot/maintenance](MAINTENANCE_EN.md) | 621 accepted and verified candidate-page commands (207 per node), not a count of physical Flash write cycles. Bounded queue and stack checks. The v27 stack audit is bound to the historical v27 HEX. The public code excludes private provisioning keys. |
| Shared SRAM and peer interaction, v28 | [E11/E13](NLP_BUS_E11_E13_Validation_20261226.json), [verifier](../tools/verify_v28_data.py), [E19/E20](NLP_BUS_Review_Validation_20261226.json), [analysis](NLP_BUS_Review_Validation_EN.md), [peer service](PEER_EN.md) | 128 B distributed across two owners; CAS rejects stale version writes. Peer execution is useful for autonomy, not measured speed superiority. |
| ACK recovery and transaction identity, v28 | [E21](NLP_BUS_E21_Recovery_20261226.json), [E21b](NLP_BUS_E21b_Identity_20261226.json), [probe](../tools/e21_recovery_probe.py), [verifier](../tools/verify_e21_data.py), [architecture analysis](ARCHITECTURE_EVIDENCE_EN.md) | 48 + 32 transactions. Selected ACKs were withheld at the host after correct reception, not electrically corrupted on D8. Same-identity recovery without duplicate writes is bounded by the implemented transaction cache. |
| Link prediction and logistic regression | [Training and validation measurements](../ml/link_measurements.csv), [model](../ml/link_model.json), [generator](../tools/train_link_model.py), [E14 data](NLP_BUS_E14_Validation_20261226.json), [analysis](NLP_BUS_E14_Analysis_EN.md), [verifier](../tools/verify_e14_data.py), [E20 comparison](NLP_BUS_Review_Validation_20261226.json) | 568 training packets across 12 rates from 12 to 100 kbit/s, plus 600 separate validation packets at 48 kbit/s only. E14 matched workload and held-out comparisons. No demonstrated general superiority; host shadow training did not deploy a new MCU model. |
| RTC synchronization and recovery | [RTC recovery data](NLP_BUS_RTC_Recovery_20261225.json), [waveforms and recovery](NLP_BUS_Waveforms_Recovery_20261226.json), [RTC guide](RTC_EN.md), [native tests](../tests/RTC_RECOVERY_TESTS_EN.md) | Software frame-completion timestamp is not a UTC precision edge measurement. SCL release pulse counts are not analog waveforms. |
| Digital trace and packet analysis | [trace data](NLP_BUS_Waveforms_Recovery_20261226.json), [trace guide](TRACE_EN.md), [Flipper experiment](../experiments/flipper-analyzer/README_EN.md), [Flipper data](../experiments/flipper-analyzer/data/) | Raw digital timing and selected broadcast CRCs are independently decodable; anonymized addressed frame summaries do not preserve full raw bytes. Digital input capture is not analog signal analysis. |
| v28 150-minute system validation | [151 sampled observations, checks and summary](NLP_BUS_v28_Final_150min_20261226.json), [historical manifest](NLP_BUS_v28_Release_Manifest_20261226.json), [verifier](../tools/verify_final_v28_data.py), [report section](NLP_BUS_v28_Final_150min_EN.md) | 23,652 successful USB/D8 logical communications (7,884 USB and 15,768 D8); 16,962 successful peer jobs; 280 recovered initial failures; 124 memory checks; minimum reported stack watermark 286 B. No recorded terminal loss or detected reset in this run. |

## Immutable provenance and citation

These commits are public, immutable Git object references. A dataset reference includes its author, title, revision or year and corresponding URL. The release manifest identifies the pinned deployment version and current file checksums.

| Artifact | Immutable reference |
|---|---|
| v27 trace firmware used by E09 | [v27 commit](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/1a711284fe56b06b89653f3c29f314be32d6fabe) |
| v28 architecture and CAS E21/E21b | [v28 research commit](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/8f66e9ee758883a52b3fbd914d6fcf3d582c3033) |
| v29 Timer1 firmware and measurements | [v29 fix commit](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/235fd50473f180e9753359befa0ce9ef208e3e1e) |
| v29 Windows deployment snapshot | [release commit](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/151e173a160d3beedd594c6c742bd2616f8c1e05) |
| v29 long-duration test dataset | [dataset commit](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/1406a702189a50e8c734bf2ecaadba70ec2ae67a/docs/NLP_BUS_v29_LongDuration_20261231.csv) |
| Original 47-page Greek technical PDF | [historical report commit](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/191a8cf56ab0e418daa8148bddf23715320763e2) |
| Current matched technical reports | [Greek](NLP_BUS_Experimental_Report_20261225.pdf), [English](NLP_BUS_Research_Analysis_EN.pdf) |

Reproducibility is tied to the exact Git commit of the evaluation. The [reproducibility guide](../REPRODUCIBILITY.md) documents the verification procedure.

The author’s original public evidence is available under [CC BY 4.0](../licenses/CC-BY-4.0.txt). Third-party rights remain unchanged. Attribution: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS.
