# Boot update wire contract (draft)

English | [Ελληνικά](BOOT_PROTOCOL_DRAFT_GR.md)

This is not a release intended for programming. The uint16/uint32 fields are transmitted in little-endian order.
The identity is 11 bytes: namespace + 10 bytes UID (PB factory or P provisioned).
The manifest is 50 bytes: UID(11), region(1), version(4), length(2), image_tag(16), auth(16).
Region APP=1, STAGE1=2. Boot0 is not exposed to writes through the protocol.
Chaskey-12 (ISO/IEC 29192-6), full 16 B tag. Domain separation:
- image_tag = MAC(key, D0 || header[18] || entire image region with FF padding up to the metadata page).
- auth = MAC(key, B0 || header[18] || image_tag).
- page_tag = MAC(key, B1 || auth || index_le16 || page[128]).
Each version is issued once per UID/region. Repeating the same version for recovery is allowed.
First the manifest is authenticated, then the persistent version floor and PENDING metadata are written and their actual contents verified. Page writes are allowed only within the selected region and during a valid active session. FINISH verifies the entire region with Chaskey-12 and marks the metadata VALID last. Boot validity: VALID metadata, manifest, version floor and MAC of the entire region.
Anti-rollback counters, UART/D8 communication, controlled boot entry and gateway support will be completed during AVR integration. A bootable Stage 0 has not yet been confirmed.

Transport test version: D5 | body_length (12..158) | op | UID(11) | payload | CRC16-CCITT-FALSE little-endian over length and body. INFO=1, BEGIN=2, PAGE=3, FINISH=4, RUN=5. Reply op|0x80 + UID + status + page_index_le16 (FFFF for non-PAGE). Stage 0 initially uses 12 kbit/s bus recovery and 250 kbit/s USB-UART. High-speed profiles are under laboratory testing. Boot entry from the app is a reset request, not authorization to write. Only the root checks authentication. Gateway access is provided by the app without moving the USB connection.

## Application 2.1.0 extension (Stage 0/1 unchanged)

Opcodes 0x61–0x6A for RTC/timestamping are described in the [RTC guide](RTC_EN.md). Opcodes 0x6B/0xEB (24 bytes of diagnostic counters) and 0x6C/0xEC (maintenance lease) are described in the [maintenance guide](MAINTENANCE_EN.md). Application leases do not replace signature/version verification and do not change the D8 physical rate. Stage 0 continues to operate at 250 kbaud USB / 12 kbit/s D8.
