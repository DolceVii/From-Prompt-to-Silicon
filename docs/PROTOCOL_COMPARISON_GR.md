# NLP-BUS 2.1.0: Όρια συγκριτικής αξιολόγησης

[English](PROTOCOL_COMPARISON_EN.md) | Ελληνικά

Δημιουργός: Georgios Kourtidis | From Prompt to Silicon

Η ίδια ηλεκτρική διάταξη χρησιμοποιήθηκε για τα πειράματα NLP-BUS. Οι παρακάτω τιμές των άλλων συστημάτων προέρχονται από τις δικές τους πηγές ή από προηγούμενα compile-only builds, όχι από εκτέλεση στην τρέχουσα διάταξη.

| Σύστημα | Πραγματικό πεδίο αντιστοίχισης | Όριο σύγκρισης |
|---|---|---|
| NLP-BUS v28 | Τρεις 16 MHz ATmega328P/PB, D8, 3,3 V pull-up, open drain, RTC, peer, SRAM, TinyML, OTA | Πραγματικά ελεγχόμενα αποτελέσματα ανά firmware, rate και workload. Δεν συνιστούν αναλογική πιστοποίηση ή καθολική υπεροχή. |
| PJON/PJDL SoftwareBitBang | Πολυκόμβια ημιαμφίδρομη επικοινωνία και software PHY, δημοσιευμένες ταχύτητες περίπου 1,97-3,34 kB/s διαφορετικών modes, όχι ίδιο application goodput | Το README της δεσμευμένης έκδοσης 2db76ac προτείνει pull-down και αναφέρει D10 για ATmega328PB. Το ίδιο reference source θέτει output mode και δημιουργεί ενεργό HIGH. Η υπάρχουσα διάταξη D8 με 3,3 V pull-up και 5 V AVR δεν είναι επιβεβαιωμένη για το reference PHY. Δεν εγκαταστάθηκε PJON ούτε μετρήθηκε φυσική ταχύτητα στο ίδιο hardware. |
| Firmata | Typed between host and microcontroller control, digital/analog I/O και capability queries | Η αντίστοιχη περίπτωση είναι host GPIO/serial, όχι multi-master autonomous peer/OTA ίδιου PHY. Δεν εκτελέστηκε Firmata στη συγκεκριμένη διάταξη. |
| Jacdac | Αυτοαναγνώριση και διαχείριση υπηρεσιών σε single-wire PHY | Διαφορετική αρχιτεκτονική, ηλεκτρική υλοποίηση και hardware. Δεν χρησιμοποιήθηκε ξένη ταχύτητα ως δική μας μέτρηση ή ισχυρισμός πρωτοτυπίας στην αναγνώριση. |

Οι προηγούμενες compile-only μετρήσεις περιέχονται στα δεδομένα NLP-BUS_Research_Results_20261226.json: StandardFirmata 13.156 B Flash/1.097 B static SRAM, PJON BlinkWithResponse receiver/transmitter 6.362/6.316 B Flash, 600 B static SRAM, NetworkAnalysis receiver/transmitter 3.486/7.242 B Flash, 415/922 B SRAM. Είναι επιμέρους παραδείγματα, όχι ισοδύναμα firmware χαρακτηριστικών. Δεν συγκρίνονται ευθέως με τα 23.562/23.616 B Flash και 1.540 B SRAM των v28 memory owners ή 21.092 B/1.631 B του trace Node3 σαν να έτρεχαν το ίδιο workload.

Ο ψηφιακός καταγραφέας διαθέτει ονομαστικό tick 62,5 ns στα 16 MHz και παρατηρεί ψηφιακές διελεύσεις κατωφλίου. Δεν μετρά τάση, αναλογικό rise time/overshoot, θόρυβο ή περιθώρια ΗΜΣ. Στην εξετασμένη διάταξη δεν υπήρχε συνδεδεμένο αναλογικό όργανο. Δεν γίνεται αλλαγή καλωδίωσης για να μετατραπεί η σύγκριση σε μη ισοδύναμη δοκιμή.

## Πηγές (αρχικές)

1. [PJON SoftwareBitBang, wiring, compatibility, performance](https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/README.md)
2. [PJON SoftwareBitBang reference implementation](https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/SoftwareBitBang.h), συναρτήσεις send_frame, pulse και receive_response.
3. [Firmata core protocol](https://github.com/firmata/protocol/blob/master/protocol.md).
4. [Jacdac: Service-Based Prototyping of Embedded Systems, PLDI 2024](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/).

## Τεκμηρίωση ερευνητικής πρωτοτυπίας: 26/12/2026

Η αναζήτηση οριοθετεί την υπόθεση της αρχιτεκτονικής συνεισφοράς, όχι νομική αναζήτηση κατοχυρωσιμότητας. Έγινε στοχευμένη χαρτογράφηση αποτελεσμάτων από ευρετήρια διαδικτύου (με φίλτρα IEEE Xplore, ACM DL, OpenAlex, GitHub και Google Patents), διασταύρωση με τις επίσημες δημοσιεύσεις/αποθετήρια και εξέταση του τεχνικού περιεχομένου πατεντών που επέστρεψαν οι αναζητήσεις. Δεν ήταν εξαντλητική συστηματική ανασκόπηση όλων των βάσεων ή διεθνών οικογενειών πατεντών, δεν υπάρχουν τεκμηριωμένοι συνολικοί αριθμοί hits ή αποκλεισμών. Η απουσία αποτελέσματος δεν αποδεικνύει ανυπαρξία.

### Ερωτήματα αναζήτησης (ακριβείς όροι)

1. `"ATmega328" "distributed" "shared memory" microcontroller bus protocol distributed computing`
2. `"microcontroller" "shared memory" "TinyML" distributed bus system firmware update`
3. `site:patents.google.com patent shared memory distributed microcontroller one wire self diagnostics firmware update bus`
4. `site:patents.google.com microcontroller network distributed shared memory compare and swap bus embedded fault recovery`
5. `"single wire" "distributed" microcontroller "shared memory" firmware network Arduino`
6. `"ATmega328P" "distributed computing" network parallel Arduino research shared memory`
7. `"microcontrollers" "distributed" "shared memory" "fault" sensor network TinyML embedded`
8. `site:patents.google.com patent microcontroller distributed machine learning shared memory sensor nodes communication bus diagnostics`
9. `site:dl.acm.org distributed tinyml microcontrollers network shared memory low resource embedded cooperative inference`
10. `site:ieeexplore.ieee.org distributed machine learning 8-bit microcontroller ATmega cooperative inference TinyML`
11. `site:github.com ATmega328P "shared memory" distributed Arduino cluster multi master one wire`
12. `site:mdpi.com "Distributed TinyML" microcontrollers distributed inference 4595 Sensors 2025`
13. `site:patents.google.com "single-wire" "firmware" "node" discovery bus microcontroller network`
14. `site:patents.google.com "distributed shared memory" "microcontroller" sensor network compare swap`
15. `site:github.com "ATmega328P" "distributed computing" Arduino cluster bus`
16. `site:openalex.org "distributed" "microcontroller" "shared memory" TinyML`

### Κριτήρια αντιστοίχισης

Α: ≤2 KiB SRAM/κόμβο σε 8-bit AVR και μία κοινή γραμμή δεδομένων. Β: αυτοαναγνώριση και αυτόνομες εργασίες CPU. Γ: κατανεμημένα byte-addressed SRAM blocks με epoch, version και CAS. Δ: τοπικό TinyML εκτίμησης συμπεριφοράς του διαύλου. Ε: κοινός χρόνος καθώς και πραγματική ψηφιακή παρατήρηση/ανάκτηση. ΣΤ: αναβάθμιση με έλεγχο γνησιότητας μέσω του ίδιου διαύλου. Αξιολογήθηκαν και συναφή συστήματα που δεν πληρούν Α, ώστε να μην αποκλειστούν επιλεκτικά ισχυρές προηγούμενες υλοποιήσεις. Απουσία τεκμηρίωσης δεν σημαίνει ότι ένα σύστημα αδυνατεί να υλοποιήσει την εξεταζόμενη λειτουργία.

| Πηγή | Τι τεκμηριώνει | Γιατί δεν αποτελεί πλήρη αντιστοίχιση Α-ΣΤ στο εξετασθέν έγγραφο |
|---|---|---|
| [PJON](https://github.com/gioblu/PJON) | Multi-master / software PHY AVR | Δεν τεκμηριώνεται όλο το σύνολο υπηρεσιών |
| [Jacdac PLDI 2024](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/), [PADAUK](https://github.com/microsoft/jacdac-padauk) | Discovery, service abstraction, OTA, PADAUK παραλλαγή με 64 B μνήμης | Δεν τεκμηριώνεται πλήρης SRAM/CAS, ML, διάγνωση στο ίδιο σύστημα. Η RAM 64 B αφορά τη μικρή υλοποίηση βασικών υπηρεσιών, όχι ισοδύναμο σύνολο λειτουργιών |
| [TeenyLIME](https://www.microsoft.com/en-us/research/publication/teenylime-transiently-shared-tuple-space-middleware-wireless-sensor-networks/) | Κοινός χώρος tuples | Διαφορετική σημασιολογία μνήμης και υπόλοιπες υπηρεσίες |
| [S. Bosse, PLX, 2026](https://doi.org/10.3390/a19060445), §3.6 και Πίνακας 6 | Κατανεμημένη VM και TinyML, υποστήριξη read/write, VM+Net+ML 64 kB ROM/20 kB RAM, 3 θύρες STM32 | Άλλο όριο πόρων/τοπολογία, UNIX κοινή μνήμη για emulation/monitoring, όχι κοινή SRAM κόμβων AVR |
| [Bolat et al., DDSNN, 2025](https://doi.org/10.3390/s25154595), §4.1 | Διαμερισμός LeNet μεταξύ ESP32-S3 με 512 kB SRAM | Διαφορετικό ML και hardware |
| [PuneCon 2024](https://doi.org/10.1109/PuneCon63413.2024.10895526) | MNIST inference σε ATmega328P, 1,3 kB RAM (περίληψη IEEE) | Δεν πρόκειται για το ολοκληρωμένο δίκτυο Α-ΣΤ |
| [TDMiL](https://ieeexplore.ieee.org/document/10745482/) | Κατανεμημένη ML, ετερογενείς MCU, CoAPerator (περίληψη IEEE) | Δεν τεκμηριώνεται ισοδύναμο μονοσύρματο σύστημα ατομικής SRAM/OTA |
| [SOS, MobiSys 2005](https://static.usenix.org/events/mobisys05/tech/full_papers/han/han_html/index.html) | Δυναμικές ενότητες και ενημέρωση δικτυωμένων AVR | Δεν τεκμηριώνεται η πλήρης Α-ΣΤ |
| [US20010052056A1](https://patents.google.com/patent/US20010052056A1/en) | Σειριακή διασύνδεση, κοινή μνήμη | Εξειδικευμένες πλακέτες/λογική μεταφοράς |
| [US10031790B1](https://patents.google.com/patent/US10031790B1/en) | Διαμοίραση, διάγνωση, ασφαλής αναβάθμιση | ECU/gateway, bulletin board, όχι τεκμηριωμένο Α-ΣΤ σε AVR |
| [US20150067119A1](https://patents.google.com/patent/US20150067119A1/en) | Αμοιβαίος προγραμματισμός αισθητήρων και MCU | State machines, ενδεικτικά BLE |
| [US5579299A](https://patents.google.com/patent/US5579299A/en) | Μονοσύρματος δίαυλος με διαιτησία | J1850, ξεχωριστά Link/IDR |
| [US20080256526A1](https://patents.google.com/patent/US20080256526A1/en) | Ομότιμη ανάκτηση firmware | Εξωτερική μνήμη για εναλλακτικές εικόνες |
| [US5517015A](https://patents.google.com/patent/US5517015A/en) | Ασφάλεια και αναγνώριση 1-Wire | Ένας bus master |

### Συμπέρασμα και ιχνηλασιμότητα

Στις εξετασθείσες πηγές δεν εντοπίστηκε προηγούμενη πλήρης, πειραματικά επαληθευμένη συνύπαρξη Α-ΣΤ στον συγκεκριμένο περιορισμό. Δεν αποδεικνύεται παγκόσμια χρονική προτεραιότητα. Η συνεισφορά στηρίζεται σε 23.652 επιτυχείς συναλλαγές host, 16.962 peer jobs, 280 ανακτήσεις, 124/124 read-only SRAM checks, 453/453 RTC καταστάσεις, ελάχιστη παρατηρημένη στοίβα 286 B, καθώς και χωριστά E19 (32/32 ενεργές μεταφορές, 24/24 CAS), E20 (960 αιτήματα, 0 τελικές απώλειες, χωρίς απόδειξη υπεροχής ML), πραγματικά πλαίσια έως 162 B και OTA (207/207 σελίδες εφαρμογής ανά διαδρομή του Πίνακα IX, ανάκτηση Stage1 μεταξύ σελίδων). Όλες οι μετρήσεις βρίσκονται στα δημοσιευμένα αρχικά δεδομένα και στις σελίδες 10, 25-26, 36-38, 41-42 της ενιαίας αναφοράς. Η τελική 150λεπτη δοκιμή δεν ισοδυναμεί με τα χωριστά OTA/CAS πειράματα. Δεν δηλώνεται ταυτόχρονη εκτέλεση κάθε επιμέρους δοκιμής ούτε επαλήθευση σε μεγαλύτερο δίκτυο.
