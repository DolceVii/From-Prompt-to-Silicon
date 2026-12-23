# NLP-BUS v0.49 | Αυτόνομες υπηρεσίες κόμβου

API 0x0900, PHY 12 kbit/s, features 0x2EFFFFF. Κοινές εφαρμογές P/PB και runtime IDs, ένας gateway με USB, άλλοι κόμβοι ενεργοί στον ίδιο δίαυλο. Η προεπιλεγμένη πολιτική peer είναι DISARMED. Δεν γίνεται αυθαίρετο sampling GPIO, ούτε διαμοιρασμός CPU/RAM.

## OP13 — οριοθετημένη αυτόνομη εργασία
Typed batch, ticket, canonical fragment/CRC/COMMIT και προστασία επανάληψης. `b=0`, πεδία big endian. TTL 1–65.535 s.

| a | Πράξη | Payload |
|---|---|---|
| 0 | STOP | Κενό |
| 1 | LED | pin, u16 half-period ms, u16 TTL s |
| 2 | LCD clock | 0x27, u24 s από τα μεσάνυχτα, u16 TTL |
| 3 | RTC clock | 0x27, 0x68, u16 TTL |

LED half-period 50–30.000 ms. Μία εργασία ανά κόμβο. GPIO ή A4/A5 απελευθερώνονται σε stop/expiry/error/reset. STOP από owner ή τοπική πύλη. Reset/rejoin/ID conflict/boot request ακυρώνουν την εργασία. Το `MAP9` επιστρέφει volatile κατάσταση. LCD 16x2 backpack 0x27: P0 RS, P1 RW, P2 E, P3 BL, P4–P7 data. Η λύση RTC DS3231 περιλαμβάνεται στον κώδικα αλλά δεν έχει φυσική επαλήθευση στο σημερινό setup. Χωρίς RTC, το ρολόι του κόμβου προκύπτει από millis() και δοσμένο χρονικό σημείο, όχι διατηρούμενο ημερολόγιο.

## Πραγματικές μετρήσεις στα 12 kbit/s

- Node2: αυτόνομη ώρα 24 s χωρίς PC TX, επαληθευμένο `00:00:09` μετά τα μεσάνυχτα, TTL expiry και απελευθέρωση πόρων.
- 6 κατευθύνσεις metadata: 48, 47, 45, 45, 43, 42 ολοκληρωμένες ανταλλαγές, σύνολο 270 σε 60 s χωρίς PC TX, 6/6 ONLINE κατά τη συλλογή.
- Μικτό stress test: 67/67 κύκλοι σε 112,29 s, όλοι οι πόροι ελεύθεροι. Ταυτόχρονο τεστ δύο LCD και τριών LED επαλήθευσε 64/64 χαρακτήρες αλλά όχι αυστηρό χρονισμό.

Οι μετρήσεις metadata δεν αποδεικνύουν κρυπτογραφική ταυτοποίηση peer ή κοινή SRAM. [Πλήρης αναφορά](V049_FIXED12_ALL3_ACTUAL_GR.md) · [Προδιαγραφή](NLP_BUS_v049_Protocol_Reference_GR.pdf)
