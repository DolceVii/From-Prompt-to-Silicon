# 01 / Προδιαγραφή πρωτοκόλλου
NLP-BUS v0.49, From Prompt to Silicon. Τεχνική αναφορά για το επικυρωμένο στήσιμο τριών κόμβων στα 12 kbit/s. Georgios Kourtidis, Δεκέμβριος 2026.
@topology
| Παράμετρος | Τιμή |
|---|---|
| Έκδοση wire frame | 0x02 |
| API εφαρμογής | 0x0900 |
| Feature mask | 0x2EFFFFF |
| PHY | 12 kbit/s, ένα σήμα PB0/D8 και κοινό GND |
| Χωρητικότητα frame | 17 bytes, 8 bytes ωφέλιμο πεδίο |
| Μορφή αριθμών | Big-endian σε πολυ-byte πεδία |
| Βασικός έλεγχος | CRC16-CCITT, όχι κρυπτογραφική ταυτοποίηση |
| USB envelope | A5 5A + frame 17 B, εφαρμογή UART 115200 |
Πρόκειται για ιδιαίτερο πρωτόκολλο με αποκλειστικά χαμηλή ενεργή στάθμη. Ο ρυθμός 12k είναι σταθερός για όλο τον κοινό δίαυλο. Η αρχιτεκτονική υποστηρίζει αυτόνομη ανταλλαγή εντολών και metadata, όχι κοινόχρηστη φυσική RAM ή αυθαίρετη εκτέλεση κώδικα.
--- PAGE ---
# 02 / Φυσικό επίπεδο
Η εκπέμπουσα έξοδος επιβάλλει LOW (DDRB/PB0 output, PORTB0 low). Στην απελευθέρωση η γραμμή είναι είσοδος· η υψηλή στάθμη ορίζεται από τον εξωτερικό pull-up. Δεν οδηγείται HIGH από τον κόμβο. Η κοινή GND είναι αναγκαία. Η κωδικοποίηση είναι pulse-width, MSB first. Οι ακέραιες διαιρέσεις χρόνων από το firmware δίνουν τα παρακάτω nominal constants, όχι μετρημένο σήμα παλμογράφου.
@waveform
| Μέγεθος | 12k, μs | Κωδικοποίηση |
|---|---|---|
| BIT_US | 83 | Περίοδος bit (1000/12) |
| SOF_US | 250 | Αρχικός LOW (3000/12) |
| GAP_US | 83 | Διάστημα μετά SOF |
| SHORT_US | 20 | Bit 1: σύντομος LOW |
| LONG_US | 62 | Bit 0: μακρύς LOW |
| Sample | 41 | Έλεγχος αν ο δίαυλος παραμένει LOW |
| RX LOW window bit 1 | 8 έως 35 | Από 100/12 έως 430/12 |
| RX LOW window bit 0 | 44 έως 83 | Από 530/12 έως 1000/12 |
| RX SOF window | 133 έως 350 | Από 1600/12 έως 4200/12 |
Το μέγιστο επιτρεπτό rise-time εξαρτάται από pull-up, χωρητικότητα, τάση και όρια εισόδων. Το waveform είναι σχηματικό. Η πραγματική margin μέτρηση με παλμογράφο δεν ήταν μέρος της τελικής δοκιμής.
--- PAGE ---
# 03 / Διαιτησία και ένταξη
Κάθε κόμβος παρατηρεί την κοινή γραμμή και αναμένει αδράνεια τουλάχιστον 8 ms πριν από μετάδοση. Το bit 0 κυριαρχεί επειδή κρατά LOW περισσότερο. Όταν ο κόμβος εκπέμπει bit 1, απελευθερώνει τη γραμμή, δειγματοληπτεί περίπου στο μέσο της περιόδου και αν παραμένει LOW εγκαταλείπει την εκπομπή. Συνεχίζει ως δέκτης του επικρατούντος frame. Επειδή το Source έρχεται πρώτο, χαμηλότερος αριθμητικός Source ID προηγείται στη σύγκρουση εφόσον αρχίσει μαζί με άλλον κόμβο.
@frame
| Kind | Περιγραφή |
|---|---|
| 20 JOIN_PROBE | Έλεγχος προτεινόμενου ID |
| 21 JOIN_CLAIM | Ανακοίνωση ID και UID |
| 1 DISCOVER | Εντοπισμός και ανακοίνωση κόμβων |
| 67 DESCRIBE | Αναφορά διαθέσιμων στοιχείων στόχου |
| 22 / 23 | IDENTIFY / IDENTIFY_ACK |
Η εφαρμογή διατηρεί ουρά 8 frames, retry/jitter ανά ID και ακολουθία και όριο 3 προσπαθειών για pending χειρισμούς. Δεν αποτελεί εγγύηση deterministic latency ούτε ισότιμη εγγυημένη προτεραιότητα. Οι ταυτότητες 1 έως 65533 είναι μόνιμα IDs, 65534 προσωρινή κονσόλα, 0 broadcast όπου επιτρέπεται. Οι peer profiles της τρέχουσας εφαρμογής λειτουργούν με το cohort 1 έως 3, με runtime ID.
--- PAGE ---
# 04 / Δομή frame και CRC
@frame
| Offset | Μήκος B | Περιεχόμενο |
|---|---|---|
| 0 έως 1 | 2 | Source ID |
| 2 | 1 | Version 0x02 |
| 3 | 1 | Kind |
| 4 έως 5 | 2 | Address / destination |
| 6 | 1 | Sequence (ή slot στο συγκεκριμένο Kind) |
| 7 έως 14 | 8 | Payload, ερμηνεία ανά Kind |
| 15 έως 16 | 2 | CRC16 των bytes 0 έως 14 |
CRC16-CCITT-FALSE: πολυώνυμο 0x1021, αρχική τιμή 0xFFFF, χωρίς ανάκλαση και χωρίς τελικό XOR. Το δοκιμαστικό ASCII "123456789" παράγει 0x29B1. Το frame απορρίπτεται εάν έκδοση ή CRC δεν συμφωνούν. Η επιβεβαίωση CRC προστατεύει από σφάλματα μετάδοσης, όχι από κακόβουλο αποστολέα. Ο sequence είναι 8 bit και δεν υποκαθιστά ticket, nonce, UID ή MAC.
--- PAGE ---
# 05 / Compact USB και ταυτότητα
Η σειριακή σύνδεση του host χρησιμοποιεί 115200 bps στην εφαρμογή. Το binary envelope είναι A5 5A ακολουθούμενο από το πλήρες wire frame 17 byte. Ο gateway είναι ο πραγματικός κόμβος με USB, όχι μόνιμος master. Δεν επιτρέπεται αυθαίρετη εναλλαγή ASCII/compact σε ενεργή συνεδρία.
| Kind | Ερμηνεία |
|---|---|
| 224 USB_HELLO | Αίτηση διαπραγμάτευσης, Source/Dest 0, κενό payload |
| 225 USB_IDENTITY | UID 64 bit του τοπικού κόμβου |
| 226 USB_INFO | features 32 bit, API 16 bit, MCU 8 bit, PHY 8 bit |
| 227 USB_ACK | Συσχέτιση request Kind, status, destination, CRC |
| 228 USB_CONTROL | Ελεγχόμενη τοπική ενέργεια |
| 229 USB_CONTROL_RESULT | Αποτέλεσμα local control |
USB_ACK status: 0 TX_OK, 1 QUEUED, 2 INVALID, 3 BUSY, 4 NO_CONFIRMATION. QUEUED δεν σημαίνει ολοκλήρωση της ενέργειας στον απομακρυσμένο κόμβο. Η επιβεβαιωμένη ταυτότητα, το API και το PHY προηγούνται κάθε ενεργής λειτουργίας. USB_INFO ερμηνεύει MCU 1 ως ATmega328P και 2 ως ATmega328PB, PHY 12 ως 12 kbit/s.
**Προσοχή:** Ο host πρέπει να απορρίπτει άγνωστη/μη συμβατή ταυτότητα ή PHY. Το COM8 ήταν η συγκεκριμένη τελική σύνδεση, όχι γενικός κανόνας.
--- PAGE ---
# 06 / Typed I/O, διαθέσιμοι πόροι
Η κλήση IO κωδικοποιεί μία λέξη 32 bit με 4 byte (op, a, b, c). Η host λέξη σχηματίζεται ως (op<<24)|(a<<16)|(b<<8)|c και αντιστοιχεί στο generic capability IO_RAW. Κατά την compact μεταφορά ο host χρησιμοποιεί binary frames αντί να στέλνει αδιακρίτως γραμμές ASCII.
| Opcode | Ενέργεια | Ρόλος |
|---|---|---|
| 1 MAP | Απογραφή | Ελεύθερα, claims, modes, API, features |
| 2 MODE | Διαμόρφωση GPIO | IN, PULLUP, OUT, OD |
| 3 WRITE, 4 READ | GPIO | Με κατάλληλο mode |
| 5 PORT | Ομαδική GPIO | Mask και επικύρωση pins |
| 6 PWM, 7 ADC | Αναλογικές λειτουργίες | Συμβατές ακίδες |
| 8 RELEASE, 9 CONFIG | Διαχείριση πόρων | Pin ή bus release/configure |
| 10 BEGIN, 11 PUSH | Stage | Ιδιοκτήτης και buffer |
| 12 XFER, 13 FETCH | Μεταφορά/αποτέλεσμα | Ελεγχόμενα δεδομένα |
| 14 END, 15 SCAN, 16 SEQ | Τερματισμός, scan, sequence | Scope και όρια |
| 17 PEER_POLICY | Πολιτική peer | DISARMED / sample / metadata |
Bus IDs: 1 I²C, 2 SPI, 3 1-Wire, 4 UART. MAP 0 free, 1 raw claims, 2 named claims, 3 mode pin, 4 API, 5 supported mask, 6 feature mask, 7 peer state, 8 peer directory, 9 periodic status. Η υποστηριζόμενη μάσκα generic I/O είναι 0xFDEFC. Η πολιτική peer απαιτεί εξουσιοδότηση, δεν είναι κρυπτογραφικό authentication.
--- PAGE ---
# 07 / Batch: συναλλαγή έως 32 bytes
@flowbatch
| Kind | Payload bytes 7 έως 14 / ερμηνεία |
|---|---|
| 69 OPEN | ticket32, size, op, a, b |
| 70 DATA | ticket32, 4 data bytes, seq=slot |
| 71 COMMIT | ticket32, CRC16 digest, 2 zero bytes |
| 72 QUERY | ticket32, reserved 4 zero bytes, ή Semantic marker |
| 73 RESULT | ticket32, status, size, bitmap, error |
| 74 READ | ticket32, 4 zero bytes, seq=slot |
| 75 BYTES | ticket32, έως 4 bytes, seq=slot |
| 76 SEMANTIC | ticket32, header για typed read |
Ο στόχος εκδίδει ticket, δεσμεύεται ιδιοκτήτης και επιτρέπονται έως 8 fragments των 4 B. CRC digest πάνω στο header size/op/a/b και στα δεδομένα. Padding μηδενικό. Λήξη buffer/transaction 15.000 ms. Ασυνεπές fragment, εσφαλμένος digest ή ανύπαρκτο claim απορρίπτεται πριν από παρενέργεια. Το ίδιο commit δεν εκτελείται ξανά όταν έχει ήδη ολοκληρωθεί. Η ανάγνωση αποτελέσματος πρέπει να συσχετίζεται ακριβώς με ιδιοκτήτη, ticket και slot.
--- PAGE ---
# 08 / Batch operations και αποτελέσματα
| Operation | Χρήση |
|---|---|
| 1 Compact sequence | Έλεγχος/ανάγνωση GPIO, strobes, χρονικά όρια |
| 2 I²C, 3 SPI | Ελεγχόμενη μεταφορά προς peripheral |
| 4 1-Wire, 5 UART | Μεταφορά δεδομένων |
| 6 και 9 | I²C scan / sparse scan |
| 7 | 1-Wire scan |
| 8 και 10 | Snapshot πόρων / compact snapshot |
| 11 Typed scalar | a=pin, b=0 GPIO ή 1 ADC10, μόνο read |
| 12 Typed group | a=port group, b=mask, μόνο ήδη δεσμευμένα GPIO reads |
| 13 Periodic | mode 0 STOP, 1 LED, 2 LCD, 3 RTC |
| Status | Τιμή |
|---|---|
| READY / OPENED / MISSING | 0 / 1 / 2 |
| DONE / INVALID / BUSY | 3 / 4 / 5 |
| STALE / IO_ERROR / UNKNOWN / SPARSE | 6 / 7 / 8 / 9 |
Η compact sequence επικυρώνεται σε πρώτο πέρασμα πριν οποιοδήποτε write. Τα delay/strobe πεδία έχουν αθροιστικά όριο 8.000 μs. Όταν ένα αποτέλεσμα είναι αβέβαιο, ο host δεν δημιουργεί νέο ticket για τυφλή επανάληψη μη ιδιοδύναμης εντολής.
--- PAGE ---
# 09 / Periodic και peer semantics
Η OP13 υποστηρίζει μία υπηρεσία ανά κόμβο, με ιδιοκτήτη, TTL και ελεγχόμενα claims. Το MAP 9 επιστρέφει mode στα bits 0-1, reason στα 2-4, pin στα 5-9, owner από bit 10. Reasons: 0 ενεργό/αρχικό, 1 stop, 2 expired, 3 IO error, 4 reset/rejoin. Μετά τη λήξη οι πόροι απελευθερώνονται.
| Mode | Payload (big-endian) |
|---|---|
| 0 | Κενό, STOP |
| 1 | Pin 8 bit, half-period 16 bit, TTL 16 bit |
| 2 | I²C 0x27, seconds 24 bit, TTL 16 bit |
| 3 | LCD 0x27, RTC 0x68, TTL 16 bit |
| Peer Kind | Payload |
|---|---|
| 77 PEER_REQUEST | ticket32, op, pin/marker, tag16 |
| 78 PEER_RESULT | ticket32, op, pin/marker, status/value16 |
Το op 0 δημιουργεί ορατό session tag, op 1 sample μόνο με κατάλληλη πολιτική, op 2 metadata-only με marker 255. Η peer πολιτική 0 απενεργοποιεί, 1 επιτρέπει το συμβατό read-only sample, 2 metadata. Ορατό tag και CRC fingerprint δεν είναι κρυπτογραφική ταυτοποίηση. Δεν χρησιμοποιείται αυθεντικοποιημένη παραχώρηση RAM/CPU. Η φυσική δοκιμή peer στα 12k ήταν μόνο metadata.
--- PAGE ---
# 10 / Boot memory και είσοδος
@flash
| Πεδίο EEPROM (byte address) | Χρήση |
|---|---|
| 0, 2 | Configuration magic, ID |
| 64 έως 75 | UID record, UID bytes από 68 |
| 96, 97, 98 | Boot present 0xB2, request 0xA7, app valid 0xA5 |
| 100 έως 101 | Committed counter |
| 104 έως 107 | Challenge storage |
| 112 έως 127 | Ιδιωτικό κλειδί 128 bit |
| 960 έως 964 | Shadow counter, συμπλήρωμα, valid marker |
Οι περιοχές δεν είναι άδεια scratchpad RAM ή EEPROM και δεν επιτρέπεται να επανεκχωρούνται. Ο shadow counter προστατεύει τη μονοτονική εγγραφή από διακοπή τροφοδοσίας· όταν το marker είναι έγκυρο, ελέγχεται πρώτα το shadow και αποκαθίσταται ο mirror. Η είσοδος boot χρησιμοποιεί πρόκληση/nonce και MAC με UID, source, domain ENTR, έλεγχο παλαιότητας και συγκεκριμένη ενεργή συνεδρία. Τοπικό USB entry (22 ms ACK στη δοκιμή) και remote entry (276/272 ms) πέρασαν χωρίς χειροκίνητο RESET.
Ο root σταθερού 12k χρησιμοποιεί τροφοδοσία/clock της συσκευής και το δικό του UART 57600. Το προστατευμένο root δεν αλλάζει μέσω OTA. Για αλλαγή bootloader ή ρυθμού PHY απαιτείται ανεξάρτητο ISP, επιβεβαιωμένη ταυτότητα και διατήρηση ολόκληρης της EEPROM.
--- PAGE ---
# 11 / PACK8: manifest και σελίδα
@flowota
| Kind | Περιγραφή |
|---|---|
| 30, 42, 43 | ENTER και δύο μέρη αυθεντικοποίησης entry |
| 31 BEGIN | arg=0x8000 OR length, aux=counter, value=CRC32 |
| 32/33 AUTH_LO/HI | Δύο μέρη tag manifest 64 bit |
| 44 BURST | Payload 8 B, seq=((page&15)<<4) OR chunk |
| 35/36 PAGE_LO/HI | Αριθμός σελίδας και δύο μέρη MAC64 |
| 45 QUERY | Τρέχουσα σελίδα/bitmap, δυνατότητα CRC hint |
| 37 FINISH | Counter, τελική αποδοχή εικόνας |
| 38/39 ACK/ERROR | Συσχετισμένο Kind, status, page index, value |
QUERY arg 0xFFFC και ERROR status 14 αποδεικνύουν δυνατότητα PACK8. Το manifest MAC υπολογίζεται σε UID8, counter16, length16, CRC32, domain 0xA8. Το page MAC σε UID8, counter16, page index16 και 128 B σελίδα (padding FF στην τελευταία). Η εφαρμογή δεν ξεκινά αν δεν ολοκληρωθεί η αυθεντικοποιημένη εικόνα. Δεν υπάρχει δημόσιο καθολικό κλειδί.
--- PAGE ---
# 12 / Επαλήθευση εγγραφής και differential
Το PACK8 χρησιμοποιεί 16 chunks των 8 B ανά σελίδα. Στη μεταφορά μέσω bus τα burst frames δεν απαντούν ένα προς ένα, σε αντίθεση με UART. Η QUERY επιβεβαιώνει bitmap 16 bit· τυχόν ελλείποντα chunks επαναλαμβάνονται ελεγχόμενα πριν από commit. Η σελίδα ελέγχεται με πλήρες MAC64.
Η QUERY με arg=0x8000 OR page και aux=CRC16(page) διαβάζει την πραγματική Flash και μπορεί να γεμίσει το bitmap αν συμφωνεί. Αυτό είναι μόνο hint: πρέπει να συμφωνήσει και το MAC64 της πραγματικής σελίδας. Η αλλαγμένη σελίδα απαιτεί πραγματική εγγραφή SPM. Ο διορθωμένος comparator χρησιμοποιεί χωριστή ανάγνωση LPM πριν και μετά SPM. Έπειτα FINISH ελέγχει όλες τις σελίδες, CRC32 πραγματικής Flash και monotonic counter.
| Επαληθευμένη μεταφορά | Αποτέλεσμα |
|---|---|
| Node1 PB USB | 222/222, 37,124 s, restore 9,700 s |
| Node2 P D8 | 219/219, 154,314 s, restore 49,100 s |
| Node3 PB D8 | 222/222, 162,922 s, restore 55,972 s |
| Σύνολο | 663/663 full, 663/663 differential, 0 readback recoveries |
| Τελικό CRC32 εφαρμογής | P 0x30399DDF, PB 0x94D1F609 |
Marker 8 B μετά το τέλος του image άλλαξε και αποκαταστάθηκε πραγματικά στην τελευταία υπάρχουσα σελίδα κάθε κόμβου. Δεν γράφτηκαν αναγκαστικά οι αμετάβλητες σελίδες. Επαναφορά της κανονικής εικόνας, τρεις κόμβοι ξανά online, χωρίς αλλαγή USB ή χειροκίνητο reset. Οι ελεγχόμενες επαναλήψεις control ACK δεν ταυτίζονται με retransmitted burst chunks (0 στους Node2/3).
--- PAGE ---
# 13 / Όρια και τεκμηρίωση
| Αντικείμενο | Τρέχουσα κατάσταση |
|---|---|
| ATmega328P application | 27.964/28.672 B, 708 B free |
| ATmega328PB application | 28.294/28.672 B, 378 B free |
| Static SRAM / bootloader | 974 B / 3.982 B Flash, 219 B static SRAM |
| 12 kbit/s λειτουργία | 200/200 αναγνώσεις, 64/64 DDRAM, 313 GPIO αλλαγές σε δύο δοκιμές, 270 peer status, 67/67 stress |
| 16 kbit/s | Δεν εγκρίθηκε ως σταθερή επιλογή, παραμένουν τα 12 kbit/s |
| CPU/RAM pooling | Δεν είναι διαθέσιμο στο τρέχον firmware |
| Hard-real-time | Δεν έχει αποδειχθεί, εργασίες LCD μπορεί να καθυστερούν |
| Άλλοι αισθητήρες | DS3231/GPS/gyroscope δεν δοκιμάστηκαν φυσικά στο τελικό στήσιμο |
Πηγές κώδικα: NLP_BUS_core.h, NLP_CompactUSB.h, NLP_IO.h, NLP_IOBatch.h, NLP_Peer.h, NLP_Periodic.h, bootloader/pack8_verify_fix_fixed12.c, packed8_host.py, nlp_batch.py, periodic_host.py. Πραγματικές μετρήσεις: docs/V049_FIXED12_ALL3_ACTUAL_GR.md. Οδηγίες: docs/V049_BUILD_GR.md, bootloader/PACK8_ROOT_GR.md.
https://github.com/DolceVii/From-Prompt-to-Silicon
Georgios Kourtidis © 2026. MIT με διατήρηση των ειδοποιήσεων LGPL του WireController, όπως στον NOTICE.md και COPYING.LESSER. Η αναφορά περιγράφει την πραγματική έκδοση εφαρμογής και root, όχι γενική πιστοποίηση ασφάλειας υλικού ή επικοινωνίας.
