# Optional NLP-BUS D8 digital recorder

English | [Ελληνικά](TRACE_GR.md)

Author: Georgios Kourtidis, https://github.com/DolceVii/From-Prompt-to-Silicon

The [combined app-v31 profile](COMBINED_V31_EN.md) adds two 32 B shared SRAM blocks on Node3 without replacing its 208 B trace area. The raw-edge recorder and a local memory-copy job are mutually exclusive, while decoded-frame capture continues to use the normal receive path. The historical v29 trace evidence remains separate.

In the measured app-v29 deployment, the two normal application profiles supply shared SRAM, while the optional `NLP_TRACE` profile reserves a bounded area for digital observation. Node3 ran this profile on ATmega328PB. A 208 B region is used for one capture at a time: raw edge intervals or a complete decoded frame. Node3 uses the existing Timer1/ICP1 (D8). The documented physical trace tests used the PB; the ATmega328P trace HEX was compiled, but not tested on a physical 328P. The [v29 validation](NLP_BUS_v29_Timer1_EN.md) distinguishes the on-node recorder and the independent Flipper observation. Earlier recordings retain their original firmware revisions.

## Compilation and installation of the trace-only v29 profile

```powershell
.\build_boot.ps1 -Trace -OutputDir build
```

This produces the normal applications and additionally `app_trace_atmega328p.hex` and `app_trace_atmega328pb.hex`. The complete ZIP includes generic HEX files in the firmware directory. Use the already installed authenticated OTA, as described in the [tutorial](TUTORIAL_EN.md), selecting the trace HEX for only one remote PB node, its own private key and a higher application version number. Do not alter Stage 0 or Stage 1 for capture. To return to the normal application, install the normal HEX with a higher version number.

## Diagnostic capture

With the controller active (`RUN_ADAPTIVE.cmd`), run:

```powershell
python tools\nlp_trace.py --port COM8 --output build\nlp_trace.json
```

The command automatically selects the only remote node responding to the TRACE protocol. If several trace-enabled nodes exist, use `--observer` with the desired node UID. The diagnostic procedure temporarily stops autonomous peer tasks, arms the observer, sends three real diagnostic broadcast words (NLP BUS, HELLO, AI NODE), reads the edges and decodes them into bytes with CRC. It restarts the peer tasks (their counters reset) and adaptive controller. The captures from this test are exported as JSON, with no UID in verified broadcast frames.

## Format and limits

- 104 16-bit entries with intervals between edges of the existing shared D8.
- 16 MHz, nominal quantisation of 62.5 ns per tick, not accuracy or minimum detectable pulse duration.
- The observer temporarily does not perform normal PHY reception.
- Analogue amplitude, rise time and overshoot are not measured.
- Only confirmed diagnostic broadcast frames are saved. The actual encoded frame and CRC are checked, not just the expected word.
- Record format: `ticks_per_bit`, `deltas_ticks`, `edges_ticks`, `frame_hex`, `byte_start_ticks`, `crc_ok`, `exact_match`. The first edge has offset 0, and subsequent edges alternate between HIGH and LOW.

In the final test of the same command, automatic observer discovery and 3/3 diagnostic frames at 48 kbit/s were verified, and inter-node tasks and the controller were restored.

The actual tests and waveforms are described in the [scientific report](NLP_BUS_Research_Analysis_EN.pdf).

MIT, Copyright © 2026 Georgios Kourtidis.

## RTC and correlation in 2.1.0

Local Timer1 capture is correlated with the UTC frame-completion timestamp through CRC16 and token. In the controlled RTC experiment, 3/3 exact frames were captured at 48 kbit/s (94/84/92 edges). UTC timing is a 1 ms software measurement, while 62.5 ns is the nominal local Timer1 resolution. This is not an analogue oscilloscope or evidence of common nanosecond UTC accuracy. The optional trace release was verified on PB. It is not a mandatory role for every node.

## Full decoded capture (26/12/2026)

The same optional observer supports memory for raw digital edges (0x60) **or** a complete decoded frame (0x6E). These modes are mutually exclusive, reusing the same 208 B region. The new firmware requires only 11 additional B of static SRAM. Logical capture is not an analogue oscilloscope and does not store every edge of a large frame.

- 0x6E action 0=status, 1=arm with opcode filter (0xFF any), 2=read with offset, 3=cancel. Reply 0xEE: status/state/count/offset/CRC/reason/filter, start/end local ms16, page up to 24 bytes. State 0 idle, 1 armed, 2 full, 3 partial, 4 timeout.
- Capture uses actual bytes after the decoder, even for complete frames with a CRC failure or partial frames. The arm is bounded to 1.5 s.
- Python helper `tools/nlp_packet_trace.py`: `packet_request`, `packet_status`, `read_packet`. An exclusive serial session is required (no second controller).
- Verification on physical Node3: 12/12 full frames of 16,64,144,162 B, with byte and CRC checking, and 3/3 legacy raw-edge captures. Under controlled load, 19/20 actual edge captures were complete (4/4 quiet, 8/8 normal, 7/8 under 128 B load). One capture filled the buffer.
- Complete data only for known broadcasts without UID. Unknown or addressed private frames may contain identifiers and are not published verbatim.
- The packet-trace validation tool in the experimental data package supports reproduction. Actual waveforms are included in the [technical report](NLP_BUS_Research_Analysis_EN.pdf).

## Supplementary measurements and limitations 26/12/2026

At 48 kbit/s, nine different broadcasts and 47/47 complete decoded echo responses were verified. At 52 kbit/s, transaction 23 (48 B) produced two host timeouts and zero recorded response bytes. After stopping and returning to 48 kbit/s, the same payload returned a complete 64 B frame with CRC OK in 34.839 ms. Capture failure and host failure are distinguished. The 2+8+8 SCL pulses are actual bus-release counters, not captured I²C intervals. See the [technical report](NLP_BUS_Research_Analysis_EN.pdf) and [JSON data](NLP_BUS_Waveforms_Recovery_20261226.json).

## Capture after v26 recovery
Three valid broadcasts were observed (LEASE, QUEUE, REJOIN), with 90, 94, 94 edges and independently verified decoding and CRC. The [actual data](NLP_BUS_E07_E08_Validation_20261226.json) and [chart](NLP_BUS_v26_Waveforms_20261226.png) concern the state after network restoration, not the electrical fault itself.

## Exclusive buffer ownership in v27
The FULL state can appear in the ISR before the main loop releases TRACE mode. phy_trace_busy and atomic phy_trace_packet_reset prevent premature reuse. The same capacity is retained: 104 intervals or a complete 162 B decoded frame, not both simultaneously. 4/4 actual full frames, 4/4 exact raw captures and 3/3 captures at the 104-edge limit in v27. The limit is not interpreted as a complete frame or valid CRC. [Tests](NLP_BUS_Corrections_v27_EN.md).
