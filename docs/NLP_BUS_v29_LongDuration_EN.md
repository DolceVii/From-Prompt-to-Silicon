# NLP-BUS v29 long-duration test (approximately 8 hours)

English | [Ελληνικά](NLP_BUS_v29_LongDuration_GR.md)

The test was performed on the physical three-node ATmega328P/PB installation (16 MHz, 2 KiB SRAM per node), running v29 with the controller active. The snapshots cover the period from 30 December 2026 at 23:51:01 to 31 December 2026 at 07:59:32, Greek local time.

| Metric | Result |
|---|---:|
| Recording duration | 29,311.133 s (8 hours, 8 minutes, 31 s) |
| Controller snapshots | 978 |
| Maximum interval between snapshots | 30.008 s (CSV) |
| USB successful communications during the period | 26,128 |
| D8 successful communications during the period | 52,256 |
| Total during the period | 78,384 |
| Initial D8 failures | 1 |
| D8 recoveries | 1 |
| Final USB/D8 losses | 0/0 |
| Presence of all three nodes | 978/978 snapshots |
| D8/USB rate | 48,000 bit/s / 500,000 baud |
| Rate requalifications | 0 |
| Successful LCD SRAM-buffer reads | 2,897/2,902 |
| LCD reader program access errors | 5 |

The USB/D8 counters were 286/572 at the start and 26,414/52,828 at the end. The total of 79,242 covers controller operation since startup, not just the period covered by the 978 snapshots. The first sample with an initial D8 failure was recorded at 00:53:01. The generation counter remained at 1, with no recorded counter decreases or degraded states.

In the last snapshot, the 95th percentile of request-response round-trip time (P95 RTT) was 4.403, 40.001 and 42.028 ms for the three nodes respectively. These are rolling-window values from the controller, not an aggregate P95 for the entire test period. All 32 characters of the LCD SRAM buffer matched the requested content in each of the 2,897 successful reads. The ready=1 flag indicates readiness. With the LCD clock disabled, q2 was a cached indication, not a new RTC measurement. Physical LCD DDRAM was not read. The five PermissionError exceptions occurred at the host and do not establish an electrical failure. The second LCD and continuous Flipper pulse recording were not independently confirmed for the entire duration.

## Data

[CSV of 978 real snapshots](NLP_BUS_v29_LongDuration_20261231.csv).

The maximum sample interval obtained from the published rounded column is 30.008 s. The original unrounded series gave 30.0075 s. The LCD measurements, absolute timestamps and initial/final cumulative counters are provided as a summary and cannot be reproduced from the public CSV.

The elapsed_s, usb_success_delta and d8_success_delta values are relative to the start of the period. The failure counters are the controller's recorded counters, initially zero. The node1_p95_ms, node2_p95_ms and node3_p95_ms fields are the current P95 values for each node. The state_age_s field is the age of the snapshot at the time of reading. No UIDs, keys or personal information are included. CSV SHA-256: `276306c37bef78fb49625a3c4d4e8b1447316deb447bbca0435580ea79659bed`.

This test demonstrates operation in this particular setup and under this particular workload. It does not establish a zero probability of failure for every installation.
