# NLP-BUS bootloader and wire protocol

English | [Ελληνικά](BOOT_PROTOCOL_DRAFT_GR.md)

This is the boot protocol reference for the current 2.1.0 / app-v29 deployment, not a private provisioning package. The protected Stage 0 and upgradeable Stage 1 were unchanged during the conversion to app-v29. Stage 0 authenticates the manifest, verifies pages, verifies the entire selected image and validates both Stage 1 and the application before boot. Stage 1 is a small hand-off stage, not a full update manager. See [root.c](../src/boot/root.c), [update.c](../src/boot/update.c) and [stage1.c](../src/boot/stage1.c).

## Update contract

The uint16/uint32 fields are transmitted in little-endian order.
The identity is 11 bytes: namespace + 10 bytes UID (PB factory or P provisioned).
The manifest is 50 bytes: UID(11), region(1), version(4), length(2), image_tag(16), auth(16).
Region APP=1, STAGE1=2. Boot0 is not exposed to writes through the protocol.
Chaskey-12 (ISO/IEC 29192-6), full 16 B tag. Domain separation:
- image_tag = MAC(key, D0 || header[18] || entire image region with FF padding up to the metadata page).
- auth = MAC(key, B0 || header[18] || image_tag).
- page_tag = MAC(key, B1 || auth || index_le16 || page[128]).
The issuer policy prohibits accidental MAC authentication of a different image under the same UID/region/version. The root permits an equal version for recovery and rejects lower versions. See the [security model](SECURITY_MODEL_EN.md) for the limits of this distinction.
First the manifest is authenticated, then the persistent version floor is advanced if the candidate is newer, and PENDING metadata is written with content verification. Page writes are allowed only within the selected region and during a valid active session. FINISH verifies the entire region with Chaskey-12 and marks the metadata VALID last. Boot validity requires VALID metadata, a valid manifest, version equal to the floor, and a valid MAC of the entire region.
A previously matching Flash page is not rewritten. Stage 0 validates the authenticated images and supports the recovery transport. The current hardware validation updated the three applications without changing Stage 0/1 or using ISP.

## Transport

Frame: D5 | body_length (12..158) | op | UID(11) | payload | CRC16-CCITT-FALSE little-endian over length and body. INFO=1, BEGIN=2, PAGE=3, FINISH=4, RUN=5. Reply op|0x80 + UID + status + page_index_le16 (FFFF for non-PAGE). Stage 0 uses 12 kbit/s D8 recovery and 250 kbaud USB-UART. The regular application offers the faster qualified rates; the v29 physical test operated at 48 kbit/s D8 and 500 kbaud USB. Boot entry from the app is a reset request, not authorization to write. Only the root checks authentication. Gateway access is provided while the gateway runs the application, without moving the USB connection.

## Current application services (Stage 0/1 unchanged)

Opcodes 0x61-0x6A for RTC/timestamping are described in the [RTC guide](RTC_EN.md). Opcodes 0x6B/0xEB (24 bytes of diagnostic counters, or 26 bytes with request payload 01 in app-v29, including late_compare) and 0x6C/0xEC (maintenance lease) are described in the [maintenance guide](MAINTENANCE_EN.md). Application leases do not replace image MAC and version verification and do not change the D8 physical rate. Stage 0 continues to operate at 250 kbaud USB / 12 kbit/s D8.

The historical draft is preserved in [Git history](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/328d5854f182144c1531717f53af26d3702e2240/docs/BOOT_PROTOCOL_DRAFT_EN.md). Current installation and experimental limits are described in the [tutorial](TUTORIAL_EN.md) and [evidence index](EVIDENCE_INDEX.md).
