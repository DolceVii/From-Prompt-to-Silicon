# NLP-BUS 2.1.0: security limits and transaction identity (app-v29)

English | [Ελληνικά](SECURITY_MODEL_GR.md)

Author: Georgios Kourtidis | From Prompt to Silicon

The current implementation retains the transaction identity and security mechanisms previously evaluated in v28. The v29 application timing correction did not change Stage 0/1. Earlier measurements are evidence of their own versions, not a new hostile-injection evaluation of v29.

## Threat model

The experimental configuration is a **trusted, local physical bus**, with three controlled nodes, controlled USB access, private release keys and known wiring. The tests address CRC corruption, collisions, lost or duplicate ACKs, delayed legitimate transactions, epoch/version discontinuity and lease expiry. They do not prove resistance to a malicious participant capable of driving D8, observing or modifying USB/NLP-BUS, reading keys, or forging CRCs, UIDs and transaction IDs.

| Area | Implemented protection | Limitation |
|---|---|---|
| Stage 0 / OTA | Chaskey-12 MAC of manifest, each page and full image. Unique UID, region, version, length and floor | Does not provide confidentiality or authentication of every ACK. The root permits an identical version for recovery. A different image of the same version is necessarily rejected by issuer policy, but not unconditionally by the root. |
| Host issuer | `make_manifest_checked` maintains a local private ledger per UID/region/version and the SHA-256 of normalised padded bytes + length, with an exclusive lock before generating the MAC | Prevents accidental double issuance through the controlled CLI. It is not immutable or secure against the key/PC owner, nor does it guarantee persistence during sudden power loss. Low-level `make_manifest` remains available for controlled procedures and tests. |
| D8 application | CRC-16, UID, timeouts, bounded buffers | CRC is not a MAC. Runtime LED, LCD, RTC, TinyML, diagnostics and SRAM are not cryptographically authenticated. A malicious node can cause denial of service or forge a legitimate frame. |
| SRAM | epoch, owner, CAS version, 32-bit operation ID, payload verification and bounded exact replay | Transaction identity verification for lost/duplicate packets, not protection against an active adversary. No shared physical address space or RAM persistence after reset. |
| Peer copy | owner, ticket, operation ID, epoch, length, query nonce, matching original request | The random 32-bit identity is a correlation mechanism, not a cryptographic security nonce. Only the last task is retained. |
| Recovery | Bounded retries, careful FINISH/RUN reconciliation, leases and fail-safe return | The application may enter Stage 0 on BEGIN before the root rejects an invalid MAC, so DoS is possible. Stage 1 is a small hand-off stage, not an independent full update manager. |

**Authenticated firmware update** is not equivalent to a secure network as a whole. Stage 0/1, keys, fuses and ISP were not changed. No electrical or intentionally malicious injection was performed.

## Wire v2 for mem.shared (without changing the overall 2.1.0 version)

* SM_REQ 0x70: bit 7 of action indicates an extended request. The legacy fields (action, origin UID, ticket, body) remain, followed by a non-zero uint32 LE operation ID.
* SM_RESULT 0x71 / host 0xF0: legacy fields, data count bytes, operation ID uint32 LE, flags uint8 (bit0=exact replay). The host accepts only the same action, owner/UID, ticket, operation ID, length and valid CRC. INFO v2 confirms compatible replies. There is no silent fallback to a legacy mutation. Legacy must be explicit, for migration only.
* CAS: the owner remembers the last successful extended write, origin and operation ID, block/offset/length. Repeating an identical request recognises the same version and bytes, with a replay flag. It does not write again. The same identity with a changed body returns TX_MISMATCH=9. Each subsequent successful write, including a local peer copy or legacy CAS, invalidates this history. Old versions are rejected by CAS. If the ACK is lost and the cache has been evicted, readback only verifies state, not the writer (OUTCOME_UNKNOWN=8, host only).
* SM_JOB_CTL 0x72: legacy start/status payloads (26/1 B) give a 14 B reply. Extended start/status (30/2 B) give an 18 B reply including the operation ID. With four additional non-zero uint32 LE query nonce bytes (34/6 B), the reply is 22 B and echoes the nonce. A supplied zero nonce is rejected without a reply. The same operation ID requires identical original owner, epochs, blocks and initial version, not only the same ticket. The internal peer read response must return the same operation ID.
* The two normal owners retain 64 B each. The additional cache and initial version cost 22 B of static SRAM. Node3's trace profile remains byte-for-byte unchanged.

The ledger is private, alongside the key file. It is retained during recovery and is not uploaded to the public repository. Reuse of a version for a different image is forbidden even if the root can accept a different image with a valid MAC. No universal runtime authentication with uncontrolled key distribution was added.

## Actual verification of the SRAM epoch limit

Native C shared_mem.h: after clearing volatile RAM, an old OPEN with the same nonce can recreate the epoch and allow a stale CAS. A fresh epoch rejects the same stale CAS. We do not claim a persistent anti-replay guarantee across reset or runtime authentication. Stage 0/1 are unchanged.
