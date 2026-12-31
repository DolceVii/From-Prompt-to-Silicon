# Boot update wire contract — draft

[English](BOOT_PROTOCOL_DRAFT_EN.md) | Ελληνικά
Δεν είναι έκδοση για εγγραφή. Τα πεδία uint16/uint32 μεταφέρονται little-endian.
Η ταυτότητα είναι 11 bytes: namespace + 10 bytes UID (PB factory ή P provisioned).
Η manifest είναι 50 bytes: UID(11), region(1), version(4), length(2), image_tag(16), auth(16).
Region APP=1, STAGE1=2. Boot0 δεν εκτίθεται σε εγγραφές από το πρωτόκολλο.
Chaskey-12 (ISO/IEC 29192-6), πλήρης tag 16 B. Διαχωρισμός domain:
- image_tag = MAC(key, D0 || header[18] || πλήρης περιοχή image με FF padding μέχρι τη metadata σελίδα).
- auth = MAC(key, B0 || header[18] || image_tag).
- page_tag = MAC(key, B1 || auth || index_le16 || page[128]).
Κάθε version εκδίδεται μία φορά ανά UID/region. Επανεκτέλεση ίδιου version για ανάκτηση επιτρέπεται.
Πρώτα η αυθεντικοποίηση manifest, μετά εγγραφή persistent version floor και metadata PENDING με πραγματική επαλήθευση εγγραφής. Οι εγγραφές ανά σελίδα επιτρέπονται μόνο σε έγκυρο ενεργό session και μέσα στην επιλεγμένη περιοχή. FINISH ελέγχει ολόκληρη την περιοχή με Chaskey-12 και θέτει metadata VALID τελευταίο. Boot validity: metadata VALID, manifest, version floor και MAC της πλήρους περιοχής.
Οι anti-rollback counters, επικοινωνία UART/D8, ελεγχόμενο boot entry και gateway θα ολοκληρωθούν στην AVR ενσωμάτωση. Δεν υπάρχει ακόμη επιβεβαιωμένος bootable Stage 0.

Έκδοση δοκιμής transport: D5 | body_length (12..158) | op | UID(11) | payload | CRC16-CCITT-FALSE little-endian πάνω σε length και body. INFO=1, BEGIN=2, PAGE=3, FINISH=4, RUN=5. Reply op|0x80 + UID + status + page_index_le16 (FFFF για μη PAGE). Stage 0: 12 kbit/s bus recovery και 250 kbit/s USB-UART αρχικά. High-speed profiles υπό εργαστηριακή δοκιμή. Η είσοδος boot από app είναι αίτημα reset, όχι εξουσιοδότηση εγγραφής. Μόνο ο root ελέγχει την αυθεντικοποίηση. Gateway από app χωρίς μετακίνηση USB.

## Επέκταση εφαρμογής 2.1.0 (ο Stage 0/1 δεν μεταβάλλεται)

Τα opcodes 0x61–0x6A για RTC/χρονοσήμανση περιγράφονται στον [οδηγό RTC](RTC_GR.md). Τα 0x6B/0xEB (24 bytes διαγνωστικοί μετρητές) και 0x6C/0xEC (maintenance lease) περιγράφονται στον [οδηγό συντήρησης](MAINTENANCE_GR.md). Τα application leases δεν υποκαθιστούν υπογραφή/έλεγχο έκδοσης και δεν αλλάζουν τον φυσικό ρυθμό D8. Ο Stage 0 συνεχίζει στα 250 kbaud USB / 12 kbit/s D8.
