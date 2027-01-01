# Autonomous collaboration between NLP-BUS nodes

English | [Ελληνικά](PEER_GR.md)

In app-v29, one ATmega (requester) assigns a TinyML task to another ATmega (worker). The worker executes the trained model for the requested D8 rate and returns the result **directly over D8**, not through the computer. The requester stores the probability, worker inference time and communication time. The host is used only for the initial assignment and to read counters.

## Usage

With an adaptive session active and actual UIDs:

```powershell
python tools/nlpctl.py --uid UID_NODE2 peer-start --worker UID_NODE3 --rate-kbit 56 --interval-ms 1100
python tools/nlpctl.py --uid UID_NODE3 peer-start --worker UID_NODE2 --rate-kbit 54 --interval-ms 1700
python tools/nlpctl.py --uid UID_NODE2 peer-status
python tools/nlpctl.py --uid UID_NODE3 peer-status
```

The two nodes can act as requester and worker at the same time. Each node maintains one periodic task without blocking LCDs or LEDs. The interval is 500 to 10000 ms. To stop:

```powershell
python tools/nlpctl.py --uid UID_NODE2 peer-stop
python tools/nlpctl.py --uid UID_NODE3 peer-stop
```

## Protocol

| Opcode | Direction | Payload |
|---|---|---|
| `0x41` | requester to worker, D8 | requester UID 11 B, ticket uint16 LE, rate uint8 |
| `0x42` | worker to requester, D8 | worker UID 11 B, ticket uint16 LE, status, rate, probability uint16 LE, inference cycles uint16 LE |
| `0x43` | host to requester | action 0=status or 2=stop, 1=start + worker UID 11 B + rate + interval uint16 LE |
| `0xC3` | requester to host | status, active, waiting, rate, interval, sent, completed, failed, probability, cycles, RTT, served, worker UID |

The requester accepts only a result matching the active task's worker UID, ticket and rate. Waiting is bounded at 500 ms per attempt. If a response does not arrive in time, the requester can repeat the same task with the same ticket up to two additional times, using a short pseudo-random delay. The worker keeps the last result and resends its prediction without rerunning the model for the same UID/ticket/rate. The failed counter increases only after all three attempts are exhausted. The response includes additional retries and worker_executions counters. There is no blocking wait. The new release uses a 256-byte UART ring buffer to continue serial reception while processing other frames. Counters are uint16 and wrap after 65535. CRC-16, UID and PHY collision checks remain active. Application commands are not encrypted. The bus must be controlled.

The function allows one node to assign TinyML model execution to another. It is not a general task scheduler or an autonomous language model. The 26/12 revision also adds defined shared SRAM regions to nodes. Stage 0 and recovery remain unchanged.

Author: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.

## Distributed shared SRAM

The [combined app-v31 profile](COMBINED_V31_EN.md) provides the same bounded memory service on Node3, in addition to its separate trace buffer. With three memory-capable nodes, the logical capacity is 192 B (six 32 B blocks), not a single coherent physical memory. The raw-edge capture and active local copy job cannot start over one another. The v29 experiment results below retain their original two-owner scope.

The two storage nodes each provide two 32 B blocks. Each region is identified by its node UID, region number and offset within the region. A total of 128 B is distributed across the two nodes. There is no single physical memory or automatic cache coherence. In the measured v29 deployment, Node3 was an observer without a shared SRAM region of its own. The service appears in `describe` as `mem.shared`, with parameters 2 and 32.

- OPEN returns the owner's epoch. Memory is volatile, and a new epoch is required after reset.
- READ returns bytes and version. CAS writes only if the epoch, bounds and expected version agree, then increments the version by one.
- COPY-IN performs a direct peer READ and local 32 B CAS in the requester, without passing the payload through the host. If an ACK is lost, the client checks the ticket and operation ID before deciding whether the task can be retried.

With the controller active, use actual UIDs and the values returned by READ/OPEN, not the illustrative placeholders below:

```powershell
python tools/nlpctl.py --uid <UID_A> sm-info
python tools/nlpctl.py --uid <UID_A> sm-open
python tools/nlpctl.py --uid <UID_A> sm-read --epoch <EPOCH_A> --block 0
python tools/nlpctl.py --uid <UID_A> sm-cas --epoch <EPOCH_A> --block 0 --version <VERSION> --data-hex 01020304
python tools/nlpctl.py --uid <UID_A> sm-copy --worker <UID_B> --remote-epoch <EPOCH_B> --remote-block 0 --epoch <EPOCH_A> --block 1 --version <VERSION_BLOCK1>
python tools/nlpctl.py --uid <UID_A> sm-job-status
```

Owner B must also have performed OPEN. CAS requests with stale versions are rejected. The user reads again before deciding on a new write. `sm-copy` is asynchronous, state 2=completion and 3=failure. Check the ticket, version and bytes. Loss of connection or reset does not guarantee data retention.

Earlier literature on shared data in sensor networks: TeenyLIME (2006), https://www.microsoft.com/en-us/research/publication/teenylime-transiently-shared-tuple-space-middleware-wireless-sensor-networks/ . This is not a claim of worldwide originality for the idea of shared memory.

## Current copy task identity (introduced in v25)
The new SM_JOB_CTL START command (30 B payload) carries an additional u32 operation_id. The extended status request (action 0, byte 1) returns 18 B with the same operation_id. The host accepts a recheck of a lost ACK only if both ticket and operation_id match. The owner does not re-execute the same most recent task. Legacy 26 B requests and one-byte status requests retain the old reply format. The new CLI uses the extended format.

CAS: if an ACK is missing but the bytes and version confirm the final state without proving which writer wrote it, the CLI returns status=8 (OUTCOME_UNKNOWN), state_verified=true, operation_verified=false. It does not falsely report success of a specific operation. `nlp_agent` provides typed info/open/read/cas for `mem.shared` where the firmware advertises it. Copy/status remain CLI functions.

## Current identity and matched collaboration (introduced in v28)
Extended SM_REQ with operation ID, exact replay of the last CAS, matching of the peer job body and query nonce. The cache has a finite history. After eviction, readback establishes only state, not the writer. To wait for the same accepted task, use `tools/nlp_shared_mem.py wait_copy` (100 ms initial silence, 100 ms polling) and `python tools/nlpctl.py --uid <UID> sm-copy ... --wait-copy` through the mailbox. A mutation is not repeated when identity changes. [E11/E13 data](NLP_BUS_E11_E13_Validation_20261226.json) and [security limits](SECURITY_MODEL_EN.md).

## Historical physical test

The first bidirectional communication experiment gave 19/19 initial successes, and at least 29 tasks were documented as completed in 30 s without the host (a conservative lower bound). With retries and the UART ring buffer, all three nodes simultaneously executed 91/91 application tasks in 45 s, with three retries and zero final failures. USB 500 kbaud, D8 48 kbit/s, with no final losses in host checks.

Earlier physical verification: an initial partial test completed 20 peer copies and stopped after a lost ACK. Subsequent readback confirmed Node1's 11th task. The repeated test gave 27/27 checks, 24/24 direct peer copies, 5/5 CAS conflicts with one winner and independent capture of a 37 B memory request with CRC on Node3. The tests and their limits are recorded in the technical PDF.

## Volatile epoch limitation and active testing in E19

The native C shared_mem.h test confirmed that after clearing volatile RAM, a fresh epoch rejects stale CAS, but reuse of an earlier OPEN nonce permits an old CAS. This is a trusted runtime, not persistent anti-replay. E19: 32/32 matched transfers, 24/24 CAS conflicts with one winner, 32/32 paired tasks in the repeated test. Restoration of 4/4 blocks per series and no firmware change.
