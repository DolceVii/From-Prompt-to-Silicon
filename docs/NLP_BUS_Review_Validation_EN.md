# NLP-BUS v28 experimental revision

English | [Ελληνικά](NLP_BUS_Review_Validation_GR.md)

## 14. Additional evaluation following scientific review (v28)

The public series for the 150-minute test was reconstructed from a private archive of 151 samples, whose SHA-256 digests were verified. USB/D8 counters, relative observation time, firmware uptime modulo 2^32, alias session/process identifiers, peer counters, GPIO and LCD data are now available as anonymized samples. Recomputed results: 23,652 communications, 280 recoveries, 16,962 peer jobs, 0 final losses and no detected uptime/session discontinuities. The absence of discontinuities is not equivalent to measuring the reset cause using MCUSR.

**Active transfers and SRAM contention (E19).** On the same v28, with 48 kbit/s D8 and 500 kbaud USB, 16 balanced pairs of 32 B transfers produced 32/32 exact transfers (16 host-mediated, 16 peer), with a version increase of exactly one per transfer. Median time was 83.017 ms for host and 221.765 ms for peer. The 24 competing CAS writes to the same owner, with different payloads and an equal expected version, completed with one accepted write each: 9 host and 15 peer, with the exact bytes of the accepted write. Dispatch delays were 0, 30, 100 and 300 ms. Specific memory regions are copied, not a single physical memory or parallel memory with a shared address space.

**Dual jobs involving different owners.** The first run recorded 8/8 completed pairs (16 jobs), with one instance where the first job was positively observed to be pending after the second was accepted. In the ninth trial, the job response was not matched within the time limit. The run was stopped and the four original blocks were restored byte for byte using CAS and the same epoch, without restoring versions. The exact cause of the missing response was not isolated.

The separate retry used the existing start_copy / wait_copy functions (ticket and operation ID verification, quiet waiting/polling at 100 ms rather than immediate monitoring). There were 16/16 pairs and 32/32 dual jobs with exact SHA-256 digests and version +1. The retry had no failures and 4/4 blocks were restored. At the first state sample after the quiet wait, the first job had already completed in 16/16 cases. We therefore do not claim proven overlap in all 16 pairs. The improved procedure does not establish a PHY cause and required no firmware change.

Table 11. Actual writes, copies and SRAM contention.

| Measured procedure | Result |
|---|---:|
| Matched host / peer, 16 pairs | 32/32 |
| Competing CAS, only one accepted write | 24/24 |
| First dual-job run, stopped on the 9th | 8/8 completed pairs, 1 incomplete |
| Retry with quiet observation | 16/16 pairs, 32/32 jobs |
| Restoration of original bytes | 4/4 blocks per run |

**Epoch limitation after reset.** A native C test of the actual shared_mem.h was performed. A fresh epoch rejects stale CAS. If an old OPEN with the same nonce is replayed after volatile memory is cleared, its stale CAS can be accepted. This confirms a limitation of the stated trusted-bus model, not resistance to an actively malicious node. No physical reset was performed for this test and Stage 0/1 were unchanged.

**Matched comparison with genuine policy differences (E20).** Twelve predetermined pairs at 48 kbit/s with 40 ms slots and eight pairs at 52 kbit/s with 150 ms slots, eight shared warmup requests per pair, 24 requests of 48 B per arm, and balanced ML/rule ordering. Predictions were decided before each pair, with the Beta prediction frozen from the initial training counts. Both rate checks passed. The analysis retains all completed pairs at each rate and separately considers only those with differing decisions before the intervention.

Table 12. E20 initial/final failures by policy and condition.

| Condition | Frozen TinyML | Rule |
|---|---:|---:|
| 48 kbit/s, 12 pairs, same decision | 0/288, final 0 | 1/288, final 0 |
| 52 kbit/s, 8 pairs | 32/192, final 0 | 23/192, final 0 |
| 52 kbit/s, 3 pairs with different decisions | 15/72, final 0 | 4/72, final 0 |
| 20 pairs in total | 32/480, final 0 | 24/480, final 0 |

In the disagreement subset, frozen ML introduced a 22 ms hold and the rule a 0 ms hold. First-attempt failure differences per pair were +3, +4, +4, with exact two-sided sign-randomization p=0.25. All 960 requests (40 arms) completed with 0 final losses. Median slot latency in the disagreement subset was 351.142/40.691 ms (ML/rule), not the actual RTT of 40.135/40.072 ms. Useful goodput was 303.449/309.963 B/s. Brier scores across all complete arms were 0.055254, 0.053130 and 0.056135 (frozen ML, rule, frozen Beta). With only three disagreement pairs and one installation, this observation does not establish general superiority of the rule, but it does not support a claim of TinyML superiority. The model was neither retrained nor redeployed, and no new runtime policy was imposed.

Fig. 22. Same SRAM workload, accepted writes in competing CAS, and measured first-attempt failures only in the three E20 pairs with genuinely different decisions.

**Physical digital captures.** After returning to 48 kbit/s, LOAD, RULE and ML were captured (74, 82 and 60 edges respectively). Reconstruction produced 3/3 exact broadcast frames from ticks, with independent CRC-16/CCITT verification. The pulses are actual, separate tests performed after the experiment, not captures of the missing SRAM responses or E20 failures. Timer1 resolution of 62.5 ns is not certified accuracy and does not measure analog parameters.

Fig. 23. Actual D8 edges after E20, with complete decoded broadcast characters LOAD, RULE and ML.

The additional evaluation confirms the correctness of active transfers and owner-serialized CAS under contention, as well as the reliability of recomputing the published measurements. It also documents an actual monitoring limitation, the volatile epoch limitation and a negative result for the TinyML policy under test. It does not claim peer acceleration or an equivalent benchmark against other physical buses. The HEX files and v28 firmware remain unchanged.
