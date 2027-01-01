# NLP-BUS documentation

English | [Ελληνικά](README.md)


[Reproducibility guide](../REPRODUCIBILITY.md) and [Research evidence index](EVIDENCE_INDEX.md).

The current firmware revision is **app-v30**. Node1 and Node2 use the unchanged normal PB/P application binaries, and Node3 uses the [combined profile](COMBINED_V30_EN.md) with shared SRAM and a separate trace area. The current host source includes [2.1.0-h2](AGENT_EN.md). The architecture combines discovery, direct peer jobs, versioned shared SRAM, RTC, local TinyML, digital diagnostics and authenticated OTA. [Home](../README.md).

The app-v29 firmware images, measurement evidence and [archived Windows package](../install/NLP_BUS_2.1.0.zip?raw=true) are retained for reproducibility. That archive is the measurement deployment, not the current [v30 Windows runtime](../install/NLP_BUS_v30_Runtime.zip?raw=true).

## 1. Installation and operation

- [Installation tutorial](TUTORIAL_EN.md), [hardware](HARDWARE_EN.md), [AI adapter](AGENT_EN.md) and [tool schema](AI_TOOLS.json).
- [Current bootloader and wire protocol](BOOT_PROTOCOL_DRAFT_EN.md), [maintenance and OTA](MAINTENANCE_EN.md) and [security model](SECURITY_MODEL_EN.md).
- [CPU cooperation and shared SRAM](PEER_EN.md), [RTC](RTC_EN.md), [digital trace](TRACE_EN.md), [TinyML](TINYML_EN.md).
- [Current manifest](NLP_BUS_Release_Manifest.json) | [Bibliography](BIBLIOGRAPHY_EN.md).

## 2. Published app-v29 validation

- [Timer1 correction and hardware validation](NLP_BUS_v29_Timer1_EN.md).
- [v29 long-duration test (approximately 8 hours)](NLP_BUS_v29_LongDuration_EN.md), [978 snapshots CSV](NLP_BUS_v29_LongDuration_20261231.csv) and [verifier](../tools/verify_long_duration_v29.py).
- [Technical report (English PDF)](NLP_BUS_Research_Analysis_EN.pdf) and [Greek edition (PDF)](NLP_BUS_Experimental_Report_20261225.pdf). The current app-v30 architecture is distinguished from v29 and earlier measurements. [Supporting analysis](NLP_BUS_Research_Analysis_EN.md).

The full v29 test verified 900/900 responses and 2,290 stored CRC-valid frames. The separately sampled extended-duration run recorded 78,384 successful logical communications, one recovered D8 failure and no final losses. The latter is not a continuous test of every service.

- [Protocol comparison](PROTOCOL_COMPARISON_EN.md), [fault matrix](FAULT_MATRIX_EN.md), [stability](STABILITY_EN.md).

## 3. Historical evidence (not alternative deployment releases)

Earlier real measurements and unsuccessful runs retain their original labels. This makes the comparisons in the technical report traceable. Older installable HEX files are not included in the current deployment. The following results belong to their original firmware revisions and are not measurements repeated on app-v30.

- [Final 150-minute v28 study](NLP_BUS_v28_Final_150min_EN.md), [151 samples](NLP_BUS_v28_Final_150min_20261226.json), [figure](NLP_BUS_v28_Final_150min_20261226.png).
- [E19/E20 analysis](NLP_BUS_Review_Validation_EN.md), [data](NLP_BUS_Review_Validation_20261226.json), [measurements](NLP_BUS_Review_Experiments_20261226.png) and [waveforms](NLP_BUS_Review_Waveforms_20261226.png).
- [Architecture and CAS recovery E21/E21b](ARCHITECTURE_EVIDENCE_EN.md), [E21](NLP_BUS_E21_Recovery_20261226.json) and [E21b](NLP_BUS_E21b_Identity_20261226.json).

- [Changelog](../CHANGELOG_EN.md), [initial build](BUILD_TEST_EN.md), [bootloader research](BOOTLOADER_RESEARCH_EN.md), [bootloader validation](BOOT_BUILD_TEST_EN.md).
- [v25](NLP_BUS_Corrections_v25_EN.md), [v26](NLP_BUS_Corrections_v26_EN.md), [v27](NLP_BUS_Corrections_v27_EN.md), [v28](NLP_BUS_Corrections_v28_EN.md).
- [E1-E5 measurements](NLP_BUS_Research_Results_20261226.json), [10,900-request CSV](NLP_BUS_Research_Trials_20261226.csv), [manifest](NLP_BUS_Research_Trial_Manifest_20261226.json).
- [E11/E13](NLP_BUS_E11_E13_Validation_20261226.json), [E14](NLP_BUS_E14_Analysis_EN.md), [E14 data](NLP_BUS_E14_Validation_20261226.json), [actual tick measurements and recovery](NLP_BUS_Waveforms_Recovery_20261226.json).
- [Prototype photographs](media/) and [live LCD diagnostics video](https://raw.githubusercontent.com/DolceVii/From-Prompt-to-Silicon/main/docs/media/nlp-bus-live-diagnostics-20261226.mp4).

The technical reports document the current architecture and the supporting experimental measurements from their respective revisions. The current 56-page bilingual v30 report is reproduced with the [report renderer](../tools/render_v29_focused_report.py) from a full Git checkout. See the [reproducibility guide](../REPRODUCIBILITY.md) for requirements. The original 47-page Greek edition remains pinned at commit 191a8cf56ab0e418daa8148bddf23715320763e2. The current report hashes are in the [release manifest](NLP_BUS_Release_Manifest.json).

[License and attribution](../NOTICE_EN.md) | [Citation metadata](../CITATION.cff).

The author’s original public evidence is available under [CC BY 4.0](../licenses/CC-BY-4.0.txt). Third-party rights remain unchanged. Attribution: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS.
