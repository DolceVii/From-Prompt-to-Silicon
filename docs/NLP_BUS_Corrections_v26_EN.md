# NLP-BUS 2.1.0: Verification of v26

English | [Ελληνικά](NLP_BUS_Corrections_v26_GR.md)

Georgios Kourtidis | 26/12/2026

## Node reintegration, saturation and rate recovery (v26)

Application v26 was installed via USB/NLP-BUS on the same three ATmega devices, with 621/621 verified pages. Stage 0 and Stage 1 remained unchanged. The four SRAM blocks were saved and restored byte for byte with new epochs.

**Reintegration (E07).** On the actual v25 network, the host deliberately concealed 5 real Node3 replies and one discovery observation. The results included 2 deliberate final failures, 11 degraded-state samples and 0 final failures on healthy nodes. Node3 rejoined at 48 kbit/s and retained its counters. No physical disconnection took place. node_health.py maintains a registry of expected UIDs, counters and RTT per node. adaptive_link.py permits operation of a subset, periodic discovery and requalification before reducing the rate.

**Queue and lease expiry (E08).** tx_queue_deadline.h and main.c retain the initial queue entry time and reject unstarted or repeated frames after 600 ms. phy_app.c protects the buffer used by an active transmission, finishes transmission before changing rate and restores the receiver without driving the line HIGH. At 48 kbit/s and 500 kbaud, 1834 requests of 48 B were offered in 10.427 s without renewing the lease. No exact echo was observed before fallback, and none of the 1834 had been observed by the end of the observation. This is deliberate saturation, not a normal loss rate. On Node1 the queue rejection counter increased by 1,635.

| Node | Expired queue entries | Unstarted | Rate-change rejections | Lease fallbacks | Watermark after (B) |
|---|---:|---:|---:|---:|---:|
| Node1 | 0 | 0 | 2 | 1 | 266 |
| Node2 | 0 | 0 | 1 | 1 | 272 |
| Node3 | 5 | 5 | 1 | 1 | 204 |

After natural expiry of the lease, all three nodes returned to the base rate of 12 kbit/s / 250 kbaud and were requalified at 48 kbit/s / 500 kbaud. The native C checks also exercise line LOW, rollover and active transmission protection using simulated registers, not a physical electrical short circuit.

Fig. 13. 3/3 exact digital D8 captures after recovery, with CRC and actual Timer1 ticks. These do not capture the failure itself.

Short check: 100.4 s, 6/6 valid samples, 0 final losses and minimum watermark 204 B. The physical short test completed 258 host requests and 191 peer jobs, with 5 recovered first-attempt failures and 0 detected resets.

65/65 Python tests, eight native C suites and six reproducible HEX files. Controlled host-side loss injection, saturation and lease expiry do not demonstrate resilience to physical disconnection or electrical noise. The previous 150-minute experiment was not a test of this revision.

[Recorded data](NLP_BUS_E07_E08_Validation_20261226.json)
