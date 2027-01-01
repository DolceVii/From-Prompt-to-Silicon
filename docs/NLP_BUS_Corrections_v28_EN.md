# NLP-BUS 2.1.0: Verification of v28

English | [Ελληνικά](NLP_BUS_Corrections_v28_GR.md)

Georgios Kourtidis | 26/12/2026

## Transaction identity and matched CPU/SRAM cooperation (v28)

Application v28 was installed through USB/NLP-BUS on the three ATmega devices, with 621/621 OTA pages, without changes to Stage 0/1. The Node3 trace HEX remained byte-for-byte identical. The four SRAM blocks were preserved during the update with new epochs. The experiments used temporary data, and all 4/4 blocks were restored exactly at the end in the same epoch, with normal version increments.

**Identity and security limits (E11).** Extended SM_REQ appends a 32-bit operation ID and the response returns it alongside a replay flag. The host checks action, owner/UID, ticket, operation ID, length and valid CRC. SM_JOB_CTL echoes the optional non-zero query nonce when included in the extended request. The peer read response is checked against the operation ID and original scope. The last successful CAS retains exact identity, block/offset/length and verifies current bytes/version before returning a replay ACK. The same identity with a modified request is rejected. Each subsequent successful write evicts the cache. If an ACK is lost and the cache is evicted, readback proves only state, not the writer. Additional static SRAM cost is 22 B (1,540 B on the memory owners). The OTA root retains Chaskey-12 for manifest/page/image. CRC/UID/transaction IDs in runtime commands are not cryptographic authentication. A trusted physical line remains an assumption. The controlled issuer host maintains a private ledger of UID/region/version and padded image hash+length before signing, preventing different bytes for the same version through the CLI. This is not immutable against someone with the key or access to the PC.

**Physical negative transaction tests.** On the two memory owners, one real CRC-valid CAS reply per node was deliberately concealed by the host. A retry with the same identity returned a replay ACK and only one version increment. The same ID with a different payload, stale version and incorrect epoch were rejected. When the cache was evicted by a different successful write, recovery yielded OUTCOME_UNKNOWN (verified state, not writer). Repeating peer copy returned the same ticket/version, and a modified body with the same ID was rejected. This is controlled injection of observation loss at the host, not a fault on the line. Neither transaction identity nor CRC proves resilience against an active malicious node.

**Matched useful workload (E13).** Eight pairs of 32 B transfers, in two directions and across two blocks, alternating the order of host-mediated read+CAS and peer read+local CAS. Exactly the same data, initial target value and final verification were used. Both methods completed 8/8 with one version increment, yielding 256 useful bytes per method. Timing runs from host start through readback. In the first comparison, peer status was checked every 25 ms. Byte counters represent real outgoing host bytes and observed memory-service replies, not the entire D8 traffic.

| Metric | Host-mediated | Peer |
|---|---:|---:|
| Median latency (ms) | 76.46 | 563.371 |
| P95 nearest rank (ms, n=8) | 101.812 | 735.799 |
| Aggregate useful B/s | 435.432 | 67.309 |
| Host TX bytes | 1272 | 2862 |

Median paired difference peer−host: 496.017 ms. The small n does not establish a universal speedup or equivalent concurrent physical RAM. In 8/8 host and peer contentions with the same initial CAS version there was exactly one winner, one version increment and correct final bytes (host 8, peer 0). Physical address spaces were not unified.
In a second controlled test, the host CAS was delayed by 0, 100, 300 and 650 ms after start (two directions per value). In 8/8 cases one winner and one new version were verified: at 0 ms the host won in both directions, and at the three longer delays the peer won in all six cases. This demonstrates the effect of arrival timing, not an estimate of general fairness.

**Investigation of retries and host improvement.** The first copy tests from Node2 to Node1 consistently required two attempts (also observed in v25). In four matched pairs with the Node3 recorder active, rapid 25 ms telemetry gave 2/4 first-attempt completions versus 4/4 with an initial 350 ms silence. The results included 4/4 and 4/4 exact 77 B SM_RESULT replies with CRC. The difference is associated with additional polling traffic, not a proven electrical cause. wait_job/wait_copy was implemented with an initial 100 ms silence, status checks every 100 ms, the same job identity and no repetition of the mutation. Eight new matched pairs, using the same data/order, gave 7/8 first attempts for host and 8/8 for peer, with medians of 69.879 and 176.333 ms respectively. Aggregate useful goodput was 232.915 and 173.995 B/s. This is not compared as a causal hardware speedup. The change concerns the host observation rate. The initial and repeat experiments are kept separately. The new sm-copy --wait-copy option was tested through the actual CLI via mailbox: 2 attempts, 2543.883 ms total, exact final state and restoration of the original bytes. Mailbox latency is not conflated with direct COM control.

**Identical CPU computation.** Eight identical TinyML inputs (12-64 kbit/s) were executed locally on Node1, host-mediated on Node2 and through a peer request from Node1 to Node2. 8/8 results were identical. Median CPU time: 113.5/113.5/112.5 cycles. Median host local RTT 3.242 ms, host to remote 19.142 ms, peer dispatch 21.0 ms. Peer time measures dispatch to result, not scheduled waiting. Full host observation time is recorded separately. The periodic Node1 job was restored with its original configuration, and peer counters were deliberately restarted for the 8 distinct trials. The result demonstrates actual transfer of computation and the cost of communication, not necessarily acceleration.

Fig. 16. Actual paired latencies of the same SRAM workload before/after reduced polling, and RTT for identical CPU inputs. RTT axes are in ms. CPU cycle time is a separate quantity.

**Packet observation.** 1/1 identified full peer SM_REQ decodes with CRC. UID identifiers and exact addressed bytes are not published and remain private. 2/3 exact new digital broadcast captures in the first series. The incomplete SRAM capture was repeated, with 1/1 exact repeat. All successful captures have actual Timer1 ticks.

Fig. 17. Digital D8 edges after the experiments. Broadcast captures are a distinct check of physical operation, not the pulses of the private addressed CAS/peer packets.

Final short v28 verification: 100.9 s, 6/6 valid samples, 255 host requests, 189 peer jobs, 1 recovery, 0 final losses and 0 detected resets. Minimum watermark 286 B. 77 Python tests, 8 native C suites, 6 reproducible HEX files. The controlled setup was not tested against a malicious active participant or electrical interruption during Flash programming.

[Recorded data](NLP_BUS_E11_E13_Validation_20261226.json) | [Threat model](SECURITY_MODEL_EN.md)
