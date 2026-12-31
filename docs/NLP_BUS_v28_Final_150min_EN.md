# NLP-BUS 2.1.0: Final v28 validation

English | [Ελληνικά](NLP_BUS_v28_Final_150min_GR.md)

Georgios Kourtidis | 26 December 2026

## Final v28 validation: 150 minutes of continuous operation

On 26 December 2026, a new independent experiment was conducted on the same physical network of three ATmega328P/PB devices running application v28. The rates remained fixed at 48 kbit/s D8 and 500 kbaud USB, with peer jobs, LEDs, RTC and both LCDs active. All 151/151 samples were valid over exactly 9,000 s (one every 60 s, including the start and end). The checks covered final losses, uptime/session discontinuities, RTC quality, LCD operation and a minimum watermark of 200 B. This is not a repeat of previous 150-minute runs on other revisions.

Table 10. Final 150-minute validation.

| Metric | Actual result |
|---|---:|
| Successful host transactions over USB / D8 | 7,884 / 15,768 |
| Total host transactions / recoveries / final losses | 23,652 / 280 / 0 |
| Peer jobs / final failures | 16,962 / 0 |
| Detected resets | 0 |
| SRAM blocks, 32 B each | 124/124 exact reads |
| Valid RTC samples (3 nodes) | 453/453 |
| Valid LCD samples (2 nodes) | 302/302 |
| Minimum watermark Node1 / Node2 / Node3 | 333 / 339 / 286 B |

All 280 initial D8 failures were recovered through retries. This does not mean that no initial errors occurred. The 23,652 figure includes both USB and D8 counters and does not correspond to unique user requests. The peer job counts by node were 3,848, 7,964 and 5,150, with 66, 11 and 113 retries respectively. A total of 31 sets of reads were made across the four SRAM blocks (128 B distributed between Node1/2), approximately every 300 s, including the start and end. The SHA-256 digests, epochs and versions of every block remained unchanged across all sets. The reads were read-only. We do not claim continuous copying or CAS exercise during every interval, nor testing of the entire SRAM.

Fig. 21. Actual cumulative host/peer counters, recoveries and available stack watermark in the new v28 test, taken from the same file of 151 samples. The 200 B threshold is an acceptance criterion, not a measurement.

Conclusion: this specific test completed successfully with zero final losses and no detected resets. The firmware, six HEX files and trained model remained unchanged. In E13, peer latency fell from 563.371 to 176.333 ms following reduced polling. The corresponding host median was 69.879 ms (8/8 on both paths). The intervention demonstrates the effect of monitoring traffic, not a proven electrical collision. In E14, both policies made the same decision in 16/16 pairs, so no TinyML superiority is established. The prior physical D8/RTC digital captures remain identical. The broadcast captures are not causally attributed to failures in the new 150-minute run, in which no new pulse capture was made. This result applies to this installation and is not a general guarantee of production stability.

[Anonymized data](NLP_BUS_v28_Final_150min_20261226.json) and [chart](NLP_BUS_v28_Final_150min_20261226.png).

## Independent recomputation

The public JSON was enriched using the 151 original snapshots from the private archive with a verified SHA-256. Session and process identifiers were replaced by ordinal aliases. Peer counters, uptime modulo 2^32, GPIO and LCD data are provided for each sample. The tools/verify_final_v28_data.py script independently checks differences and continuity. This does not establish the reset cause from MCUSR.
