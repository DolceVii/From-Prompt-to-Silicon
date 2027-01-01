# NLP-BUS 2.1.0: automatic OTA maintenance and diagnostic counters

English | [Ελληνικά](MAINTENANCE_GR.md)

**Georgios Kourtidis** | https://github.com/DolceVii/From-Prompt-to-Silicon

The current deployment uses app-v30 and the same protected Stage 0 and unchanged Stage 1. During the v29 hardware validation, the three applications were updated through OTA without ISP or a bootloader change. The historical page counts below belong to their original experiments.

## Normal update

With compatible 2.1.0 applications, from the project directory:

```powershell
python tools/updater.py --port COM8 --baud 250000 discover
python tools/updater.py --port COM8 --baud 250000 upload --uid <UID_ΣΤΟΧΟΥ> --key-file <ΙΔΙΩΤΙΚΟ_ΚΛΕΙΔΙ> --component app --version <ΝΕΑ_ΕΚΔΟΣΗ> --hex firmware/app_atmega328pb.hex --run
```

The corresponding HEX is used for 328P. Versions are monotonically non-decreasing for each component. The private key must remain confidential. ISP is unnecessary when Stage 0 is already installed. Updates are performed one at a time, without a second serial-port client.

Automatic maintenance discovers visible applications and checks known nodes. The `--expected-node <UID>` option can be repeated to give an explicit list of known devices. A non-responsive or unknown node cannot automatically be treated as inactive. An absent known node or unsupported opcode prevents normal coordinated programming. `--legacy-quiet` is an explicit option for initial provisioning or recovery of an older firmware or local bootloader only, when traffic has already been reduced.

## Lease and restoration

Application opcode 0x6C has query (action 0, one byte), acquire/renew (action 1, token u16, TTL u16 ms) and release (action 2, token u16, TTL=0). Reply 0xEC is status u8, active u8, token u16 and remaining ms u16, little-endian. TTL is 2,000 to 20,000 ms. A different active token is rejected. The host renews every 5 s while the gateway runs as an application. Loss of the host does not leave functions permanently suspended. The lease expires locally.

While maintenance is active, new autonomous inter-node tasks and RTC/INFO transmissions are suspended. Work already queued completes, and normal control, discovery and OTA services remain available. Local RTC, GPIO and LCD operations continue. Restoring nodes that were not updated does not require reset or clearing counters. For the target that executes RUN, the host saves the configured GPIO, LCD and peer settings before programming and restores them afterwards. Maintenance is not a security/authentication or multi-host election mechanism. The firmware MAC and version protection remain in Stage 0.

During local gateway OTA, remote renewals are not forwarded while Stage 0 is running. Direct USB programming can continue and remote leases expire safely. After RUN, the gateway reappears and functions resume. If it is left in the bootloader without RUN, expiry provides safe restoration of the other nodes.

## Queues and diagnostics

One active slot and a 162-byte pending buffer. The application PHY borrows the active buffer without a second copy and does not change it until transmission completes or fails. Two frames can coexist in the pending buffer if their combined lengths fit, giving up to three logical slots in total. A large frame retains the full available capacity. FIFO order is preserved. A peer response can wait in the existing cache without an additional full frame. New different work may be rejected with a counter when the cache and both queues are occupied, so previous work is not lost. Capacity is not unlimited.

| Opcode / reply | Description |
|---|---|
| 0x6B / 0xEB | 24 bytes, 12 modular u16 counters: queue forward/reply/peer/other drop, TX exhausted, CRC bad, PHY collision, RX stop error, RX ring overflow, queue deferred, peer cache deferred, third-slot deferred |
| 0x6B / 0xEB, payload 01 (v29) | 26 bytes: the same 12 counters and an additional uint16 LE late_compare |
| 0x6C / 0xEC | bounded maintenance lease, as above |

Counters indicate specific software paths, not external analogue voltage measurements or proof of the precise physical cause. Not every CRC or stop-bit error constitutes a separate final loss.

## Earlier verification

An initial OTA failure during active traffic (page 58) was recovered without ISP. With automatic coordination, 207/207 pages were verified for Node2 (38.36 s), Node3 (38.39 s) and direct USB Node1 (6.19 s), together with service restoration and expiry checking. Node2's physical USB was inaccessible. The initial 150-minute 2.1.0 test included 23,308 requests and 17,033 completed inter-node tasks, with 0 final failures. See the [report](NLP_BUS_Research_Analysis_EN.pdf) for limitations and full results.

## FINISH/RUN confirmation correction (host)
The `finish_then_run` routine distinguishes FINISH ACK, RUN ACK and immediate read-only INFO from the active application. When the FINISH ACK is absent, it does not change the user's choice to remain in the bootloader. RUN can be confirmed only if requested. If both decisive ACKs are absent, it does not declare VERIFIED merely because an application was observed. These scenarios were tested using host mocks, not artificially induced ACK losses during real Flash operations. Immutable Stage 0 and Stage 1 remain unchanged.

## v28 issuer policy
The controlled CLI uploader invokes `make_manifest_checked` using a private issuer ledger alongside the key file. The same version is allowed only with exactly identical normalised padded bytes and length. The root remains unchanged. This policy is local, not protected monotonic storage or a runtime MAC. [Threat model](SECURITY_MODEL_EN.md).
