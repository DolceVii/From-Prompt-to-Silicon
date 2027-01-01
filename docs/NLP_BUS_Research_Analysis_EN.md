# NLP-BUS (Neural Language Protocol Bus): An autonomous network of 8-bit microcontrollers with distributed services, distributed shared SRAM and self-diagnostics

English | [Ελληνικά](NLP_BUS_Research_Analysis_GR.md)

Georgios Kourtidis

Supporting scientific analysis for NLP-BUS 2.1.0, with measurements identified by their actual application revisions.

## Current implementation and physical validation

The current app-v31 uses the updated normal profiles on Node1 and Node2 and the combined shared-memory and digital trace profile on Node3. The logical shared memory is 192 B across the three nodes, with a separate 208 B trace area on Node3. Raw-edge capture and an active local copy job are mutually exclusive. Discovery, autonomous TinyML jobs, version-checked CAS, bounded acknowledgement recovery, RTC and authenticated OTA retain their existing mechanisms. The host revision 2.1.0-h3 adds a typed LCD header command, with the MCU updating the RTC time locally on the second row. Stage 0 and Stage 1 remain unchanged. The application network itself assumes trusted nodes. The physical measurements below belong to app-v29 and are not retitled as v31 results.

After the timing correction, the three-node test at 48 kbit/s verified 900/900 responses in 146.969 s and 2,290 stored CRC-valid frames observed by Flipper Zero. The separate extended-duration test recorded 78,384 incremental successful USB/D8 logical communications over 29,311.133 s, 978 snapshots, one initial D8 failure recovered, no recorded final losses and three nodes present in every snapshot. See [v29 timing](NLP_BUS_v29_Timer1_EN.md) and [extended-duration data](NLP_BUS_v29_LongDuration_EN.md). These observations do not constitute a new matched v29 repetition of every historical service experiment.


A separate [D8 Flipper application transfer example](../experiments/d8-flipper-fap/README.md) documents a 15,768-byte FAP transferred over D8 with authenticated chunks and identical SHA-256 readback. The USB connection prepared the receiver and verified execution, not the FAP payload. This example used a mixed v29/v30 installation and is not an app-v31 endurance test.

## Historical supporting analysis

The following analysis preserves the earlier experiments and original application revisions. Its quantitative abstract and subsequent numbered sections refer to those experiments, not to additional v29 measurements.

Historical abstract. NLP-BUS investigates whether three ATmega328P/PB microcontrollers (16 MHz, 2 KiB SRAM per node) can cooperate autonomously, exchange data through shared SRAM, observe communications and recover from failures over a common 3.3 V line. The architecture combines self-description, local TinyML model execution, common RTC time, a diagnostic recorder and authenticated OTA. The matched peer-cooperation experiment completed 3,200/3,200 requests and 466/466 peer jobs, with a 1.00 percentage-point increase in initial failures. Two owners provide 128 B of shared SRAM: 24/24 direct copies and 5/5 cases of simultaneous CAS requests with a single accepted write. In a separate final v28 test lasting 9,000 s, there were 23,652 successful host communications (7,884 USB, 15,768 D8), 16,962 peer jobs, 280 recovered initial D8 failures, zero final losses and zero detected resets, 124/124 read-only SRAM checks, and 151/151 valid RTC time samples (453/453 node states). Short physical frames were captured, as well as complete decoded frames of up to 162 B and one recovery of the same request from two failures at 52 kbit/s to success at 48 kbit/s. Additional evaluation demonstrated 32/32 matched SRAM transfers, 24/24 competing CAS with a single accepted write, and 960 TinyML/rule requests without final loss. In the three pairs with different decisions, 15/72 versus 4/72 first-attempt failures were recorded. No TinyML superiority is established. The results apply to a single physical installation and do not establish universal superiority.

Keywords: single-wire bus, TinyML, distributed SRAM, CAS, self-diagnostics, RTC, OTA, ATmega.

## 1. Introduction and research question

Connecting an agent to physical hardware requires not just byte transfer, but service discovery, local execution, fault observation and recovery. The implementation on the three ATmega devices and the communication, memory and recovery measurements demonstrate that these mechanisms can coexist within the SRAM constraints of 8-bit MCUs. The contribution is their integrated, measured coexistence. Worldwide novelty is not claimed for every individual mechanism.

The research questions are: (a) Are resources sufficient for the services to coexist? (b) What is the cost of RTC and peer traffic in terms of delivery? (c) Can direct access to distributed shared SRAM and recovery after failures be verified? The evaluation distinguishes hardware observations, controlled comparisons and code tests.

## 1.1 Related work

PJON [3,17] provides multi-master transport and configurable ACK/CRC, while Jacdac [4] implements discovery, services and firmware updates on the same bus. Firmata [5,18] and WoT [6] support capability description at different levels of abstraction. TeenyLIME [12,13] shares tuples between devices, whereas this system uses bounded byte blocks and owner-based CAS. TinyOL [7] concerns training within the MCU rather than the host-based policy used here. Grace [11] uses separate observers, with recording at up to 8 MHz and a reported mean synchronization error of 1.53 μs using a common reference. FTSP [19] and RBS [20] demonstrate μs-order accuracy in wireless systems and are not equivalent to the ms-order calendar time quality of NLP-BUS. Novelty of the individual techniques and speed comparisons under common electrical conditions are not claimed.

## 2. Architecture, discovery and protocol

The shared D8/PB0 bus is connected via a pull-up to 3.3 V and has a common ground. Outputs either drive LOW or release the line. Asynchronous 8N1 transmission uses Timer1, sampling at the center of each bit. If a transmitter expects HIGH and reads LOW, it records a collision and aborts transmission. Retrying after a time offset reduces contention, but is not full CAN-style bitwise arbitration.

Fig. 1. Experimental topology without photographs. The computer is optional for peer jobs. Gateway roles have been tested with specific physical connections.

Table 1. NLP-BUS frame.

| Element | Bytes / function |
| --- | --- |
| SYNC | 1 (0xD5) |
| Length + opcode | 2 |
| UID | 11 |
| Payload | 0-146 |
| CRC-16/CCITT | 2 |
| Total | 16-162 |

The self-description service returns MCU type, SRAM, available resources, schema and opcode. The zero address denotes broadcast. PB devices use a factory identity, while P devices use an assigned EEPROM identity. Devices can be located by capability rather than a static name. The safe default bus rate is 12 kbit/s and USB 250 kbaud. The normal measured operating rates are 48 kbit/s and USB 500 kbaud. The rate lease expires to allow restoration of the default.

The transmission queue has one active entry and a 162 B pending region that accommodates either one large or two smaller frames. If insufficient space remains, the rejection counter classifies the frame type. Collisions on the physical medium are detected separately from queue rejection and logical host failures.

```c
if(!pending_len2&&(uint16_t)pending_len+n<=PHY_MAX_FRAME){
 memcpy(pending_q+pending_len,b,n);
 if(pending_len){pending_len2=n;diag_third_deferred++;}
 else pending_len=n;
 diag_deferred++;return 1;
}
```

Listing 1. src/app/main.c, enqueue (lines wrapped for readability). The condition protects the bounds of the existing buffer. In an exhaustive check of 21,609 combinations of three arrivals, the compact queue accepted all three in 8,646 cases (40.01%), compared with 0 for each previous variant. Total accepted frames were 21,609, 43,218 and 51,864 respectively. This is an isolated C code check, not a physical experiment.

Flash memory (32 KiB) is divided into the application, Stage 1 and protected Stage 0. Manifest/page authentication using Chaskey-12 [8,9] and a monotonic version prevents booting a partial image. Stage 0 is initially installed via ISP, followed by OTA over the same bus. Stage 0/1 were not modified in the new integrations. The compact version was installed via USB/NLP-BUS in 621/621 pages, the new RTC recovery in another 621/621, decoded trace in 207/207 and shared SRAM in 414/414. The last tested Node1 transfer via USB completed in 16.694 s and Node2 via NLP-BUS in 50.422 s. The measurements include the actual verification and recovery procedure, not just airtime. They do not establish uninterrupted operation during Flash erasure.

The controller monitors initial and final losses separately. The policy does not arbitrarily decrease speed after every recovered initial failure.

```python
if final['bus'] and bi+1<len(BUS_RATES):return 'bus'
if any(final.values()):return 'requalify'
return 'continue'
```

Listing 2. tools/adaptive_link.py, link_action. The decrease in BUS rate is triggered by final failures within the monitoring window. Initial failures remain measurable. The subsequent 52/48 kbit/s test was a controlled stop and recovery, not an automatic controller response.

## 3. Distributed execution and common time

Each MCU has a requester and a worker. The requester sends a ticket, identity and rate parameter. The worker locally performs quantized Q8 logistic inference using a sigmoid table in Flash. The result and cycle count are returned directly. The worker caches the last ticket to avoid re-executing an identified retry. The host collected actual measurements and alternative policies were evaluated without replacing local inference. TinyOL [7] is prior work on online learning.

Listing 3. src/app/main.c, PEER_JOB processing.

```c
uint16_t start=TCNT1;
peer_cache_prob=link_ml_predict(rate);
peer_cache_cycles=TCNT1-start;
peer_cache_ticket=ticket;peer_cache_rate=rate;
memcpy(peer_cache_uid,p,NLP_UID_LEN);
peer_cache_valid=1;peer_worker_exec++;
```

The worker measures actual execution cycles and associates the result with the ticket. In E4, the active arm produced 466 completed jobs. Starting jobs does not require continuous host commands. The ability to execute does not equate to computational speedup. In the final experiment, separate counters were measured for each MCU rather than combining three CPUs in SMP. The measured SRAM refers to the explicit service for bounded memory regions, not unrestricted exchange of stack or heap.

## 3.1 Time synchronization and I²C bus release

The DS3231 on Node1 provides UTC. Receivers combine SYNC and FOLLOW with a sequence number and transmission-completion timestamp. Quality q1 denotes a valid source, q2 a synchronized receiver, and q4 unconfirmed relock. Initial acquisition after confidence resets requires three consecutive accepted pairs, since the first establishes the reference and the next two must each pass the absolute residual threshold of 30 ms. Loss of confidence is not concealed. The RTC driver performs active bus clear when detecting lines that are not free or a STOP failure, as described in UM10204 [10].

```c
for(uint8_t i=0;i<9;i++){
 TWI_CLEAR_LOW(2);TWI_CLEAR_WAIT();
 TWI_CLEAR_RELEASE(2);TWI_CLEAR_WAIT();
 ++*pulses;lines=TWI_CLEAR_LINES();
 if(!(lines&2))return TWI_CLEAR_SCL_LOW;
 if(lines&1)break;
}
if(!(lines&1))return TWI_CLEAR_SDA_LOW;
```

Listing 4. src/app/twi_bus_clear.h. The code does not actively drive SCL/SDA HIGH. Bus release stops if SCL remains LOW, and a write with an uncertain outcome is not repeated. The controlled test and actual recovery incident are described in the results section.

## 4. Observability: edges and complete frames

Node3 has a digital recorder using Timer1 input capture (16 MHz). The first pulse defines t=0 and subsequent edges are recorded as 16-bit time differences. Capacity is 104 edges, with a nominal resolution of 62.5 ns. It does not measure analog levels, noise or overshoot. Capture is finite and temporarily suspends the node's own peer tick, which can alter traffic.

```c
trace_deltas[n]=n?(uint16_t)(t-trace_last):0;
trace_last=t;trace_seen=ms;trace_n=n+1;
TCCR1B^=_BV(ICES1);TIFR1=_BV(ICF1);
```

Listing 5. src/app/phy_app.c. The hardware timestamp is recorded before handling the next edge. The pulse waveforms in the experiments section are calculated from the actual tick differences.

For a complete large frame, storing all raw edges exceeds SRAM capacity. An alternative mode was added to store an entire decoded frame (0x6E) within the same 208 B region. It includes the bytes, CRC status, partial-capture reason, opcode filter and timestamp in ms. Reads are in 24 B pages. Raw edge and decoded packet modes do not operate simultaneously.

```c
if(!pkt_match(s,b,n))return 0;
for(uint8_t i=0;i<n;i++)data[i]=b[i];
s->count=n;s->reason=reason;
s->crc_ok=reason==PKT_END_FRAME&&valid;
s->end=now;s->state=reason==PKT_END_FRAME?PKT_FULL:PKT_PARTIAL;
```

Listing 6. src/app/packet_trace.h. Length/filter checks precede copying. Reusing the same region limits additional SRAM to 11 B. The test independently checks the bytes and CRC on the host. Unknown frames containing UIDs are not published verbatim.

## 5. Distributed shared SRAM

Two SRAM owners provide 2 × 32 B per node, totaling 128 B of logical data. Each address is (UID, block, offset). mem.shared declares capacity. Data belongs to the respective owner, not to a shared physical address bus. Node3 is the observer and does not reserve additional blocks because of the stack margin. Arbitrary access to MCU addresses is not permitted.

Fig. 2. SRAM owners and direct peer read/copy.

OPEN returns the owner's epoch, initialized with a fresh nonzero nonce after reset. READ returns bytes and version. CAS permits a write only if epoch, bounds and the block's 32-bit version agree. On success, the version increases, and at UINT32_MAX an update is rejected. Serialization in the main loop prevents two successful writes with the same expected version.

```c
uint8_t rc=sm_validate(s,epoch,block,offset,len);if(rc)return rc;
*version=s->version[block];if(*version!=expected)return SM_CONFLICT;
if(*version==UINT32_MAX)return SM_EXHAUSTED;
memcpy(s->bytes[block]+offset,in,len);
*version=++s->version[block];return SM_OK;
```

Listing 7. src/app/shared_mem.h. One atomic version comparison and write to a bounded block. It does not guarantee persistence after reset or cache coherence.

COPY-IN (0x72) starts an asynchronous 32 B read via 0x70/0x71 from the other owner. The response is checked for ticket, UID, epoch and length, followed by local CAS. Host acknowledgement recovery examines the previous state and accepts only the next ticket before deciding whether to retry. A missing ACK is therefore not equated with a missing job. The operations assume a trusted local network, not security against malicious nodes.

```python
observed=job_status(s,l,owner)
if (observed['status']==OK and observed['ticket']==target
    and observed['state'] in (1,2,3)):
    return {**observed,'ack_reconciled':True,'start_attempts':attempt}
```

Listing 8. tools/nlp_shared_mem.py. ACK loss is resolved by reading the ticket and valid state. A retry is not made when the outcome is uncertain.

## 6. Comparative evaluation and methodology

The comparison addresses the technical contribution, rather than claiming that the individual components do not exist elsewhere. PJON [3] provides multi-master communication, Jacdac [4] offers self-description, services and updates, Firmata [5] and WoT [6] provide structured access, TinyOL [7] supports online learning, and Grace [11] provides digital detection. TeenyLIME [12,13] provides a common logical tuple space in sensor networks. NLP-BUS uses byte-addressed memory owners with CAS and integrates these functions on the same constrained platform.

Table 2. Comparison of features based on primary sources.

| System | Relevant capability | Comparison limitation |
| --- | --- | --- |
| PJON | Multi-master, single wire | No measured head-to-head hardware comparison. |
| Jacdac | Discovery, service description, updating | Higher nominal rate, no common testbench. |
| Firmata / WoT | Control or semantic description | Different abstraction levels. |
| TinyOL / Grace | Online learning / digital capture | Address separate aspects. |
| TeenyLIME | Tuple-space data sharing | Precedent for distributed shared memory. |

Table 2a. Measured build sizes, not an equivalent workload.

| ATmega328P examples | Flash B | Static SRAM B |
| --- | --- | --- |
| PJON 13.1 (4 stock builds) | 3,486-7,242 | 415-922 |
| Firmata 2.5.9 Standard | 13,156 | 1,097 |
| NLP-BUS 2.1.0, initial P | 18,648 | 1,376 |
| NLP-BUS before shared SRAM (P) | 19,108 | 1,386 |
| NLP-BUS with shared SRAM (Node2) | 21,888 | 1,501 |

The documentation of PJON SoftwareBitBang in the stable release 13.1 [17] reports 1.97-3.34 kB/s across modes, while Jacdac [4] uses a nominal 1 Mbaud and provides an STM32G030 example with approximately 14 kB of application code/3 kB runtime RAM. NLP-BUS measures 48 kbit/s raw D8 and a highest pooled useful throughput per condition of 1,236.643 B/s. The first two figures are not equivalent measures of goodput, and no numerical ranking is calculated. Grace employs a separate observation infrastructure, whereas NLP-BUS captures through an existing MCU. The 62.5 ns value refers to the timer quantum, not synchronization accuracy between nodes.

The stock PJON/Firmata applications were compiled for Uno at 16 MHz, but were not installed on NLP-BUS. The additional NLP-BUS features increase its footprint. No conclusion that NLP-BUS is smaller, faster or more energy-efficient than these systems can be drawn.

The physical testbench uses three ATmega devices at 16 MHz, a shared D8 line, three LEDs, two LCDs and DS3231. The experiments were conducted on distinct firmware generations: base 2.1.0 for E1-E3, a new RTC routine for E4/E5, Node3 v24 for decoded trace, and Node1/2 v23 with Node3 v24 for the integrated SRAM. The checks covered 48/500 kbaud, payload, RTT latency, initial and final failure, goodput of useful bytes, jobs between nodes, RTC quality and stack watermark. Statistical comparison relies on matched blocks rather than assuming independent observations for each packet. The standard E1/E4 test uses eight pairs of 200 requests per leg, 4 AB/4 BA, identical payload and rate, 250 ms timeout and up to two retries. The p-value is derived from 70 permissible balanced assignments. Goodput = useful bytes of successful logical requests / measured seconds. An initial failure means the first attempt failed. A final failure means the request failed after the permitted retries. RTC quality and CRC are independent criteria. Under overload conditions, the test was stopped and system recovery was verified before taking further measurements.

Negative and partial tests are recorded separately. A repeat after a firmware change receives a new identifier. Edge captures with an active observer are not mixed with the prespecified E4 blocks. The final long-duration test concerns services and read-only memory integrity, not continuous writing under saturation.

## 7. Experimental results from earlier generations (E1-E3)

The 2.1.0 reference test, lasting 150 min, yielded 23,308 successful host requests and 17,033 jobs between nodes, without final losses or recorded queue rejections. It is not equivalent to the subsequent shared SRAM revision. E1 examines RTC propagation in 8 matched pairs of the same requests.

Table 3. E1, controlled isolation of RTC propagation.

| E1 parameter | RTC on | RTC off |
| --- | --- | --- |
| Requests | 1600 | 1600 |
| First-attempt / final failures | 26 / 1 | 10 / 0 |
| RTT P50/P95 (ms) | 40.307 / 64.433 | 40.207 / 56.310 |
| Remote timestamps valid | 48/48 | 0/48 |
| Successful peer jobs | 477 | 469 |

The E1 difference is +1.00 percentage point in first-attempt failures (descriptive paired bootstrap 95% [0.5625, 1.50], p=0.02857). The 24 locked triplets had a median spread of 2.5 ms, P95 of 11 ms and maximum of 14 ms, not an externally measured absolute UTC error. RTC propagation is useful for shared timestamps, but adds traffic and does not improve the PHY.

Fig. 3. Matched comparison of RTC and peer operation: initial/final failures per 1,600 requests.

## 7.1 Controlled silencing and restoration of the RTC source

The complementary intermediate experiment on the refined revision records 130 common events and 260 echo probes across three phases: initial synchronization, temporary silencing of source propagation and restoration. All 16 initial failures were recovered, and 205/205 jobs between nodes and 1,332/1,332 RTC reads were completed. The time discrepancy concerns logical TX/RX timestamping, not electrical edges.

Fig. 4. Timestamping of actual NLP-BUS events. Top: measured software spread of triplets before, during and after RTC silencing. Bottom: actual variation in quality q0 (invalid), q2 (locked), q3 (holdover), q4 (reconvergence) on Node2/3. The colors of the original recording are retained.

Table 3c. Controlled source silencing, by phase.

| Phase | Locked/total | Locked median ms | P95 ms | Max. ms |
| --- | --- | --- | --- | --- |
| Initially | 48/54 | 3 | 11 | 14 |
| Restoration | 49/52 | 5 | 13 | 24 |

For 14 holdover triplets the median was 78.5 ms and maximum 88 ms. When quality was no longer valid, the LCDs showed a placeholder. After restoration, time and temperature reappeared. The measurement confirms the usefulness of the common time reference and the controlled detection of its loss. It does not demonstrate improved bitrate or UTC accuracy as measured by an external instrument. All points and states are included in the public JSON.

E2: partial run of 1,300/1,300 host requests, one final peer failure and downgrade to q4. In the independent diagnostic repeat E2R, 2,400/2,400 host requests and 538/538 peer jobs were recorded, with a highest pooled useful throughput per condition of 1,236.643 B/s (total useful bytes divided by the summed duration of the four blocks), rather than nominal bitrate. There were 234/240 remote q2 observations with observed relocking time windows.

Table 3a. E2R, 24 completed blocks (4 per condition).

| Payload B | Cycle s | Requests | Initial/final | P95 ms | Goodput B/s |
| --- | --- | --- | --- | --- | --- |
| 8 | 0.30 | 400 | 0/0 | 40.21 | 53.21 |
| 8 | 0.10 | 400 | 1/0 | 40.90 | 141.13 |
| 48 | 0.30 | 400 | 0/0 | 58.80 | 319.18 |
| 48 | 0.10 | 400 | 2/0 | 59.48 | 753.38 |
| 128 | 0.30 | 400 | 1/0 | 98.89 | 834.17 |
| 128 | 0.10 | 400 | 4/0 | 102.32 | 1236.64 |

Fig. 5. Measured useful E2R rate by payload size and cycle.

Three relocking episodes were observed (3.7492, 2.4427 and 1.7043 s) within the discrete sampling, with no final host/peer failures. At 128 B, the 0.10 s cycle does not guarantee the nominal offered rate: the duration of a real transaction imposes queuing/waiting.

E3 compares four host policies: no additional waiting, a fixed 22 ms wait, online Beta and a fixed 25 ms wait. The initial series stopped with 2,100/2,100 host requests but invalid RTC source and one final peer failure. In the measurable legs, online Beta log-loss was 0.0299987 versus a frozen prior at 0.0315441 and a fixed baseline prediction p=0.001 at log-loss 0.0286275. Superiority of the online prediction was not established.

Table 3b. E3, five matched repeats per policy.

| Policy | Requests | Initial/final | P95 ms | Mean additional wait ms |
| --- | --- | --- | --- | --- |
| none | 500 | 1/0 | 69.80 | 0.00 |
| fixed_22ms | 500 | 3/0 | 80.82 | 22.00 |
| online_beta | 500 | 2/0 | 78.47 | 12.19 |
| fixed_25ms | 500 | 2/0 | 84.00 | 25.00 |

Inference remains on the ATmega devices, while the online update-step test concerns the host. Online Beta improved log-loss relative to a frozen prior, but not relative to fixed p=0.001. The simple policy without additional waiting had lower P95 in these blocks. A more complex ML policy is not automatically preferred.

The earlier I²C failure was recovered by actually releasing the bus, with q1/2/2 attained in 3.760 s without reset, calendar write or firmware change, using an existing LCD routine. After autonomous RTC bus clear was integrated, during Node1 startup following a later OTA update, diagnostics reported SDA LOW, SCL HIGH, two pulses, lines HIGH/HIGH and zero failed recoveries. This is a different event from the earlier recovery without reset.

## 8. Experiment E4 (peer) and E5 (limits)

E4: eight balanced AB/BA pairs, 48 B, 0.30 s, two targets per cycle, identical payload/rate/RTC with or without peer requesters. In A, cooperation was enabled. In B, it was disabled. The comparison measures contention for the bus, not equivalent computational work.

Table 4. E4, all 16/16 blocks completed.

| Leg | Host | Initial/final | P95 ms | Goodput B/s | Peer |
| --- | --- | --- | --- | --- | --- |
| A | 1600 | 29/0 | 52.79 | 314.77 | 466 |
| B | 1600 | 13/0 | 39.70 | 317.41 | 0 |

Difference in initial failures +1.00 percentage point, descriptive 95% block bootstrap [0.50, 1.5625], exact restricted randomization p=0.02857. Mean paired P95 difference +9.710 ms. Both legs had zero final losses. The experiment demonstrates that jobs between nodes execute on the MCUs, not that offloading provides a positive speedup in every use case.

Table 5. E5, exploration of limits and controlled stop.

| Condition | Host | Initial/final | P95 ms | Observation |
| --- | --- | --- | --- | --- |
| normal control | 80 | 1/0 | 59.87 | Complete |
| larger payload | 60 | 2/0 | 109.51 | Partial q4 |
| normal control | 80 | 2/0 | 56.98 | Complete |
| 52 kbit/s speed probe | 80 | 4/0 | 75.72 | Complete |
| 56 kbit/s qualification | 19/24 | 12/5 | - | Failure |

At 128 B/0.30 s both receivers entered q4 although 60/60 host requests were successfully delivered. The source remained q1. Normal operation resumed after the test was stopped. Indications of transition from seq5085 to 5089 with confidence=0 suggest loss/delay of confirmation, not a proven physical cause. At 52 kbit/s 80/80 passed, with more retries. At 56 kbit/s qualification of two remote targets failed. The 48 kbit/s rate was considered preferable for normal operation.

## 9. Experimental digital observation

The first series under load recorded 16 fragments, 2-15 edges and zero full CRCs, with 96/96 host requests. In the repeat with controlled timing before and after the command, 19/20 complete packets were confirmed with CRC and a matched RTC token (4/4 quiet, 8/8 normal, 7/8 increased load). One capture filled all 104 positions. The effect of the instrument itself and the absence of analog observation are acknowledged.

The original repeat figure used the same NLP00 in three control conditions, hence the identical shape. The new series used nine different confirmed payloads at 48 kbit/s (UUUU, 0000, 1111, F0F0, NODE, BUS, SRAM, RTC, HELP), four at 52 kbit/s, and a repeat of AAAA after returning to 48 kbit/s. The data use a zero broadcast address, and bytes and CRC were verified before publication. One initial AAAA capture reached the 104-edge limit. The 16 short fragments of the first test were not confirmed by CRC and do not establish that the other node received a physically defective packet.

Fig. 6. Complete actual distinct UUUU and NODE frames at 48 kbit/s. The common header and different payload sequences are clearly visible.

Fig. 7. Magnified actual payload edges for UUUU, 0000, F0F0 and SRAM. Units are μs from the first payload byte.

Fig. 8. UUUU at 48 and 52 kbit/s within the same time window, together with two actual incomplete captures. The incomplete captures do not have a verified CRC.

Table 6. Complete decoded collection on Node3 v24.

| Payload B | Full frame B | Match / CRC | Duration ms |
| --- | --- | --- | --- |
| 0 | 16 | 3/3 | 3 / 4 / 3 |
| 48 | 64 | 3/3 | 13 / 13 / 13 |
| 128 | 144 | 3/3 | 30 / 30 / 30 |
| 146 | 162 | 3/3 | 33 / 34 / 33 |

12/12 frames matched byte-for-byte and by CRC, up to 162 B, with 3/3 complete captures of the earlier raw-edge type after installation. We do not claim raw capture of all edges for 162 B.

## 9.1 Correlation of failure, retry and actual response

In the new controlled test, Node3 was armed with filter 0xA0 for the echo response. At 48 kbit/s, 47/47 executed transactions completed with matching full decoded response. The next one was not executed because observer arming was rejected. The separate series at 52 kbit/s completed 22 requests, and the 23rd transaction (48 B) failed twice. The test was stopped and all three nodes were returned to 48 kbit/s. When the same payload/target was repeated, Node3 captured and verified 64 B (CRC OK), with a capture duration of 13 ms. The retry was performed in the same application, not with new firmware.

Table 6a. Same logical transaction after rate change.

| Rate kbit/s | Attempt | Host RTT ms | Node3 response | CRC |
| --- | --- | --- | --- | --- |
| 52 | 1 | 257.067 | 0 B | N/A |
| 52 | 2 | 260.832 | 0 B | N/A |
| 48 | 3 | 34.839 | 64 B | OK |

Fig. 9. Measured times of the two timeouts and the confirmed retry. This is not an electrical waveform.

The absence of a response does not imply absence of an electrical signal or prove the root cause of a fault. The first two captures ended without decoded bytes. The third capture directly demonstrates successful recovery of that specific logical transaction. No waveform failure is attributed to the same packet when it has not been captured.

## 10. Shared SRAM experiment and integration

The memory owners' revision uses 1,501 B of static SRAM (previously 1,386 B). Node3 retains 1,618 B and serves as observer. The first test confirmed 26/26 checks and 20 peer copies, then stopped because the starting ACK was lost. The subsequent read showed Node1 ticket11 completed, Node2 ticket10. A check of the previous state and ticket was added, with limited retry only when inactivity is confirmed.

Table 7. Experimental SRAM verification.

| Test | First | Repeat |
| --- | --- | --- |
| Checks | 26/26 | 27/27 |
| Peer pairs | 10/12 | 12/12 |
| Verified peer copies | 20 | 24/24 |
| CAS contention / one winner | Not performed | 5/5 |
| Independent Node3 capture | Not performed | 37 B, CRC OK |

During the repeat, both devices initiated mutual reads and local CAS, with 0.7 s of host silence per round. Verification covered 128 B of data across the four independent blocks, rejection of incorrect epoch/boundaries and stale version. Median duration of the entire pair, including deliberate silence and the checks: 1.195 s. In each contention the host won and stale peer CAS was rejected. The reverse winner scenario or broader cache coherence had not been demonstrated.

## 10.1 Earlier integrated v23/v24 run

Table 8. Historical integrated v23/v24 observation.

| Node | Successful peer jobs | Final losses | Min. stack B | Blocks SHA/version |
| --- | --- | --- | --- | --- |
| Node1 | 3,844 | 0 | 284 | 252/252 |
| Node2 | 7,982 | 0 | 290 | 252/252 |
| Node3 | 5,148 | 0 | 213 | Observer |

The earlier v23/v24 run lasted 150.46 min and recorded 23,544 successful host transactions (7,848 USB, 15,696 BUS), no final losses or resets, 348 initial BUS failures that were all recovered, 16,974 peer jobs, 499/499 valid RTC sampling triplets and 504/504 SRAM checks. The memory checks establish the integrity of four blocks using SHA-256 and version numbers, not a long sequence of writes. The shared-memory build occupies 1,501/2,048 B of SRAM on Node1/2, and the trace build occupies 1,618/2,048 B on Node3. The minimum stack watermarks of 284/290/213 B represent observed margins, not a general guarantee.

Fig. 10. Number of actual peer executions per CPU, minimum stack margin and shared SRAM checks.

## 10.2 Automatic I²C recovery during integrated observation

The earlier corrected startup detected SDA=LOW and SCL=HIGH and released the lines with two pulses. During the earlier 150.46 min v23/v24 run, two additional activations of the RTC driver produced eight pulses each. The counter changes were observed at 2,294.723 s and 5,374.166 s from the start of sampling. After each release, both lines were HIGH, with no failed source recoveries and 499/499 valid q1/q2/q2 samples. These are host observations, not the precise timestamps of individual SCL edges.

Fig. 11. Discrete recorded RTC states during initial recovery without a reset (q1 at the source at 1.554 s and q2 at the receivers at 3.760 s), alongside measured pulse counts from integrated recovery. SCL/SDA were not connected to the D8 recorder. No invented I²C waveforms are presented.

An earlier controlled observation of the recovery routine over 68.17 min recorded 10,689 host transactions, 7,654 peer jobs, 87 initial failures that were all recovered and 242/242 valid time samples. The operator stopped the test to perform stress testing, not because of a failure. This was not a completed 150 min test. The individual tests remain separate from the final run.

## 10.3 Repeatability and comparison of our own versions

Table 9. Observed differences, not an equivalent speed benchmark.

| Version or change | Host / peer | Initial/final failures | Duration or specific result |
| --- | --- | --- | --- |
| Initial 2.1.0 | 23,308 / 17,033 | 264 / 0* | 150 min |
| Autonomous RTC bus clear | 10,689 / 7,654 | 87 / 0 | 68.17 min, stopped by operator |
| Node3 full packet capture | 12 / 12 frames | 0 CRC failures | Up to 162 B |
| Shared SRAM, initial | 20 copies | 1 missing ACK | Ticket verified |
| Shared SRAM, repeat | 24/24 copies | 5/5 CAS contention tests | 1.195 s paired median |
| Historical v23/v24 | 23,544 / 16,974 | 348 / 0 | 150.46 min, 504/504 SRAM |
| Final v28 | 23,652 / 16,962 | 280 / 0 | 150 min, 124/124 SRAM |

*The 264 first-attempt failures come from packets_first_failed in the initial 150-minute recording. Counters are not pooled across tests. The tests differ in firmware, workload and time window. A change in the counts does not establish a speedup without equivalent work.*

## 11. Discussion, limitations and conclusions

The empirical contribution is the integration of collaboration, self-description, tracing and recovery on a very small MCU network. Packet integrity and timing integrity are distinct properties. E5 demonstrated successful communication while RTC quality deteriorated. Likewise, a missing ACK in shared memory did not establish that the operation had failed. The limitations of the recorder and the additional cost of peer traffic are reported explicitly.

Limitations include one three-MCU installation, a small number of matched blocks, no measured performance comparison against external protocols on the same setup, and no universal guarantee of actual rate or integrity following a reset. SRAM is not a physically unified memory, and reduced RAM consumption for an equivalent workload was not demonstrated. TinyML did not demonstrate superiority over the best simple rule. Energy use and scalability to more nodes were not measured.

Data and code availability. Programs, tests and public records are available in repository [14] under the MIT license. Firmware generations and incomplete runs are distinguished. Production keys and raw frames containing private UIDs are not published.

## 12. Mapping evidence to results

Figures and actual recordings are integrated in the [unified technical and scientific report](NLP_BUS_Research_Analysis_EN.pdf). The original numbering of this source text is retained for traceability. Data: NLP_BUS_Research_Results_20261226.json, NLP_BUS_Waveforms_Recovery_20261226.json.

The following public files support repeated analysis: docs/NLP_BUS_Experimental_Data_20261225.json (summary, initial and integrated firmware), docs/NLP_BUS_RTC_Recovery_20261225.json (recovery sampling), and docs/NLP_BUS_Waveforms_Recovery_20261226.json (real ticks, payloads, response times and diagnostic counters). E1-E5 and compilation results are mapped in docs/NLP_BUS_Research_Results_20261226.json. The tools/verify_research_data.py verifier is read-only and requires no hardware. The technical report includes detailed tables, raw measurements without private UIDs and additional figures. GitHub retains the published technical material and detailed checks of the evidence.

## 13. Application revision v25 and repeat validation

The v25 application was transferred to all three existing ATmega devices (621/621 pages, 16.739 / 50.411 / 49.321 s). Initial RTC detection gained up to four attempts with delays of 1, 5 and 20 s. The diagnostic C tests confirm recovery after temporarily low SCL without rewriting the calendar or falsely reporting valid time quality. The post-OTA state was q1/q2/q2. Stage 0/1 remained unchanged.

SRAM copying gained a 32-bit operation_id. On physical hardware, 4/4 bidirectional copies had an exact job identity, data match and one version increment. All 4/4 stale CAS operations were rejected, and 8/8 before/after checks of the original blocks passed. SRAM remains volatile and was restored after OTA under a new epoch. Without a confirmed ACK, the host distinguishes the observed final state from proof of the writer.

With atomic TCNT1 reads, 9/9 matched local and remote predictions agreed on the same CPU and rate. The median for local and peer inference was 163 cycles, with a peer RTT of 16 ms. Remote computation is real, but transfer costs more than individual inference. The cost of collaboration was confirmed, not higher throughput under the same complete production workload.

Fig. 12. New actual D8 edges captured using v25 at 48 kbit/s, 3/3 complete captures with CRC. The same physical image appears in the technical report. Separately, 8/8 complete decoded frames of 16-162 B were captured without claiming observation of every edge in the longer frames.

All 15/15 SHA-256 hashes of archived sources were verified. The 10,900 anonymized requests from E1, E2R, E3 and E4 are available as CSV, including the incomplete E3 block. The verifier recalculates counts, latency, goodput and paired E1/E4 quantities. All 59 Python tests, six native C suites and six published HEX images passed offline validation. Host FINISH/RUN reconciliation was tested in a mock and is not presented as physical injection of a missing ACK. The earlier 150.46 min test remains evidence for v23/v24, not v25.

Initial short test: 80/90 s observed duration, 5/5 samples and no final losses, but FAIL on the duration criterion. The last sample was corrected to start after the deadline. The repeat lasted 99 s, with 6/6 valid samples, 258/258 host transactions (86 USB, 172 BUS), five recovered initial failures, 188/188 peer jobs, no final losses or detected resets, a minimum watermark of 214 B, and valid RTC in every sample. PASS against the stated short-test profile (200 B stack, no final losses and valid RTC). This was not a multi-hour soak test.

## Node rejoin, congestion and rate recovery (v26)

The v26 application was installed on the same three ATmega nodes via USB/NLP-BUS, with 621/621 verified pages. Stage 0 and Stage 1 remained unchanged. The four SRAM blocks were saved and restored byte-for-byte under new epochs.

**Rejoin (E07).** On the real v25 network, the host deliberately concealed five actual Node3 responses and one discovery observation. Two intentional final failures, 11 degraded-state samples and no final failures on healthy nodes were observed. Node3 rejoined at 48 kbit/s, retaining its counters. There was no physical disconnection. node_health.py keeps a registry of expected UIDs, counters and RTT per node. adaptive_link.py permits operation of a healthy subset, periodic discovery and requalification before reducing the rate.

**Queue and lease expiry (E08).** tx_queue_deadline.h and main.c retain the initial enqueue time and discard frames that have not started, or would be retried, after 600 ms. phy_app.c protects the buffer used by an active transmission, finishes transmission before changing the rate and restores the receiver without actively driving the line HIGH. At 48 kbit/s and 500 kbaud, 1,834 requests of 48 B were offered over 10.427 s without renewing the lease. No exact echo was observed before reversion, and all 1,834 remained unobserved by the end of observation. This is deliberate congestion, not the usual loss rate. Node1's queue-drop counter increased by 1,635.

Table 9a. Queue and lease-expiry test (E08).

| Node | Expired queue entries | Not started | Rate-change drops | Lease reversions | Subsequent watermark (B) |
|---|---:|---:|---:|---:|---:|
| Node1 | 0 | 0 | 2 | 1 | 266 |
| Node2 | 0 | 0 | 1 | 1 | 272 |
| Node3 | 5 | 5 | 1 | 1 | 204 |

After physical lease expiry, all three returned to the baseline of 12 kbit/s / 250 kbaud and were requalified at 48 kbit/s / 500 kbaud. The native C tests also exercise a LOW line, rollover and active-transmission protection using simulated registers, not a physical short circuit.

Fig. 13. Three of three exact digital D8 captures after recovery, with CRC and actual Timer1 ticks. They do not record the fault itself.

Short check: 100.4 s, 6/6 valid samples, no final losses and a minimum watermark of 204 B. The short physical test completed 258 host requests and 191 peer jobs, with five first-attempt recoveries and no detected resets.

All 65/65 Python tests, eight native C suites and six reproducible HEX images passed. Controlled host-side loss injection, congestion and lease expiry do not demonstrate resistance to physical disconnection or electrical noise. The previous 150-minute experiment was not a test of this version.

## Stack safety and shared trace memory (v27)

The v27 application was installed on the same three ATmega nodes, with 621/621 OTA pages verified. Stage 0 and Stage 1 were unchanged, and four SRAM blocks were restored byte-for-byte under new epochs. The initial mailbox check was interrupted by the start of the next test. An independent repeat after stress testing completed successfully. Edge tracing and decoding share an exclusive 208 B buffer: up to 104 timing intervals or one complete decoded frame of up to 162 B, not both simultaneously.

**Code and correction.** In main.c, 14 response paths construct the payload inside the final frame (b+14), rather than holding two separate arrays on the stack. app_frame skips memcpy only if the addresses match. service_tick is not inlined into main, so the RTC/LCD stack frame is not allocated during handle. In phy_app.c, phy_trace_busy checks the actual owner (mode==TRACE), not merely the state declared by the ISR. When the ISR reaches 104 edges, FULL appears before main hands over the buffer. phy_trace_packet_reset rejects a change of ownership while mode remains TRACE. The native C test reproduces this exact interval and verifies that the pulse intervals and count are not altered.

**Static analysis.** Both ATmega328PB trace HEX images were reproduced byte-for-byte using avr-gcc 7.3.0, LTO and -fstack-usage. The static .su records and disassembly give a conservative sum of active calls and one non-nested ISR. The sole computed jump was verified against the actual HEX words, with seven targets inside the caller. Tail calls are summed conservatively. This bound applies to the specific ELF/HEX and normal control flow. It does not prove resistance to memory corruption or electrical failure.

Table 9b. Memory quantities for v26 and v27.

| Quantity (B) | v26 | v27 |
|---|---:|---:|
| Node3 static SRAM | 1,631 | 1,631 |
| main, compiler frame | 57 | 2 |
| handle, compiler frame | 137 | 108 |
| Conservative stack + ISR | 235 | 156 |
| Remaining under analysis | 182 | 261 |
| Minimum observed watermark | 202 | 286 |

Fig. 14. Comparison of the measured watermark with the conservative compiler-derived remaining margin. The watermark is an approximation, not equivalent to a formal proof.

**Matched short tests.** Both versions used the same setup with RTC, peer, LED and LCD operating at 48 kbit/s / 500 kbaud. Four blocks of 18 requests (payload 16, 48, 146 B), alternating full packet capture and raw trace, plus three 162 B offers using 0x55 up to the edge limit. v26: 72/72 exact echoes, no recoveries, 4/4 full packets, 4/4 exact raw captures and 3/3 captures of 104 edges. v27: 72/72 echoes, no recoveries, 4/4 full packets, 4/4 raw captures and 3/3 captures of 104 edges. Available bytes before the cap were also checked: 3/3 identifiable known broadcast prefixes in v26 and 2/3 in v27. One v27 capture reached the cap without exact identification and is recorded as unconfirmed. Incomplete recordings are not presented as complete packets with valid CRC. The comparison concerns stack use and operation, not universal protocol superiority.

Fig. 15. New actual digital D8 edges from v27. The valid short captures were confirmed by independent decoding and CRC. The long capture is explicitly limited to 104 edges and lacks a full-packet CRC.

Short v27 validation: 99.5 s, 6/6 valid samples, 255 host requests, 191 peer jobs, four recoveries, no final losses and no detected resets. Minimum watermark 286 B. 65 Python tests, eight native C suites and six reproducible HEX images.

**Reset/WDT limitation (E05).** Examination of root_start.S and main.c confirmed that MCUSR is cleared before application operation. Uptime continuity is checked. During the three known scheduled OTA updates, discontinuity was observed on 3/3 nodes using the same uptime_continuous function. The cause was known from the OTA procedure, not from a reset register. No particular cause is assigned to an unplanned reset. A main-loop watchdog was not enabled without a validated maximum execution time and safe recovery policy. Stage 0/1 was unchanged.

## Transaction identity and matched CPU/SRAM collaboration (v28)

The v28 application was installed via USB/NLP-BUS on the three ATmega nodes, with 621/621 OTA pages and no change to Stage 0/1. The Node3 trace HEX remained byte-for-byte identical. The four SRAM blocks were retained during upgrade under new epochs. Temporary data was used in the experiments, and all 4/4 blocks were restored exactly afterward within the same epoch, allowing normal version increments.

**Identity and security boundaries (E11).** Extended SM_REQ appends a 32-bit operation ID, which is returned with the replay flag. The host checks action, owner/UID, ticket, operation ID, length and valid CRC. SM_JOB_CTL also echoes the optional non-zero query nonce when included in the extended request. The peer read response is checked against the operation ID and original scope. The last successful CAS retains exact identity, block/offset/length and verifies the current bytes/version before returning a replay ACK. Reuse of the same identity with a changed request is rejected. Each subsequent successful write evicts the cache. If an ACK is lost and the cache is evicted, read-back proves the state only, not the writer. Additional static SRAM cost is 22 B (1,540 B on memory owners). The OTA root retains Chaskey-12 for manifest/page/image. CRC, UID and transaction IDs in runtime commands are not cryptographic authentication. A trusted physical line remains an assumption. The controlled issuer host maintains a private ledger of UID/region/version and padded image hash+length before generating the MAC, preventing different bytes for the same version through the CLI. This is not immutable against someone with the authentication key or control of the PC.

**Physical negative transaction tests.** On each of the two memory owners, one actual CRC-valid CAS reply was deliberately hidden from the host. A retry with the same identity returned a replay ACK and the version increased only once. The same ID with a different payload, a stale version and a wrong epoch were rejected. After cache eviction by another successful write, recovery returned OUTCOME_UNKNOWN (verified state, not writer). Repeating the peer copy returned the same ticket/version, and a modified body with the same ID was rejected. This is controlled injection of observation loss at the host, not a physical line fault. Neither transaction identity nor CRC proves resistance to an active malicious node.

**Matched useful workload (E13).** Eight pairs of 32 B transfers, covering both directions and two blocks, used alternating order for host-mediated read+CAS and peer read+local CAS. Data, initial target value and final verification were exactly the same. Both approaches completed 8/8 with one version increment, transferring 256 useful bytes per approach. Timing began at host start and ended at read-back. The first comparison polled peer status every 25 ms. Byte counters refer to actual host outgoing bytes and observed memory-service replies, not total D8 traffic.

Table 9c. Matched SRAM workload (E13).

| Quantity | Host-mediated | Peer |
|---|---:|---:|
| Median latency (ms) | 76.46 | 563.371 |
| P95 nearest rank (ms, n=8) | 101.812 | 735.799 |
| Aggregate useful B/s | 435.432 | 67.309 |
| Host TX bytes | 1,272 | 2,862 |

Median paired difference, peer minus host: 496.017 ms. The small sample does not establish universal speedup or equivalent concurrent physical RAM. In 8/8 host/peer contention tests with the same initial CAS version, exactly one write was accepted, the version increased once and the final bytes were correct (host 8, peer 0). Physical address spaces were not unified.

A second controlled test delayed host CAS by 0, 100, 300 and 650 ms after start, with both directions at each value. All 8/8 trials had one accepted write and one new version. At 0 ms the host was accepted in both directions. At the three larger delays the peer was accepted in all six trials. This establishes an effect of arrival timing, not a general fairness estimate.

**Investigation of retries and host improvement.** Initial Node2-to-Node1 copy tests systematically required two attempts, as already observed in v25. In four matched pairs with the Node3 recorder active, rapid 25 ms telemetry gave 2/4 first-attempt completions versus 4/4 with an initial 350 ms silence. There were 4/4 and 4/4 exact 77 B SM_RESULT replies with CRC. The difference is associated with extra polling traffic, not a proven electrical cause. wait_job/wait_copy was implemented with 100 ms initial silence and 100 ms status polling, the same job identity and no mutation retry. Eight new matched pairs, using the same data and order, produced 7/8 first-attempt host completions and 8/8 peer completions, with medians of 69.879 and 176.333 ms respectively. Aggregate useful goodput was 232.915 and 173.995 B/s. This is not claimed as a causal hardware speedup. The change concerns the host observation rate. Initial and repeat experiments remain separate. The new sm-copy --wait-copy option was tested through the actual CLI mailbox: two attempts, 2,543.883 ms total, exact final state and restoration of the original bytes. Mailbox delay is distinct from direct COM testing.

**Equivalent CPU work.** Eight identical TinyML inputs (12-64 kbit/s) were executed locally on Node1, host-mediated on Node2 and from Node1 to peer Node2. All 8/8 results were identical. Median CPU time: 113.5/113.5/112.5 cycles. Median RTT for local host 3.242 ms, host-to-remote 19.142 ms and peer dispatch 21.0 ms. Peer time measures dispatch to result, not scheduled waiting. Full host observation time is recorded separately. Node1's periodic job was restored with its original configuration, and peer counters were deliberately restarted for the eight separate trials. The result demonstrates real computation transfer and the associated communication cost, not necessarily acceleration.

Fig. 16. Real paired latencies for the same SRAM workload before and after lower-rate polling, and RTT for identical CPU inputs. RTT axes use ms. CPU cycles are a separate quantity.

**Packet observation.** One of one identified full peer SM_REQ decodes with CRC. UIDs and exact addressed bytes are not public and remain in the private archive. Two of three new digital broadcast recordings were exact in the first series. The incomplete SRAM capture was repeated, with 1/1 exact repeat. All successful captures have actual Timer1 ticks.

Fig. 17. Digital D8 edges after the experiments. The broadcast captures separately check physical operation and are not the pulses of private addressed CAS/peer packets.

Final short v28 validation: 100.9 s, 6/6 valid samples, 255 host requests, 189 peer jobs, one recovery, no final losses and no detected resets. Minimum watermark 286 B. 77 Python tests, eight native C suites, six reproducible HEX images. The controlled setup was not tested against an active malicious participant or electrical interruption during flash writes.

## E14: Matched physical comparison of TinyML and a rule

The installed v28 firmware and frozen Q8 model 1 remained unchanged throughout all tests. The logistic regression model was trained on 568 earlier physical packets, with 600 validation samples at 48 kbit/s only. It does not take load, queue state, payload or node identity as input features. The earlier E3 was incomplete (20/32 full blocks and one partial block of 100 requests). It is not combined with the new E14.

**Preregistration and design.** Two passes at 12/24/36/48 kbit/s in reverse order, with two pairs at each rate on each pass and balanced AB/BA ordering. Sixteen pairs = 32 blocks, 24 requests of 48 B per block (768 in total), alternating between Node2 and Node3, with identical payload hashes and nominal 200 ms slots. Each pair shared the same eight preceding warmup requests. The frozen TinyML policy proposes a 22 ms hold only when P(success)<0.98. The simple rule proposes a 22 ms hold when at least one initial failure occurs during the shared warmup. The hold is applied after the scheduled slot. Actual RTT is distinguished from slot latency, first-attempt failures from final losses, and actual offered rate from goodput. Future outcomes were not used for prediction. RTC, peer jobs, LEDs and LCDs were active. The rates were confirmed through physical qualification and stack/RTC checks at the beginning and end of each session.

**Incomplete first run.** 16/32 full blocks, 384 requests, 4 initial failures and 0 final losses. The diagnostic assertion after the last adaptation pair failed without recording the exact field. The controller recovered and operation of all three nodes was independently confirmed. The first run is retained as incomplete. A new complete run was performed with every diagnostic sample logged, renewal before each node and up to three RTC checks separated by a diagnostic pause. The new run recorded 0 diagnostic sample rechecks. No arbitrary cause is assigned to the earlier assertion failure.

**Results of the complete main comparison.** 32/32 blocks, 384 requests per policy. Both policies made the same hold decision in 16/16 pairs, with different decisions in 0/16. All numerical comparisons use physical matched pairs, even where the policies made the same decision.

Table 9d. Main E14 comparison (identical policy decisions).

| Metric | Frozen TinyML | Rule |
|---|---:|---:|
| First-attempt failures / requests | 3/384 | 0/384 |
| Final losses | 0 | 0 |
| Median RTT (ms) | 60.365 | 60.445 |
| P95 RTT (ms) | 142.536 | 147.434 |
| Median slot latency (ms) | 61.488 | 60.947 |
| Useful goodput (B/s) | 239.772 | 239.982 |
| Actual offered rate (req/s) | 4.995 | 5.0 |

Fig. 18. First-attempt failures and useful goodput by rate, from the complete physical blocks of the main run. Goodput is not the theoretical PHY bit rate.

**Shadow online training and held-out evaluation.** The host updated a Beta-binomial challenger by rate/node using the first eight pairs (warmup and both arms), with a prior of eight effective observations derived from the initial training counts and Beta(1,1). It was frozen after the eighth pair, before the eight held-out pairs. The parameter artifact is public, with no UID and no deployment. The rule-based probability estimate uses training counts plus only the shared preceding warmup, with Laplace smoothing. The frozen model uses only the on-device prediction available in advance. Brier score was computed on the original p, and log loss with clipping at 0.001-0.999. The held-out set contained 384 outcomes with two first-attempt failures.

Table 9e. E14 held-out forecast evaluation.

| Held-out | Brier | Log loss |
|---|---:|---:|
| Frozen TinyML | 0.005203 | 0.036973 |
| Rule | 0.005686 | 0.046761 |
| Frozen shadow online | 0.005287 | 0.037102 |

Mean paired Brier difference frozen−rule: -0.000483, 95% block-bootstrap [-0.000759, -0.000118], exact sign-randomization p=0.055. Frozen−online: -8.4e-05, 95% block-bootstrap [-0.000315, 0.000178]. With only n=8 held-out pairs, a single physical installation and potentially rare failures, this does not establish generalization to other hardware or overall model superiority.

Fig. 19. Brier/log loss for the held-out forecasts and, separately, the physical test near the workload limit. Scores from the main and stress runs are not pooled.

**Separate 48 kbit/s stress test.** Eight preregistered pairs with 40 ms slots (nominal 25 req/s, 1,200 useful B/s). The main run remained separate. The state was complete with 8/8 full pairs, 384 requests actually offered across the arms and 0 final losses. In all 8/8 stress pairs, the policies made the same decision. There was no differential intervention, and the goodput differences are not causal effects of TinyML. Partial runs are not counted as complete pairs. The shadow prediction remains frozen and is not trained on the stress run. In the complete pairs, TinyML/rule goodput was 1068.234/1093.598 B/s, the actual rate was 22.255/22.783 req/s, and late slots numbered 116/132. Lease expiry and restoration of 48k/500k were verified.

**Comparability with other protocols (E17/E18).** PJON SoftwareBitBang in the pinned revision 2db76ac uses active HIGH and recommends a pull-down, and specifies pin10 for ATmega328PB. In contrast, the existing NLP-BUS D8 uses a 3.3 V pull-up and open-drain 5 V AVR devices. No unsafe or non-equivalent PJON installation was attempted. The previous StandardFirmata/PJON compile-only measurements are retained as such. Firmata addresses a comparable host GPIO use case, while Jacdac uses a different PHY/architecture and already has documented self-discovery. See the primary sources in the bibliography. The recorder with a nominal 62.5 ns tick at 16 MHz observes digital threshold crossings, not analog voltage, rise time, overshoot or EMC. Six of nine earlier OTA paths were exercised, since Node2 USB access was not physically available. No wiring was moved.

Fig. 20. New physical digital D8 broadcast edges after the experiments. Incomplete attempts remain in the data, with only exact CRC-valid captures shown.

A final short check of the same v28: 98.7 s, 6/6 valid samples, 255 host requests, 189 peer jobs, 2 recoveries, 0 final losses, 0 detected resets and a minimum watermark of 286 B. Neither the production TinyML model nor the firmware was changed.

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
| RTC node states (151 time windows) | 453/453 |
| Valid LCD samples (2 nodes) | 302/302 |
| Minimum watermark Node1 / Node2 / Node3 | 333 / 339 / 286 B |

All 280 initial D8 failures were recovered through retries. This does not mean that no initial errors occurred. The 23,652 figure includes both USB and D8 counters and does not correspond to unique user requests. The peer job counts by node were 3,848, 7,964 and 5,150, with 66, 11 and 113 retries respectively. A total of 31 sets of reads were made across the four SRAM blocks (128 B distributed between Node1/2), approximately every 300 s, including the start and end. The SHA-256 digests, epochs and versions of every block remained unchanged across all sets. The reads were read-only. We do not claim continuous copying or CAS exercise during every interval, nor testing of the entire SRAM.

Fig. 21. Actual cumulative host/peer counters, recoveries and available stack watermark in the new v28 test, taken from the same file of 151 samples. The 200 B threshold is an acceptance criterion, not a measurement.

The public anonymized v28 samples now include allowlisted USB/D8 counters, alias session/process identifiers, uint32 uptime, per-node peer counters, GPIO and LCD data. The tools/verify_final_v28_data.py script reconstructs the changes and independently checks continuity of the time counters, rather than merely accepting the summaries. This detection does not constitute reading the reset cause from MCUSR.

Conclusion: this specific test completed successfully with zero final losses and no detected resets. The firmware, six HEX files and trained model remained unchanged. In E13, peer latency fell from 563.371 to 176.333 ms following reduced polling. The corresponding host median was 69.879 ms (8/8 on both paths). The intervention demonstrates the effect of monitoring traffic, not a proven electrical collision. In E14, both policies made the same decision in 16/16 main and 8/8 stress pairs, so no TinyML superiority is established. The prior physical D8/RTC digital captures remain identical. The broadcast captures are not causally attributed to failures in the new 150-minute run, in which no new pulse capture was made. This result applies to this installation and is not a general guarantee of production stability.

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

In the disagreement subset, frozen ML introduced a 22 ms hold and the rule a 0 ms hold. First-attempt failure differences per pair were +3, +4, +4, with exact two-sided sign-randomization p=0.25. All 960 requests across the arms completed with 0 final losses. Median slot latency in the disagreement subset was 351.142/40.691 ms (ML/rule), not the actual RTT of 40.135/40.072 ms. Useful goodput was 303.449/309.963 B/s. Brier scores across all complete arms were 0.055254, 0.053130 and 0.056135 (frozen ML, rule, frozen Beta). With only three disagreement pairs and one installation, this observation does not establish general superiority of the rule, but it does not support a claim of TinyML superiority. The model was neither retrained nor redeployed, and no new runtime policy was imposed.

Fig. 22. Same SRAM workload, accepted writes in competing CAS, and measured first-attempt failures only in the three E20 pairs with genuinely different decisions.

**Physical digital captures.** After returning to 48 kbit/s, LOAD, RULE and ML were captured (74, 82 and 60 edges respectively). Reconstruction produced 3/3 exact broadcast frames from ticks, with independent CRC-16/CCITT verification. The pulses are actual, separate tests performed after the experiment, not captures of the missing SRAM responses or E20 failures. Timer1 resolution of 62.5 ns is not certified accuracy and does not measure analog parameters.

Fig. 23. Actual D8 edges after E20, with complete decoded broadcast characters LOAD, RULE and ML.

The additional evaluation confirms the correctness of active transfers and owner-serialized CAS under contention, as well as the reliability of recomputing the published measurements. It also documents an actual monitoring limitation, the volatile epoch limitation and a negative result for the TinyML policy under test. It does not claim peer acceleration or an equivalent benchmark against other physical buses. The HEX files and v28 firmware remain unchanged.

## Declarations and data availability

AI-use declaration. ChatGPT/Codex was used to assist with implementation, analysis, checks and writing. This text is technical documentation of the open-source project.

Open-source code, releases and anonymized experimental data: https://github.com/DolceVii/From-Prompt-to-Silicon (MIT license for the code, as stated in this historical report). The v28 data, actual tick captures and offline verifiers are available in the repository. Private UIDs and keys are not published.

## References

[1] Microchip/Atmel. ATmega328P Datasheet. https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf

[2] Microchip. ATmega328PB Datasheet. https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/40001906C.pdf

[3] PJON. Multi-master communication library. https://github.com/gioblu/PJON

[4] T. Ball et al. Jacdac: Service-Based Prototyping of Embedded Systems, PLDI 2024. https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/

[5] Firmata. Protocol documentation. https://github.com/firmata/protocol

[6] W3C. Web of Things Thing Description 1.1. https://www.w3.org/TR/wot-thing-description11/

[7] H. Ren, D. Anicic, T. A. Runkler. TinyOL: TinyML with Online-Learning on Microcontrollers, 2021. https://arxiv.org/abs/2103.08295

[8] N. Mouha et al. Chaskey: An Efficient MAC Algorithm for 32-bit Microcontrollers, 2014. https://eprint.iacr.org/2014/386

[9] ISO/IEC 29192-6:2019. Lightweight cryptography: Message authentication codes, Chaskey-12.

[10] NXP. UM10204 I²C-bus specification. https://www.nxp.com/docs/en/user-guide/UM10204.pdf and Analog Devices. DS3231 datasheet. https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf

[11] L. Harms, C. Richter, O. Landsiedel. Grace: Low-cost time-synchronized GPIO tracing for IoT testbeds. Computer Networks 228 (2023), 109746. https://doi.org/10.1016/j.comnet.2023.109746. Earlier conference paper: DCOSS 2022, pp. 9-16, https://doi.org/10.1109/DCOSS54816.2022.00013.

[12] P. Costa et al. TeenyLIME: Transiently Shared Tuple Space Middleware for Wireless Sensor Networks, 2006. https://www.microsoft.com/en-us/research/publication/teenylime-transiently-shared-tuple-space-middleware-wireless-sensor-networks/

[13] P. Costa et al. Programming Wireless Sensor Networks with the TeenyLIME Middleware, 2007. https://www.microsoft.com/en-us/research/publication/programming-wireless-sensor-networks-teenylime-middleware/

[14] Georgios Kourtidis. From Prompt to Silicon / NLP-BUS. https://github.com/DolceVii/From-Prompt-to-Silicon

[15] NIST/SEMATECH. Randomized block designs. https://www.itl.nist.gov/div898/handbook/pri/section3/pri332.htm

[16] Python, pySerial, AVR-GCC/avr-libc, AVRDUDE, ReportLab and PyMuPDF: the exact versions, sources and licenses are documented in the technical report and repository NOTICE [20].

[17] PJON 13.1, SoftwareBitBang (pinned revision 2db76ac). https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/README.md

[18] Firmata Arduino 2.5.9. https://github.com/firmata/arduino

[19] M. Maróti et al. The Flooding Time Synchronization Protocol. ACM SenSys 2004. https://archive.isis.vanderbilt.edu/node/3598

[20] J. Elson, L. Girod, D. Estrin. Fine-Grained Network Time Synchronization Using Reference Broadcasts. OSDI 2002. https://www.usenix.org/conference/osdi-02/fine-grained-network-time-synchronization-using-reference-broadcasts

[21] PJON v13.1 (2db76ac), SoftwareBitBang reference implementation. https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/SoftwareBitBang.h

## Additional E21/E21b architectural evaluation

The design properties, SRAM budget and comparisons of recovery against a single attempt and against a new transaction identity are documented in [ARCHITECTURE_EVIDENCE_GR.md](ARCHITECTURE_EVIDENCE_EN.md) and on pp. 43-44 of the unified report. Local TinyML predicts bus behavior, not an equivalent distributed DNN.


## Practical example: D8 application transfer

On 1 January 2027 the host sent a known Analyzer v1.7 application image through the AVR gateway over D8 at 48 kbit/s (host USB 500 kbaud). The passive PA7 receiver accepted 198 ordered data chunks, reconstructing all 15,768 B. Three rounds of 200 protected frames (600 total) with 120 ms pacing took 74.39 s on the sender; no reverse acknowledgement was used. Redundant rounds are included in this duration.

One-time local pairing and HMAC-SHA256 checked authenticity and integrity. USB readback independently matched the published FAP byte for byte and by SHA-256. With explicit local launch control, the received file ran, displaying synchronized RTC, 25 °C, three observed IDs, 128 valid CRC frames, zero CRC errors and zero drops. The receiver reported Reject=0 and Qdrop=0. USB was used for receiver bootstrap, pairing, observation, readback and launch control, not the transferred FAP payload. This is not a full firmware flash, automatic unattended installation, reverse ACK or confidentiality guarantee. Stop counters include intentional wrong-rate transition and do not establish payload corruption.

FAP SHA-256: `ada0d0fd346cb019642fc7dee25ef3184ddf9b23cffbdb4549fed6c97d3009f5`
