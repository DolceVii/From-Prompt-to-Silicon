# NLP-BUS v0.45 | Τοπικές υπηρεσίες κόμβων

**Κοινή v0.45, φυσικά επιβεβαιωμένη στους τρεις κόμβους.** API 0x0900, PHY 8 kbit/s, features 0xEFFFFF. Κοινή λειτουργικότητα P/PB και runtime IDs 1..3 στο πείραμα. Η επιλογή USB gateway παραμένει ρητή και επαληθευμένη. Peer default DISARMED. Καμία αυτόματη ενεργοποίηση pin. Helper bit20 δεν υπάρχει, άρα δεν υπάρχει ισχυρισμός για distributed compute ή κοινή RAM.

## OP13, μία περιοδική υπηρεσία ανά κόμβο

Typed batch, IB_OPEN, ticket, canonical fragment/CRC/COMMIT και replay protection. b=0, όλα big endian. TTL 1..65.535 s.

| a | Πράξη | Payload |
| --- | --- | --- |
| 0 | STOP | Κενό |
| 1 | LED | pin, u16 half-period ms, u16 TTL s |
| 2 | LCD clock | 0x27, u24 s από τα μεσάνυχτα, u16 TTL |
| 3 | RTC clock | 0x27, 0x68, u16 TTL |

LED half-period 50..30.000 ms. Μία αποκλειστική υπηρεσία ανά κόμβο, GPIO ή A4/A5 δεσμευμένα έως stop/expiry/error/reset. STOP από owner ή τοπικό στόχο. Reset/rejoin/ID conflict/boot request σταματά υπηρεσία. Δεν υπάρχει αυτόματη επανεκκίνηση της υπηρεσίας ούτε αποθήκευση σε EEPROM. LED καθαρίζει LOW/input. LCD μπορεί να κρατήσει τελευταίο στατικό κείμενο. MAP9 αποδεικνύει τη volatile κατάσταση, όχι οπτική εμφάνιση. Το LCD 16x2 με γνωστό backpack 0x27 και mapping P0 RS, P1 RW=0, P2 E, P3 backlight εμφανίζει HH:MM:SS στην πρώτη γραμμή, δεύτερη κενή. Χωρίς RTC, millis() δεν διατηρεί wall-clock μετά reset.

Ο RTC DS3231 0x68 υποστηρίζεται από τον κώδικα, αλλά δεν έχει δοκιμαστεί πραγματικός αισθητήρας. Απαιτείται επιβεβαιωμένο μοντέλο, όχι απλό I²C ACK. Pointer-only write 0x00, repeated START, read 16 bytes έως status 0x0F, έλεγχος OSF, 12/24h BCD και ημερομηνίας 2000..2099. Δεν αλλάζει ώρα, alarm, control ή OSF. Άκυρο status/timeout/NACK σταματά υπηρεσία. Οι τοπικές συναλλαγές εξυπηρετούνται σε idle loop με προτεραιότητα της επικοινωνίας, όχι εγγυημένο πραγματικό χρόνο.

## Metadata peer

MAP9: mode | (reason<<2) | ((pin&31)<<5) | (owner<<10). Reason 0 active/default, 1 stop, 2 TTL, 3 peripheral error/invalid RTC, 4 rejoin/boot. MAP7 read-only peer status counts, MAP8 identity/session hint (όχι crypto). Metadata policy c=2 με χωριστή ρητή εξουσιοδότηση, sentinel255. Host guard επιτρέπει c=0/2 όταν allow_metadata=True, όχι c1 ηλεκτρική δειγματοληψία. Δεν απαιτείται peer arm για γενικό GPIO ή LCD.

## WireController

Η ειδικευμένη έκδοση Arduino WireController διατηρεί controller transfers, scan, repeated START, NACK, timeout και arbitration. Το παλαιότερο NLP-BUS δεν εξέθετε I²C peripheral/slave λειτουργίες· αυτές αφαιρέθηκαν από το ειδικό profile. Διατηρούνται upstream copyright και LGPL όροι· δεν επαναδειοδοτείται ως MIT. Χωρίς NLP_MASTER_ONLY=1 χρησιμοποιείται upstream πλήρης Wire, αλλά το μέγεθος ενιαίας v0.45 δεν τεκμηριώνεται ισοδύναμο. Δεν μοιράζονται ενεργά stage buffers.

## v0.46 host (offline)

Monitor επαναχρησιμοποιεί μόνο MAP4/API και MAP6/features έως 10 s, ανά verified session/node/identity epoch. Κάθε MAP9/MAP7 μένει νέο πραγματικό αίτημα. Δεν cache-άρει GPIO, sensor ή owner, δεν αποδεικνύει χρόνο τελευταίας remote πράξης, δεν επιτρέπει start/stop/OTA/active I/O. Αλλαγή identity, reopen/OTA/reset ambiguity απαιτεί invalidate. Timeout, malformed ή αλλαγή feature οδηγούν quarantine. 11/11 δοκιμές offline, -60% status requests, -63,3% metadata requests. Δεν μετρήθηκε φυσική επιτάχυνση.

## Φυσική επικύρωση και όρια

Node2/3 v0.45 OTA verified, 68 αρχικοί έλεγχοι, 329/329 endurance, 36 s αυτόνομης peer υπηρεσίας μεταδεδομένων. Dual-root ISP exact readback εφαρμογής/EEPROM και lock 0xEF/BLB11=0 στους τρεις κόμβους, αμετάβλητα fuses FF/D8/FD, έλεγχος ταυτοτήτων, μασκών και διαθέσιμων πόρων. Node1: απευθείας UART v0.45 PB μέσω ίδιας USB, 222/222 σελίδες, 51,11 s από upload start έως final image ACK, ακριβής επανένταξη. Χρειάστηκε χειροκίνητο RESET και απομόνωση D8 με pull-up, χωρίς αλλαγή USB ή ISP εγγραφή εφαρμογής. Δεν αποδείχθηκε αναβάθμιση ενεργού κοινού διαύλου χωρίς RESET. Η φυσική αντικατάσταση root απαιτεί ISP. Δεν ισχυριζόμαστε πραγματικό RTC/GPS/gyro, 12k, full helper ή αυτοαντικατάσταση προστατευμένου root. Βλ. [μετρήσεις](BENCH_GR.md) και [πηγές](REFERENCES_GR.md).


**Πρόσθετος φυσικός έλεγχος εισόδου root:** Τα πειράματα DTR/RTS δεν επέστρεψαν root ACK και η εφαρμογή επανεντάχθηκε. Μόνο το χειροκίνητο RESET επικύρωσε την πρώτη UART ενημέρωση. Δεν περιλαμβάνεται αυτόματη είσοδος root μέσω τοπικού UART ή μη επιβεβαιωμένη βελτίωση v0.48.


**Επαλήθευση δημόσιου πηγαίου κώδικα:** 238/238 Python, 18/18 Studio, έξι native v0.45 δοκιμές (TWI, BCD, περιοδική υπηρεσία RTC/LCD/LED, batch, metadata peer και compact runtime) με εικονικό περιβάλλον. Τα έξι κατευθυνόμενα ζεύγη peer σε τρεις πύλες είχαν αρχικά ελεγχθεί σε native μοντέλο· ακολούθησε η παρακάτω πραγματική δοκιμή με σταθερή USB πύλη. Η συνθετική μεταγλώττιση του ακριβούς dual-root μέσω εγκεκριμένου AVR compiler έδωσε 4.002 B για P και 4.078 B για PB. Οι εικόνες fixture δεν διανέμονται. Ο ακριβής έλεγχος εφαρμογής HEX επιβεβαιώνει μόνο app-only περιοχή, 28.040/28.388 B.


### Φυσική αυτόνομη ανταλλαγή μεταδεδομένων έξι κατευθύνσεων

Σε χωριστή φυσική δοκιμή ο host δεν έστειλε κανένα TX για 60,0 s. Οι μετρητές αντιστοιχισμένων αποκρίσεων του κάθε peer αυξήθηκαν και στις έξι κατευθύνσεις, ως εξής.

| Κατεύθυνση | Αντιστοιχισμένες αποκρίσεις | Κατάσταση κατά την τελική ανάγνωση |
| --- | ---: | --- |
| Node1 προς Node2 | 46 | PENDING (νεότερο αίτημα σε ουρά) |
| Node1 προς Node3 | 46 | ONLINE |
| Node2 προς Node1 | 44 | ONLINE |
| Node2 προς Node3 | 44 | ONLINE |
| Node3 προς Node1 | 42 | ONLINE |
| Node3 προς Node2 | 42 | ONLINE |

Οι ιδιωτικά επαληθευμένες ενδείξεις direct fingerprint ταυτίστηκαν και στις έξι περιπτώσεις (δεν δημοσιεύονται τιμές). Ο κώδικας NLP_Peer.h αυξάνει τον ανά peer μετρητή όταν υπάρχει αντιστοιχισμένη απόκριση, ενώ PENDING σηματοδοτεί νέο αίτημα σε ουρά. Επομένως αποδείχθηκαν ανταλλαγές μεταδεδομένων και στις έξι κατευθύνσεις χωρίς συνεχή host TX, όχι ότι και οι έξι καταστάσεις ήταν ταυτόχρονα ONLINE. Ο αυστηρός τελικός έλεγχος που απαιτούσε όλες ONLINE σε μία στιγμιαία ανάγνωση επέστρεψε μη μηδενικό αποτέλεσμα λόγω της μίας PENDING, παρά τις επιβεβαιωμένες ανταλλαγές. Πριν από αυτή την τελική συνθήκη είχε ολοκληρωθεί ο έλεγχος αποδέσμευσης πόρων και επιστροφής όλων των peer σε DISARMED/FREE. Δεν ισοδυναμεί με ηλεκτρική δειγματοληψία GPIO, απόδειξη πραγματικού χρόνου ή φυσική επικύρωση εναλλακτικών USB πυλών.
