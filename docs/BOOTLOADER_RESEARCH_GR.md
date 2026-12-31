# NLP-BUS — Έρευνα bootloader και πρωτοκόλλων

[English](BOOTLOADER_RESEARCH_EN.md) | Ελληνικά
24/12/2026 | Georgios Kourtidis

## 1. Απαιτήσεις και τεκμηριωμένο συμπέρασμα
Νέο firmware και νέος bootloader, χωρίς κώδικα της προηγούμενης υλοποίησης. Διατηρούμε τα υπάρχοντα ATmega328P/PB στα 16 MHz, D8 κοινό open-drain στα 3,3 V και GND, USB-UART CH340. Καμία μόνιμη αλλαγή hardware. Στόχος: μετά την αρχική εγκατάσταση και την κατάλληλη ρύθμιση της προστασίας να απαιτείται μόνον USB ή NLP-BUS για κάθε κανονική ενημέρωση εφαρμογής και αναβαθμίσιμου bootloader.

Η δυνατότητα SPM των δύο AVR επιτρέπει εγγραφή Flash, ακόμη και της περιοχής boot, εφόσον το επιτρέπουν τα boot lock bits. Η εντολή SPM εκτελείται από τον χώρο Boot Loader Section (BLS). Η USB εδώ καταλήγει σε UART του AVR μέσω CH340, όχι σε ενσωματωμένο USB ROM bootloader.
Αν το BLB11 είναι 0, η εγγραφή του BLS από SPM απαγορεύεται. Η επαναφορά lock bit σε 1 απαιτεί chip erase από εξωτερικό προγραμματιστή, όχι απλό UART/NLP μήνυμα. Η αναφορά της προηγούμενης έκδοσης καταγράφει BLB11 και lock EF, επομένως αν αυτή η κατάσταση παραμένει, είναι απαραίτητη μία αρχική ISP εγκατάσταση του νέου recovery root. Δεν διαβάστηκαν ούτε εγγράφηκαν οι πραγματικοί κόμβοι στο στάδιο της έρευνας. Ακόμη και αν ο προηγούμενος bootloader επιτρέπει ενημέρωση εφαρμογής με έγκυρο κλειδί, αυτό δεν ξεκλειδώνει το BLS. Άδειο AVR χωρίς εργοστασιακό ROM bootloader ή ενεργό SPM updater δεν μπορεί να εγκαταστήσει από μόνο του νέο bootloader μέσω UART.

## 2. Επιλογή αρχιτεκτονικής
Προτείνουμε δύο στάδια, όχι αυτοκαταστροφική αντικατάσταση όλου του boot:
- Stage 0: μικρός μόνιμος πυρήνας ανάκτησης στην πραγματική BLS. Εκκινεί πάντα μετά από RESET, αναγνωρίζει UART και D8 σε σταθερό recovery PHY, ελέγχει αυθεντικότητα και όρια εγγραφής, γράφει τις επιτρεπόμενες σελίδες Flash και δεν εκκινεί μη έγκυρο image. Μετά την επιτυχή εργαστηριακή δοκιμή θα προστατευθεί με κατάλληλα boot lock bits.
- Stage 1: προαιρετικά αναβαθμίσιμο επίπεδο bootloader/γρήγορης μεταφοράς σε δεσμευμένο τμήμα του application Flash. Δεν εκτελεί SPM απευθείας, αλλά καλεί ελεγχόμενο API του Stage 0. Επαναγράφεται ακόμη κι αν έχει καταστραφεί, μέσω του Stage 0.
- Application: discovery, GPIO, λοιποί drivers, TinyML. Αναβαθμίσιμη ανεξάρτητα από το Stage 1.

Ενδεικτικός χάρτης byte addresses, όχι ακόμη επικυρωμένο linker layout:
| Περιοχή | Διευθύνσεις | Μέγεθος |
|---|---|---:|
| Application | 0x0000–0x67FF | 26 KiB |
| Stage 1 | 0x6800–0x6FFF | 2 KiB |
| Stage 0 | 0x7000–0x7FFF | 4 KiB |
Το μέγεθος Stage 1 μπορεί να αλλάξει μετά από πραγματικό build. Κάθε σελίδα είναι 128 bytes. Έλεγχος linker, boot vector, reset startup και ISR/IVSEL πριν από εγκατάσταση. Με προστατευμένο BLS δεν αναβαθμίζεται το Stage 0 χωρίς ISP· αυτό είναι η συνειδητή σταθερή ρίζα ανάκτησης. Πλήρης αυτοαντικατάσταση του Stage 0 είναι τεχνικά δυνατή εάν μείνει ξεκλείδωτος, αλλά απώλεια ρεύματος κατά την εγγραφή του reset vector μπορεί να απαιτήσει ISP. Δεν την επιλέγουμε ως κανονική διαδικασία.

## 3. Πρωτόκολλα που μελετήθηκαν
| Πρωτόκολλο | Χρήσιμο στοιχείο | Περιορισμός |
|---|---|---|
| AVR109 | UART, block μεταφορές και SPM | Δεν παρέχει από μόνο του multi-master, addressing και σύγχρονη αυθεντικοποίηση |
| AVR061/STK500, Optiboot | Συμπαγής serial bootloader, διαθέσιμα εργαλεία | Δεν λύνει το δίκτυο πολλών κόμβων ή την ασφαλή αυτόνομη αναβάθμιση του root |
| Microchip AVR947/AVR274 | Single-wire bootloader και software UART σε GPIO, CRC | Τεκμηριώνει point-to-point/master-slave προσέγγιση, όχι έτοιμο multi-master NLP |
| LIN | Μία γραμμή, οικονομικό PHY | Ένας commander, κατάλληλο ως ιδέα για session master, όχι ως μόνιμη αρχιτεκτονική |
| CAN | Dominant/recessive, bitwise arbitration, CRC/retry | Κλασικό CAN χρειάζεται διαφορετικό φυσικό επίπεδο/ελεγκτή. Δανειζόμαστε την αρχή διαιτησίας, όχι την καλωδίωση |
| MCUboot serial recovery | Version, image validation, recovery και επανεκκίνηση μετά από διακοπή | Σχεδιασμένο κυρίως για 32-bit MCU· δεν το μεταφέρουμε αυτούσιο σε 2 KB SRAM |

Επιλογή: δικό μας compact binary NLP framing, ανεξάρτητο από UART ή D8. Ο αρχικός πειραματικός PHY 12 kbit/s δεν είναι οριστικός ρυθμός. Δοκιμή υψηλότερων ρυθμών με scope, διαφορετικά φορτία και πραγματικές ταυτόχρονες εκπομπές. Timer-driven NRZ/open drain, αρχική CSMA με ανίχνευση σύγκρουσης/retry· CAN-style bitwise arbitration μόνο εάν επαληθευθεί συγχρονισμός όλων των κόμβων.

## 4. OTA χωρίς αλλαγή USB ή καλωδίωσης
Το ίδιο packet envelope περνά είτε από τον UART του τοπικού κόμβου είτε από τον D8 bus. Ο host επιλέγει UID/στόχο, όχι ποιος κόμβος συνδέεται με USB. Οποιοσδήποτε λειτουργικός κόμβος μπορεί να προωθεί πακέτα προς τον απομακρυσμένο στόχο. Στόχος σχεδιασμού: και το recovery mode να μπορεί να προωθεί ελεγχόμενα πακέτα, ή τουλάχιστον να δέχεται απευθείας μέσω UART και D8, ώστε ο host να μπορεί πρώτα να επαναφέρει τον συνδεδεμένο κόμβο.
Η ενημέρωση αποκτά προσωρινό session/lease στο multi-master bus για συγκεκριμένο στόχο, όχι μόνιμο master. Μεταφέρεται περιορισμένος αριθμός διαδοχικών chunks ανά σελίδα Flash (128 B), με ACK μετά από πραγματικό readback, retries, timeout και idempotent retransmission. Πριν από την εγγραφή επαληθεύεται αυθεντικοποιημένο manifest (τύπος MCU, UID/στόχος, τμήμα, μήκος, έκδοση, όρια), και πριν την αποδοχή της σελίδας ελέγχεται η αυθεντικότητα της σελίδας. CRC για σφάλματα μεταφοράς δεν αποτελεί αυθεντικοποίηση. Μελέτη AES-CMAC 128-bit (NIST SP 800-38B), δοκιμή γνωστών διανυσμάτων και πραγματικής χρήσης Flash/SRAM πριν επιλεγεί ο αλγόριθμος. Όχι κλειδιά σε δημόσιο repo ή κοινόχρηστα αρχεία.
Κατάσταση update και δεσμευμένο monotonic version σε ανθεκτικά, ελεγμένα records EEPROM. Μετά από πλήρη επαλήθευση image γράφεται ο δείκτης εγκυρότητας τελευταίος· αποτυχημένη ενημέρωση μένει σε recovery και επαναλαμβάνεται. Με 32 KiB Flash δεν υπόσχεται κανείς πλήρες A/B rollback 26 KiB εφαρμογής χωρίς πρόσθετη μνήμη. Το προηγούμενο image μπορεί να κρατηθεί στον host και να ξανασταλεί εφόσον το επιτρέπει η πολιτική εκδόσεων.
Στα 12 kbit/s με 8N1 έχουμε θεωρητικό ανώτατο 1.200 bytes/s πριν framing, παύσεις, ασφάλεια, ACK και εγγραφή Flash. Μια εικόνα 26 KiB απαιτεί τουλάχιστον περίπου 22 s στον δίαυλο, όχι αυτός ο πραγματικός χρόνος OTA. Στόχος μέτρησης 1–2 λεπτά, εφόσον το επιβεβαιώσουν τα chip.

## 5. Σειρά εργασιών και κριτήρια αποδοχής
1. Freeze προδιαγραφής κοινού PHY, μορφής πακέτου και recovery API μεταξύ boot stages και εφαρμογής.
2. Νέος Stage 0, Stage 1 και host updater, linker scripts/ελέγχους ορίων και format εικόνων.
3. Build P/PB: αποδεκτά μεγέθη, no overlaps, unit tests CRC/MAC, malformed packets, wrong UID/MCU, out-of-range writes, απώλεια frame, διπλές σελίδες και επανεκκινήσεις. Δοκιμές αστοχίας Flash/update state σε εξομοίωση όπου υποστηρίζεται.
4. Μόνο όταν περάσουν αυτά: πρώτη προετοιμασία ενός κόμβου μέσω ISP αν το υπάρχον lock απαιτείται, με backup και επαλήθευση ταυτότητας. Καμία μόνιμη αλλαγή καλωδίωσης. Δοκιμή recovery μέσω USB-UART, μετά προσθήκη απομακρυσμένου κόμβου και μέσω D8.
5. Έλεγχος διακοπής ρεύματος πριν/κατά/μετά από εγγραφή σελίδας Stage 1 και εφαρμογής, και επιβεβαίωση ότι το Stage 0 εξακολουθεί να μπορεί να ανακτήσει τον κόμβο. Ακολούθως τρεις κόμβοι, κάθε κόμβος ως USB gateway, δοκιμές OTA και στα έξι ζεύγη.
6. Drivers LED/LCD, GPIO/PWM/ADC και TinyML μετά από σταθερό PHY/boot/OTA. Δεν γίνεται πρόωρη εγκατάσταση δοκιμαστικής εφαρμογής που θα μπορούσε να διακόψει την υπάρχουσα δυνατότητα αναβάθμισης.

## Πηγές (πρωτογενείς)
- [Microchip ATmega328P Datasheet, Boot Loader Support](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf#page=229)
- [Microchip ATmega328PB, Overview](https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-F264F219-E7B7-4649-935F-CEC066CD9A6B.html)
- [Microchip ATmega328PB, Boot Lock Bits](https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-EADFCE66-B1C7-489C-9D0F-53FEB6120B50.html)
- [Microchip AVR109 Self Programming](https://ww1.microchip.com/downloads/en/Appnotes/doc1644.pdf)
- [Microchip AVR947 Single-Wire Bootloader](https://www.microchip.com/en-us/application-notes/an42034)
- [Microchip AVR274 Single-Wire Software UART](https://www.microchip.com/en-us/application-notes/an274)
- [Microchip AVR061 STK500](https://www.microchip.com/en-us/application-notes/an2525)
- [Optiboot: How it works](https://github.com/Optiboot/optiboot/wiki/HowOptibootWorks)
- [Microchip CAN fundamentals](https://developerhelp.microchip.com/xwiki/bin/view/applications/can/overview/fundamentals/)
- [Microchip LIN responder overview](https://onlinedocs.microchip.com/oxy/GUID-B7666D4F-36FA-49F5-A6B9-6E459341A91F-en-US-2/index.html?contextId=LIN-RESPONDER-GETTING-STARTED)
- [MCUboot design](https://docs.mcuboot.com/design) και [serial recovery](https://docs.mcuboot.com/serial_recovery.html)
- [NIST SP 800-38B, CMAC](https://csrc.nist.gov/pubs/sp/800/38/b/upd1/final)
- [Παλιά έκδοση PACK8, αποκλειστικά ως τεκμήριο της υφιστάμενης προστασίας](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/1edaada42b32c640e1eb1545026bf6ee4170b434/bootloader/PACK8_ROOT_GR.md)

## 6. Πρόσθετες απαιτήσεις που επιβεβαιώθηκαν
- Ο host μέσω USB-UART πρέπει να αναβαθμίζει τόσο τον ίδιο τον συνδεδεμένο κόμβο όσο και οποιονδήποτε απομακρυσμένο κόμβο μέσω D8/NLP-BUS, χωρίς μετακίνηση της USB. Όλοι οι κόμβοι είναι ισότιμοι gateway.
- Η τοπική αναβάθμιση πρέπει να παραμένει δυνατή ακόμη όταν οι δύο άλλοι κόμβοι δεν ανταποκρίνονται. Ο host αναγνωρίζει ξανά τον ίδιο UID μετά από reset και συνεχίζει τη συνεδρία ή την επαναφορά.
- Το ενσωματωμένο LED D13 (PB5) αναβοσβήνει σε bootloader, firmware update και recovery mode, και τερματίζει την ένδειξη όταν φορτωθεί έγκυρη εφαρμογή. Η ένδειξη είναι μη αποκλειστική (timer/tick) ώστε να μην εισάγει καθυστερήσεις στον PHY.
- Κριτήριο αποδοχής: με USB διαδοχικά στους κόμβους 1, 2, 3, ελέγχουμε και τις τρεις τοπικές και τις έξι απομακρυσμένες διαδρομές ενημέρωσης, χωρίς μετακίνηση USB στη διάρκεια κάθε δοκιμής. Παρατηρούμε το D13 κατά την είσοδο, μεταφορά, ανάκτηση και εκκίνηση της εφαρμογής.
## 7. Προτεραιότητα μεγέθους bootloader
Το πραγματικό συνολικό κόστος Flash (Stage 0 + Stage 1 + τυχόν δεσμευμένο κενό) ελαχιστοποιείται, χωρίς έκπτωση στην ανάκτηση, στην επικοινωνία και στην αυθεντικοποίηση. Αρχικός στόχος Stage 0 ≤ 2 KiB και η μικρότερη λειτουργική έκδοση Stage 1. Το αρχικό ενδεικτικό memory map της §2 δεν είναι δεσμευτικό. Οι διαθέσιμες περιοχές hardware boot είναι 512 B, 1 KiB, 2 KiB ή 4 KiB: μετά από επιτυχή build και ελέγχους επιλέγεται η μικρότερη που χωρά τον Stage 0, ώστε να μη δεσμευτεί άσκοπα Flash. Η ρύθμιση BOOTSZ διατηρείται σταθερή μετά την αρχική εγκατάσταση. Για κάθε MCU καταγράφονται `.text`, `.data`, `.bss`, συνολική δεσμευμένη Flash, μέτρηση μέγιστου stack και διαθέσιμη Flash εφαρμογής.
## 8. Ταυτότητα UID
Ο Stage 0 είναι υπεύθυνος για την ανάγνωση και την έκθεση της σταθερής ταυτότητας στο Stage 1 και στην εφαρμογή. Στους ATmega328PB το εργοστασιακό serial number έχει 10 bytes στη Signature Row, 0x000E–0x0017 (SIGRD/SPMEN και LPM σύμφωνα με το AT15007). Στον ATmega328P δεν τεκμηριώνεται αντίστοιχο εγγυημένο εργοστασιακό UID· το 3-byte device signature χαρακτηρίζει το μοντέλο, όχι το μεμονωμένο chip. Εκχωρούμε μοναδικό UID από τον host κατά την πρώτη προετοιμασία, αποθηκεύοντάς το σε δεσμευμένο και επαληθευμένο record EEPROM. Η EEPROM ταυτότητα δεν αλλάζει με firmware ή Stage 1 update, και διατηρείται/επαναφέρεται στην περίπτωση μελλοντικής διαγραφής όλου του chip. Η εργοστασιακή και η εκχωρημένη ταυτότητα έχουν διακριτό namespace και συνεπή μορφή· σε καθημερινή επικοινωνία χρησιμοποιείται μικρότερο Node ID, με ανίχνευση διπλοεγγραφής και επαναδιαπραγμάτευση αν χρειαστεί. Το UID δεν είναι μυστικό κλειδί ούτε απόδειξη αυθεντικότητας.
Πηγή: https://onlinedocs.microchip.com/oxy/GUID-CBDC1838-0100-4F26-A45A-134958193C3B-en-US-4/GUID-6D4BB10B-985D-4E72-B3CE-B759DD89B4FA.html
## 9. Μέγιστη ταχύτητα
Στο USB/UART, για 16 MHz, η πραγματική UART έχει θεωρητικό ανώτατο 2 Mbit/s σε U2X=1, UBRR=0. Ο CH340 δηλώνεται από την WCH επίσης έως 2 Mbit/s. Δοκιμή σε 250 kbit/s, 500 kbit/s, 1 Mbit/s και 2 Mbit/s, με έλεγχο ροής ανά chunk/σελίδα για να μην υπερχειλίζει το RX του AVR. Μετά από αστοχία διαπραγμάτευσης, επιστρέφουμε σε γνωστό ασφαλές recovery baud χωρίς ISP. Το 2 Mbit/s είναι όριο datasheet, όχι μετρημένο ωφέλιμο throughput.
Στο D8 (software PHY open-drain), στα 16 MHz έχουμε 320 CPU cycles ανά bit στα 50 kbit/s, 160 στα 100 kbit/s, 128 στα 125 kbit/s και 64 στα 250 kbit/s. Ο τρέχων δοκιμαστικός PHY έχει δύο interrupts ανά bit TX· απαιτεί περαιτέρω βελτιστοποίηση για υψηλές ταχύτητες. Αλλάξαμε τον Timer1 από prescaler /8 σε /1 και καταργήσαμε τους βρόχους μετατόπισης ανά bit και περιττά function calls. Δοκιμή 12, 24, 32, 38.4, 50, 64 kbit/s, μετά 100, 125, 250 kbit/s με βελτιστοποιημένο ή polling/burst PHY αν χρειάζεται. Δεν εγγυόμαστε ρυθμό μέχρι πραγματικές δοκιμές σε τρεις κόμβους, με collisions και LCD/LED. Υψηλότερα recovery rates μόνο μετά από μετρήσεις και δυνατότητα fallback. Χωρίς αλλαγή hardware η άνοδος του D8 εξαρτάται από pull-up και συνολική χωρητικότητα καλωδίων, μετράμε rise time και το πραγματικό περιθώριο HIGH. Κριτήριο ταχύτητας: payload goodput, retries, CRC errors, 6 κατευθύνσεις και OTA readback, όχι μόνο ωμό bitrate.
Πηγές: https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-11CBA7D1-1FAC-48E4-8FEF-F258AE533908.html και https://www.wch.cn/products/CH340.html
