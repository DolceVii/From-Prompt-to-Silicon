# NLP-BUS — Κατάσταση πρώτου ελεγχόμενου bench build
24/12/2026

- Stage 0 P: 4084/4096 B, PB: 4054/4096 B, static SRAM 238 B. Πραγματικές ιδιωτικές per-node μεταγλωττίσεις χωρούν, χωρίς δημόσια HEX Stage 0 με κλειδιά.
- Stage 1 P: 156 B, PB: 232 B, δεσμευμένα 1920 B image + 128 B metadata. Πρώτος αναβαθμίσιμος manager: handoff στο 0 μετά τον έλεγχο και των δύο images από Stage 0.
- App P: 2420 B, PB: 2482 B, static SRAM 760 B. Πρώτη εφαρμογή UID discovery, USB/D8 gateway και boot-entry. Drivers LED/LCD, πλήρης multi-master εφαρμογής, TinyML και dynamic high-speed PHY δεν είναι ακόμη σε παραγωγή.
- Chaskey-12 επιλέχθηκε μετά από σύγκριση μεγέθους. Πλήρης tag 128-bit, key 128-bit, ISO/IEC 29192-6, διαχωρισμός domain για manifest, σελίδα και πλήρες image. AES-CMAC πέρασε 3 NIST δοκιμές σε AVR simulator αλλά το root υπερέβαινε τα 4 KB.
- Chaskey-12: 7 ISO αριθμητικά διανύσματα (64-bit prefix, πλήρες tag εκδίδεται) πέρασαν σε host και AVR simulator (test_result=165).
- 20/20 assertions μηχανισμού OTA σε AVR simulator με mock Flash/EEPROM (αλλοίωση, λάθος UID, όρια, διακοπή, συνέχιση, readback, duplicate, rollback, corrupt image).
- Host: 6 unit tests (Chaskey, parser, framing, manifest, watcher). Οι παραγόμενες HEX app/stage1 έγιναν αποδεκτές από strict parser.
- Η δοκιμή SPM σε MPLAB SIM δεν έδωσε επιβεβαιωμένο αποτέλεσμα, διεκόπη χωρίς φυσική εγγραφή. Το πραγματικό SPM, D8 rise-time, ταχύτητα και 9 διαδρομές OTA εκκρεμούν: απαιτείται πρώτα ελεγχόμενη εγκατάσταση ενός κόμβου. Δεν έγινε καμία φυσική εγγραφή μέχρι τώρα.
- Πρόταση bring-up: πρώτα Node1 (PB/COM8) με ξεχωριστό ISP. Διπλή ανάγνωση/backup Flash+EEPROM+fuses, επιβεβαίωση υπογραφής, root μόνο με ιδιωτικό κλειδί και EEPROM floors. Μετά από έλεγχο lock, UID μέσω UART, Stage1 και App μέσω νέου host. Μόνο αφού δοκιμασθεί ο Node1 προχωράμε στους Node2 και Node3 μέσω ISP για το αρχικό Stage0, και όλα τα άλλα images μέσω USB/NLP.
- Σχετικές πηγές: https://www.iso.org/standard/71116.html (Chaskey-12), https://cosicdatabase.esat.kuleuven.be/backend/publications/files/journal/2598 (πρόταση του συγγραφέα), Microchip AVR datasheets και AVR947 στο BOOTLOADER_RESEARCH_GR.md.

### Node1: ISP αρχική εγκατάσταση (24/12/2026)

Ο ATmega328PB στο COM7 προγραμματίστηκε: 4054 bytes Stage 0, πλήρης Flash readback, fuses FF/D8/FD αμετάβλητα, lock CF επαληθευμένο. Εντοπίστηκε αστοχία διευθυνσιοδότησης EEPROM με την τυπική λειτουργία STK500 page access του Arduino ISP. Τα αρχικά EEPROM backup δεν θεωρούνται αξιόπιστα για πλήρη ανάκτηση· το backup Flash επαληθεύτηκε. Η νέα EEPROM επιβεβαιώθηκε ανεξάρτητα δύο φορές σε όλες τις φυσικές διευθύνσεις 0–1023 με STK500 UNIVERSAL SPI και το provision.py διορθώθηκε. Εκκρεμεί φυσική δοκιμή USB Stage 1 και εφαρμογής.

### Node1: πραγματική δοκιμή USB

COM8 στα 250000 baud, εργοστασιακό UID UID_NODE1, INFO από Stage 0. Stage 1 v1: 15/15 σελίδες, 0,37 s. Εφαρμογή v1: 207/207 σελίδες, 4,73 s. INFO επιβεβαίωσε εκτέλεση application. Στην ίδια ανοιχτή σειριακή σύνδεση, χωρίς ISP ή αποσύνδεση, εφαρμογή ενεργή → Stage 1 v2 (3,41 s) → εφαρμογή ενεργή → application v2 (6,69 s) → INFO application. Οι εικόνες επαληθεύτηκαν από το Stage 0, μαζί με το MAC. Η πρώτη πραγματική τοπική αναβάθμιση ολοκληρώθηκε. Εκκρεμεί επαλήθευση των άλλων κόμβων, επικοινωνίας D8 και υψηλότερων ταχυτήτων.

### Node2: ISP και απομακρυσμένη αναβάθμιση

ATmega328P, ISP COM7: διπλή ανάγνωση Flash και 1024 bytes EEPROM με UNIVERSAL SPI, Stage 0 4084 bytes, fuses αμετάβλητα, lock CF. USB στον Node1 COM8 στα 250000 baud, D8 στα 12000 bit/s. Το UID UID_NODE2 αναγνωρίστηκε σε boot. Stage 1 v1 5,82 s και application v1 39,65 s, όλα τα 15 και 207 pages επαληθευμένα. Επιβεβαιώθηκε application. Η δεύτερη αναβάθμιση από ενεργή εφαρμογή αποκάλυψε ότι το αρχικό 5 s retry του BEGIN χάνει το παράθυρο εισόδου. Αλλαγή σε retry 350 ms: Stage 1 v2 5,44 s και application v2 41,06 s, επιτυχής αναγνώριση και των δύο κόμβων ως application. 6/6 host tests επιτυχείς.

### Node3: ISP και απομακρυσμένη αναβάθμιση

ATmega328PB, ISP COM7: διπλή ανάγνωση Flash και EEPROM με διορθωμένη μέθοδο, 4054 bytes Stage 0 και lock CF, fuses αμετάβλητα. Στον Node1 (COM8), αναγνώριση εργοστασιακού UID UID_NODE3 και επιτυχής αναβάθμιση μέσω D8: Stage1 v1 2,77 s, application v1 36,55 s. Ακολούθως και οι τρεις κόμβοι απάντησαν σε INFO με κατάσταση application. Εκκρεμεί επαλήθευση των άλλων USB gateways.

### USB gateway Node3 (FTDI, COM6)

D8 12000 bit/s και USB 250000 baud. Με USB αποκλειστικά στον Node3, ελέγχθηκαν οι τρεις διαδρομές: προς Node1 Stage1 v3 5,33 s, app v3 37,74 s· προς Node2 Stage1 v3 5,80 s, app v3 37,78 s· προς Node3 τοπικά Stage1 v2 5,90 s, app v2 8,87 s. Και στις τρεις, INFO επιβεβαίωσε ενεργή εφαρμογή μετά την αναβάθμιση.

### Μετρήσεις ορίων ταχύτητας (πραγματικό hardware)

USB στον Node1 COM8 (CH340), τρεις κόμβοι ενεργοί. Εφαρμογή speed_probe: Node1/Node2 app v4, Node3 app v3. Η προσωρινή αλλαγή ρυθμού διαρκεί 12 s και στη λήξη επιστρέφει αυτόματα σε D8 12000 bit/s και USB 250000 baud. Ο Stage 0 παραμένει αμετάβλητος. USB 250 kbaud 30/30, 500 kbaud 30/30 και στη δεύτερη δοκιμή 500/500 πακέτα 64 bytes, 2,902 s. 1 και 2 Mbaud 0/30 με τον υπάρχοντα κώδικα. D8 στις 12/24/36/48 kbit/s 24/24 πακέτα 48 bytes ανά ρυθμό, στις 48 kbit/s επιπλέον 200/200, στις 50 kbit/s 40/40, 52 kbit/s 39/40, 54 kbit/s 33/40, 56 kbit/s 14/40, 60 kbit/s 1/40, στις 64/80/100 kbit/s 0/24. Προτεινόμενος ρυθμός λειτουργίας 48 kbit/s D8 και 500 kbaud USB, με fallback 12 kbit/s/250 kbaud. Δεν έχει ενεργοποιηθεί μόνιμα ο γρήγορος ρυθμός. Η διαδικασία έληξε με INFO application και για τους τρεις κόμβους. Η USB gateway λειτουργία από Node2 δεν δοκιμάστηκε επειδή δεν ήταν δυνατή η φυσική σύνδεση του USB. Οι άλλες 6/9 διαδρομές αναβάθμισης Stage1/application έχουν δοκιμαστεί.

### Συνδυασμένη δοκιμή και adaptive link

Τρεις κύκλοι με ταυτόχρονα USB 500000 baud και D8 48048 bit/s: 300/300 τοπικά πακέτα 64 bytes και 600/600 απομακρυσμένα πακέτα 48 bytes, συνολικά 900/900. Νέο adaptive firmware (Node1/2 app v5, Node3 app v4), 3500 B Flash στον 328P / 3562 στον 328PB, 777 B στατική RAM. Ο Stage 0 δεν άλλαξε. Ο ελεγκτής ξεκίνησε δοκιμαστικά USB 1 Mbaud / D8 56 kbit/s: USB 0/20, μείωσε σε 500 kbaud (20/20) αλλά D8 5/12 και 5/12, μείωσε σε 48 kbit/s και πέρασαν USB 20/20 και D8 12/12 ανά σύνδεση. Στη συνέχεια ενεργοποιήθηκε συνεχής συνεδρία με ανανέωση lease και έλεγχο απωλειών. Δύο απώλειες σε κυλιόμενο παράθυρο 50 ελέγχων οδηγούν σε υποβάθμιση. Εάν ο host σταματήσει, το firmware επιστρέφει σε 250 kbaud/12 kbit/s. Ο updater ζητά ομαλή διακοπή του ελεγκτή πριν ανοίξει τη θύρα.

### GPIO D4 και αυτόνομες λειτουργίες

Στους τρεις κόμβους, με ενεργή συνεδρία 500 kbaud USB και 48 kbit/s D8, νέα εφαρμογή με GPIO D4: επιτυχείς εντολές ON/OFF και ανάγνωση της πραγματικής στάθμης PIN. Ενεργοποιήθηκε αυτόνομος χρονισμός μεταβάσεων ανά 500 ms (Node1), 250 ms (Node2), 1000 ms (Node3). Οι μετρητές μεταβάσεων αυξήθηκαν χωρίς επαναληπτικές εντολές και ο χρήστης επιβεβαίωσε οπτικά ότι αναβοσβήνουν και τα τρία LED. Οι εντολές εκτελούνται μέσω nlpctl.py και του adaptive controller.

### LCD 16×2 και αυτόνομο ημερολόγιο

Node2 ATmega328P: I²C LCD backpack 0x27, 50 kHz TWI, επανεκκίνηση driver σε παροδική αποτυχία. Node3 ATmega328PB: παράλληλη LCD, RS D12, E D11, RW D2 (LOW), LCD D4/D5/D6/D7 προς D7/D6/D5/D3. Αρχικά υπήρξαν σφάλματα I²C και λανθασμένη διαμόρφωση RW. Με τις διορθώσεις, και οι δύο LCD ανέφεραν ready=1, error=0, ολοκληρωμένη εγγραφή και ο χρήστης επιβεβαίωσε οπτικά το κείμενο. Ο host έδωσε ημερομηνία/ώρα μία φορά, οι κόμβοι αύξησαν ανεξάρτητα το ρολόι και τον μετρητή refresh (5→11, έξι δευτερόλεπτα), χωρίς διαρκή αποστολή της ώρας. Η λειτουργία σταματά ή χρειάζεται νέο συγχρονισμό μετά από reset, επειδή δεν έχει προστεθεί RTC. Ο Node2 χρησιμοποιεί app v8, ο Node3 app v7, ο gateway Node1 app v7.

### TinyML: πραγματική τοπική inference (25/12/2026)

Μοντέλο binomial logistic regression με 568 πραγματικά πακέτα εκπαίδευσης και 600 επιπλέον ελέγχου στα 48 kbit/s, σταθερού δείκτη Q8, PROGMEM LUT. App 6414 B στον 328P / 6476 B στον 328PB, 841 B static SRAM. Node1 app v8, Node2 v9, Node3 v8. 21/21 προβλέψεις στις 48, 50, 52, 54, 56, 60 και 64 kbit/s συμφώνησαν ακριβώς με το Python reference στους τρεις κόμβους. Τυπικός καταγεγραμμένος χρόνος inference 149 cycles = 9,3125 μs στα 16 MHz (44 cycles στο clipping). Και οι τρεις επέστρεψαν πρόταση 48 kbit/s και ο host έκανε πραγματικό qualification στα 500 kbaud USB/48 kbit/s D8. Οι λειτουργίες GPIO και LCD αποκαταστάθηκαν και τα δύο ρολόγια εμφανίζουν 25/12/2026 με refresh/μηδέν σφάλματα. Το μοντέλο είναι ειδικό στο hardware της εκπαίδευσης, δεν αλλάζει το Stage 0 και δεν αποτελεί γενική εγγύηση αξιοπιστίας.
