# NLP-BUS: RTC, shared time and temperature

English | [Ελληνικά](RTC_GR.md)

**Georgios Kourtidis** | https://github.com/DolceVii/From-Prompt-to-Silicon

## Hardware and operation

The DS3231 is already connected to Node1 (ATmega328PB), 5 V, GND, SDA=A4, SCL=A5. SQW and 32kHz are not used. NLP-BUS transmission still uses only the existing shared D8 line. The RTC does not alter the physical-layer Timer1. The DS3231 keeps UTC, while the local displays use Europe/Athens (EET UTC+02:00, EEST UTC+03:00, with the current daylight-saving rule on the last Sunday of March/October at 01:00 UTC). Arbitrary time zones or future rule changes are not supported without an update.

At startup, each node makes a bounded read of address 0x68 through TWI0. If the calendar is plausible, the relevant DS3231 reserved bits are correct, OSF=0 and an actual second rollover is observed, the node announces shared time. The DS3231 has no dedicated device-ID register. Automatic identification relies on the expected responses and data from the known hardware. A node without an RTC does not perform periodic reads after the first attempt (NACK/timeout). When an already identified source stops responding, subsequent attempts become less frequent. Connecting an RTC after startup to a node where one was not detected requires a restart or explicit check. The verified topology has **one valid RTC source**. Election among several simultaneous physical sources has not been implemented.

Without a battery, total power loss can invalidate the calendar. When OSF=1, the firmware does not announce valid time and does not write an arbitrary value. Explicit host initialisation is required. Initialisation writes UTC, verifies the calendar by reading it back, and only then clears OSF, without changing the control register or EN32kHz and without clearing active alarm flags. The source automatically activates after observing the next rollover.

## Timestamping and quality

The local monotonic counter has a 1 ms step and is not changed to correct the calendar. UTC is calculated using a separate mapping of the local counter. The source identifies rollover through periodic RTC reads (nominally every 100 ms), estimating the transition between reads. After the first mapping, corrections are limited to ±10 ms per observed second, without changing the PHY clock. The node transmits SYNC and FOLLOW-UP with the estimated UTC timestamp of frame completion from the main loop. The receiver correlates the corresponding reception (processing the completed frame) with its own local timestamp. These measurements are **1 ms software timestamps**, not recording of a common physical edge in μs/ns.

| Quality | State | Interpretation |
|---:|---|---|
| 0 | invalid | No valid UTC time is available. |
| 1 | RTC source | Valid calendar and recent observed rollover at the source. |
| 2 | synchronized | Initial acquisition after a reset of confidence requires three consecutive accepted SYNC/FOLLOW-UP pairs: the first establishes the reference and the next two must each have an absolute residual ≤30 ms. An already locked receiver tolerates one isolated missed pair if its age is <3.5 s and the next absolute residual remains ≤30 ms. |
| 3 | holdover | Previously confirmed convergence, age from 3.5 to <15 s, estimate using the local clock. Accuracy is not the same as state 2. |
| 4 | reacquiring | Temporary convergence, estimated time without confirmed lock. |

Reception of old or incomplete pairs is not classified as locked. This is not a secure or authenticated time service. CRC reveals frame errors, not intentional modification. The RTC is not used for access control, bootloader anti-rollback or critical PHY timing.

Temperature is transmitted as signed int16 in units of 0.25 °C (`temperature_q4`). For example, 87 corresponds to 21.75 °C, displayed as 21.8 °C on the LCD. It is the DS3231's internal measurement, not calibrated ambient temperature. Report age is the age of the last register read/transmission, not the age of the sensor's internal conversion. After 5 s without a recent valid report, a false temperature is not displayed.

## User commands

The controller starts on the gateway's USB port. Automatic discovery does not require a UID. The `inventory` command shows actual UIDs and services of the active network. The examples use placeholders, not actual identities from the experimental installation.

```powershell
python tools/adaptive_link.py --port COM8 --start-bus 48000
python tools/nlp_agent.py inventory
python tools/nlpctl.py --uid <UID> describe
python tools/nlpctl.py --uid <UID> rtc-status
python tools/nlpctl.py --uid <UID> rtc-buffer
python tools/nlpctl.py --uid <UID> rtc-stack
```

Only if initialisation is needed (for example, OSF=1 after complete power loss), a USB connection to the physical RTC node is required. This is an explicit command and is not executed by the AI agent without authorisation. The firmware verifies readback before clearing OSF. An uncertain ACK requires a status check using `rtc-status` before any write is repeated.

```powershell
python tools/nlpctl.py --uid <UID_ΤΟΠΙΚΟΥ_GATEWAY_RTC> rtc-init --confirm-rtc-set
```

RTC read services are available on every node. Calendar initialisation is permitted only on the physically USB-connected RTC node (not remotely through another gateway).

For 16×2 displays:

```powershell
python tools/nlpctl.py --uid <UID_I2C_LCD> lcd-config --lcd-kind i2c --address 0x27
python tools/nlpctl.py --uid <UID_I2C_LCD> lcd-clock
python tools/nlpctl.py --uid <UID_PARALLEL_LCD> lcd-config --lcd-kind parallel
python tools/nlpctl.py --uid <UID_PARALLEL_LCD> lcd-clock
```

`lcd-clock` activates the new local time and temperature mode. Example, exactly 16 characters per line:

```text
25/12/2026 EET  
16:42:57  21.5C 
```

The last character of the first line is `R` for reacquiring, `H` for holdover or `!` for invalid. When the time reference expires, `--/--/---- LT  !` / `--:--:--  --.-C ` is displayed instead of unconfirmed time/temperature. Manual `lcd-text` is retained and is not replaced by the RTC until a new `lcd-clock` command. `rtc-buffer` returns the actual internal 32-character buffer, not a photograph or visual measurement of the display. `lcd-status` checks readiness and driver state.

The existing AI service `nlp_call` can read:

```powershell
python tools/nlp_agent.py call --json '{"resource":"rtc.time","action":"status"}'
```

If exactly one physical source has been detected, it is selected through its capability description. When selection is ambiguous, a UID is requested instead of an arbitrary choice. Time setting is not exposed as an agent action.

## NLP-BUS diagnostic timestamping and capture

The proposed `tools/rtc_monitor.py` temporarily replaces the normal controller (do not open two controllers on the same COM port). The communication policy remains the same. It produces three JSONL files with anonymous session aliases: clocks (approximately every 15 s), events/stack/LCD (approximately every 60 s), and packets (every actual echo attempt, outcome/latency/previous RTC features). Cached feature age is recorded, qualification samples are separately marked, and the data do not automatically activate a new ML policy. The nominal 150-minute test uses this separate monitoring alongside the normal health probe. RTC counters are 16-bit and are therefore analysed modularly between consecutive measurements.

```powershell
python tools/rtc_monitor.py --port COM8 --start-bus 48000 --output-prefix build/rtc_session
```

For optional digital pulse capture (only one remote node with a trace-enabled app), use `tools/nlp_trace.py`. Controlled bus quietness is required: autonomous tasks are temporarily suspended and RTC announcements on the local USB gateway are suppressed and then restored. The RTC calendar is unchanged. Capture provides actual edges on the observer's local Timer1, with a nominal step of 62.5 ns at 16 MHz. The source records the UTC timestamp of **transmission completion** of the known broadcast frame, correlated through CRC16 and exactly reconstructed bytes. UTC is not assigned to every edge with 62.5 ns accuracy. UTC timing accuracy is the separate software measurement. Analogue voltage and rise time are not measured. Do not run trace simultaneously with a soak test or another controller.

```powershell
python tools/nlp_trace.py --port COM8 --output build/rtc_trace.json
```

## RTC protocol structure

All multi-byte numerical fields are little-endian. UTC seconds from 2000-01-01T00:00:00Z (2000 to 2099), fraction in ms. The 11-byte UID follows the existing frame structure. Broadcast destination uses a zero UID.

| Opcode | Contents / reply |
|---|---|
| `0x61` | Local USB diagnostics/initialisation. Action 0 last snapshot, 1 read+token u16, 2 write UTC calendar+token u16+7 BCD (explicit only), 3 mode 0 stop source, 1 enable, 2 suppress broadcast, 3 resume. Reply `0xE1` 30 bytes (command status, state/reason, token, start/end local u16 ms, count, stage, 19 register bytes). |
| `0x62` | SYNC broadcast: source UID + sequence u16. |
| `0x63` | FOLLOW-UP broadcast: source UID + sequence u16 + UTC sec u32 + ms u16 + temp quarter-degree i16 + valid u8. |
| `0x65` | RTC state request, reply `0xE5` 44 bytes. |
| `0x66` | Request a shared test event from a specific node, token u16. One transmission without mandatory ACK, and an absent event is recorded separately. |
| `0x67` | Test event broadcast: sender UID + token u16. |
| `0x68` | Event status, reply `0xE8` 15 bytes: valid, quality, kind 1 TX completion / 2 RX processing / 3 trace TX completion, token u16, local ms u32, UTC sec u32, ms u16. For trace, token=CRC16 of the known frame. |
| `0x69` | Stack diagnostics, reply `0xE9` 6 bytes: static RAM u16, instantaneous gap u16, approximate untouched watermark u16. |
| `0x6A` | LCD RTC buffer, reply `0xEA` 38 bytes: rtc_screen, quality, temperature_valid, temperature_q4 i16, dst u8, 32 ASCII characters. |

`0xE5` fields in order: quality/source/broadcast/source_valid (u8), local_ms u32, epoch2000_s u32, ms u16, sync_age_ms u32, seq u16, have_sample/io_result (u8), rtc_seconds u32, rtc_read_ok/rtc_read_fail u16, rtc_detected/auto_probe_done/confidence u8, source_phase_error_ms i16, receiver_residual_ms i16, temperature_q4 i16, temperature_valid u8, temperature_report_age_ms u32. The read_ok/fail counters are modular u16. For the source, `sync_age_ms` is the age of the last valid observed rollover, while for the receiver it is the age of the last accepted FOLLOW-UP. `source_phase_error_ms` is the estimated residual before correction, not an independent measurement of absolute error. `receiver_residual_ms` is the residual of the last accepted pair, not a measurement of every pulse.

Capability description: `rtc.time` resource ID=5, kind=5, opcode=0x65, actions bitmask=1 (`status`). `available` indicates a firmware service, and `ready/active` indicate an available estimate (`quality!=0`), not necessarily lock. `parameter0=quality`, `parameter1=1` if a physical RTC was detected at startup or through explicit successful initialisation. The same service is present on every node, not an additional mandatory central controller.

### Literature basis

- Analog Devices, DS3231 Datasheet, Rev. 10 (2015), [datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf).
- Maróti et al., *The Flooding Time Synchronization Protocol*, SenSys 2004.
- Elson et al., *Fine-Grained Network Time Synchronization using Reference Broadcasts*, OSDI 2002.
- Gergeleit & Streich, *Implementing a Distributed High-Resolution Real-Time Clock using the CAN-Bus*, 1994.
- AUTOSAR, *Time Synchronization over CAN*, R21-11.
- These works document transmission and time-correlation methods. They do not establish that NLP-BUS has the same accuracy or worldwide originality.

---

During OTA maintenance, the source continues reading DS3231, but autonomous synchronisation transmissions pause temporarily. Previously locked receivers enter holdover from 3.5 s until <15 s after their last accepted pair, then report invalid time if no new pair arrives. They reacquire after transmissions resume. The calendar is not written during a routine update. [Maintenance](MAINTENANCE_EN.md).

## Autonomous I²C bus release (26/12/2026)

The implementation in `src/app/twi_bus_clear.h` and `src/app/rtc_sync.c` uses open drain, up to 9 SCL pulses, STOP only when line states permit it, reinitialisation and backoff. An uncertain write is not repeated. The check does not affect the bootloader and requires no additional ICs.

```powershell
python tools/nlpctl.py --uid <UID> rtc-recovery
```

Opcode 0x6D, reply 0xED: attempts, bus_idle, failed (u16 each), result, before lines, after lines, pulses (u8). RTC quality and read counters are provided by rtc-status.

During actual startup after Node1 OTA, the driver recorded SDA LOW / SCL HIGH before recovery, two SCL pulses and SDA/SCL HIGH afterwards, one successful release, no failures and a valid RTC source q1. This was automatic release at startup, not a claim that OTA involved no reset. Separately, during the earlier real fault in 2.1.0, the existing LCD routine released I²C without reset and q1/2/2 returned in 3.760 s. See the report and data.

## Application revision v25: resilient initial detection
One failed initial read at 200 ms no longer means the RTC is absent. The driver retries at 1, 5 and 20 s, for up to four attempts in total. A valid calendar and state allow identification, while valid time requires an actual second transition. After the limit, nodes without an RTC are not continually burdened. The calendar is not written automatically. Native C test `test_rtc_probe_retry.c` covers temporarily low SCL, recovery, persistent failure and absence of false time quality.
