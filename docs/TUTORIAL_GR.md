# Οδηγός εγκατάστασης NLP-BUS 2.0.0-alpha.3 (Windows)

Ο οδηγός καλύπτει το τρέχον πειραματικό λογισμικό, όχι προηγούμενα firmware. Όλες οι εντολές εκτελούνται από τον αποσυμπιεσμένο φάκελο του έργου. Εάν έχεις ήδη την έκδοση Stage 0 αυτής της σειράς, **μην ξαναχρησιμοποιήσεις ISP**: πήγαινε στο Βήμα 4.

## 1. Υλικά και καλωδίωση

Για το επαληθευμένο πείραμα: Node1/Node3 ATmega328PB, Node2 ATmega328P, στα 16 MHz, 5 V Arduino-compatible πλακέτες, κοινή γραμμή D8/PB0/ICP1, pull-up στο 3,3 V, κοινή GND. Η γραμμή D8 παραμένει input όταν είναι HIGH και οδηγείται μόνο LOW. Μην τη συνδέσεις σε πηγή που την οδηγεί ενεργά HIGH. Επαλήθευσε κοινή γείωση, κατάλληλα επίπεδα τάσης, ρολόι και πραγματικό rise time. Η USB-UART πρέπει να έχει συμβατά επίπεδα με την πλακέτα. Στην αρχική δοκιμή χρησιμοποιήθηκαν CH340 και FTDI. Το LED D13/PB5 είναι η ένδειξη bootloader, ενώ το D4 υποστηρίζεται ως έξοδος LED με αυτόνομο χρονισμό.

```
                           3,3 V
                             |
                          pull-up
                             |
       D8 Node1  -----------+-----------  D8 Node2
                             |
                          D8 Node3
       GND Node1 -------- GND Node2 ----- GND Node3
```

Μην αλλάξεις τη συνδεσμολογία υπό τάση. Χρησιμοποίησε μία καθορισμένη τροφοδοσία ανά πλακέτα, αποφεύγοντας ανεπιθύμητη παράλληλη τροφοδοσία από ISP/USB.

## 2. Εργαλεία υπολογιστή

- Windows, Python 3.10+ και `pyserial`.
- AVR-GCC toolchain με υποστήριξη ATmega328P και 328PB (δοκιμή: 7.3.0-atmel3.6.1-arduino7).
- AVRDUDE 8.0.0 με ορισμούς `m328p`, `m328pb` και `stk500v1` (δοκιμή: 8.0.0-arduino1).
- Arduino IDE για το αρχικό sketch ArduinoISP στον ξεχωριστό προγραμματιστή. [Arduino software](https://www.arduino.cc/en/software), [Arduino ISP documentation](https://docs.arduino.cc/built-in-examples/arduino-isp/ArduinoISP/), [AVRDUDE](https://github.com/avrdudes/avrdude).

Εκτέλεσε `SETUP_WINDOWS.cmd`. Εγκαθιστά το `pyserial` και ελέγχει τις προεπιλεγμένες διαδρομές Arduino15. Αν έχεις εργαλεία αλλού, όρισε στο PowerShell τις διαδρομές (ο AVRDUDE_HOME πρέπει να περιέχει `bin/avrdude.exe` και `etc/avrdude.conf`):

```powershell
$env:NLP_AVR_GCC_BIN = "C:/path/to/avr-gcc/bin"
$env:NLP_AVRDUDE_HOME = "C:/path/to/avrdude"
python -m pip install -r requirements.txt
python -m serial.tools.list_ports -v
```

Προαιρετική μεταγλώττιση χωρίς εγγραφή μικροελεγκτή:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File build_boot.ps1
python -m unittest discover -s tests -v
```

Ο γενικός κώδικας εφαρμογής και Stage 1 υπάρχει ήδη στον `firmware/`. Ο Stage 0 δεν διανέμεται ως κοινό HEX: δημιουργείται με ξεχωριστό κλειδί για κάθε συσκευή.

## 3. Αρχικός προγραμματισμός Stage 0 (μία φορά)

Χρησιμοποίησε ξεχωριστό Arduino με το sketch ArduinoISP (STK500v1, 19200 baud). Για κλασικό Uno/Nano ATmega328P ως προγραμματιστή, D10 προς RESET του στόχου, MOSI προς MOSI, MISO προς MISO, SCK προς SCK, κοινή GND, κατάλληλη τροφοδοσία. Χρησιμοποίησε τα ICSP headers και ακολούθησε τις οδηγίες της συγκεκριμένης πλακέτας. Μην συγχέεις τη θύρα COM του ISP με τη θύρα USB του στόχου.

Η αρχική εγκατάσταση **διαγράφει την παλιά εφαρμογή και EEPROM**. Το εργαλείο απαιτεί δύο ανεξάρτητες αναγνώσεις Flash/EEPROM, επαλήθευση signature και fuses, και τρίτη ανάγνωση πριν την εγγραφή. Κράτησε τον φάκελο `private/` σε ασφαλές τοπικό αντίγραφο. Μην κοινοποιήσεις το κλειδί ή το ιδιωτικό root HEX.

Παράδειγμα για Node1 (328PB) με ISP στη θύρα COM7:

```powershell
python tools/provision.py --node 1 prepare
python tools/provision.py --node 1 --port COM7 backup
python tools/provision.py --node 1 --port COM7 --confirm-node 1 install
```

Αντίστοιχα για Node2 (328P) και Node3 (328PB), αλλάζεις το `--node` και επιβεβαιώνεις τον φυσικό στόχο. Περίμενε να ολοκληρωθεί κάθε εγκατάσταση πριν αποσυνδέσεις τον ISP. Κανονικά εμφανίζεται `Initial root and EEPROM verified` και μετά ο D13 αναβοσβήνει.

**Fuses:** η πραγματική δοκιμή έγινε με low=FF, high=D8, extended=FD. Ο προγραμματιστής δεν αλλάζει τις ασφάλειες όταν έχουν ήδη αυτή τη διάταξη. Μια συμβατή πλακέτα 16 MHz με high fuse DA ή άλλο D8–DF χρειάζεται 4 KiB boot section και BOOTRST. Μόνο εφόσον επιβεβαιώσεις ότι είναι συμβατή, χρησιμοποίησε `--configure-boot-fuses` και στο `backup` και στο `install`. Η επιλογή επεξεργάζεται αποκλειστικά τα τρία bits boot της high fuse. Ο συγκεκριμένος κλάδος αλλαγής fuse έχει ελεγχθεί λογικά, όχι σε δεύτερο φυσικό hardware· το εργαλείο σταματά σε μη αναγνωρισμένη διάταξη. Καμία αλλαγή clock fuse ή χρήση `-F`.

Εάν το backup αποτύχει, μη διαγράψεις τα αρχεία του. Μην επαναλαμβάνεις τυφλά το install. Εξέτασε το καλώδιο ISP, την τροφοδοσία και το σωστό chip.

## 4. Αναγνώριση και αναβάθμιση από USB

Βγάλε τον κόμβο από τον ISP, σύνδεσέ τον στο NLP-BUS και χρησιμοποίησε τη δική του USB-UART. Για την πρώτη αναγνώριση, το Stage 0 λειτουργεί στα 250000 baud (USB), 12000 bit/s (D8). Παράδειγμα στην COM8:

```powershell
python tools/updater.py --port COM8 --baud 250000 discover
```

Αντιγράφεις το πραγματικό UID 22 δεκαεξαδικών χαρακτήρων από το αποτέλεσμα. Στη συνέχεια, για παράδειγμα Node1/328PB, αντικαθιστάς το `UID` με το πραγματικό UID:

```powershell
python tools/updater.py --port COM8 --baud 250000 upload --uid UID --key-file private/node1/key.bin --component stage1 --version 1 --hex firmware/stage1_atmega328pb.hex
python tools/updater.py --port COM8 --baud 250000 upload --uid UID --key-file private/node1/key.bin --component app --version 1 --hex firmware/app_atmega328pb.hex --run
python tools/updater.py --port COM8 --baud 250000 discover
```

Για 328P χρησιμοποίησε τα αντίστοιχα `*_atmega328p.hex`. Πρέπει να ολοκληρωθούν 15 σελίδες Stage1, 207 σελίδες εφαρμογής και να εμφανιστεί `VERIFIED`. Η τελευταία αναγνώριση πρέπει να γράφει `application`. Οι επόμενες εκδόσεις αυξάνονται (π.χ. `--version 2`), ξεχωριστά για κάθε component, ώστε να μην επιχειρείται υποβάθμιση.

## 5. Αναβάθμιση άλλου κόμβου μέσω NLP-BUS

Με τουλάχιστον έναν κόμβο σε `application`, **δεν χρειάζεται μετακίνηση USB** για να ενημερώσεις τον άλλο. Πρόσθεσε τον άλλο κόμβο με τον Stage 0 ήδη εγκατεστημένο. Εκτέλεσε discovery μέσω της USB του gateway. Χρησιμοποίησε το UID, το ιδιωτικό κλειδί και το σωστό HEX του **στόχου** και όχι του gateway. Οι ίδιες εντολές upload λειτουργούν μέσω D8. Κάνε μία αναβάθμιση κάθε φορά. Το RUN επαναφέρει την εφαρμογή. Στις δοκιμές χρησιμοποιήθηκαν δύο διαφορετικοί USB gateway και έξι διαδρομές προς τους τρεις κόμβους.

## 6. Γρήγορη προσαρμοστική λειτουργία

Μόλις όλοι εμφανίζονται σε `application`, χρησιμοποίησε το script `RUN_ADAPTIVE.cmd` ή:

```powershell
python tools/adaptive_link.py --port COM8 --gateway UID_GATEWAY --remote UID_NODE2 UID_NODE3
```

Αντικατέστησε τα placeholders με τα πραγματικά UID. Ο ελεγκτής ξεκινά από 500 kbaud USB και 48 kbit/s D8, δοκιμάζει τα πακέτα, ανανεώνει την προσωρινή συνεδρία και ελέγχει την επικοινωνία. Δύο απώλειες σε κυλιόμενο παράθυρο 50 ελέγχων οδηγούν σε υποβάθμιση USB ή D8 και νέα επαλήθευση: USB 500→250 kbaud, D8 48→36→24→12 kbit/s. Ο ελεγκτής δοκιμάστηκε με πραγματικές αποτυχίες στα 1 Mbaud/56 kbit/s. Ο Stage 0 παραμένει πάντα στις ασφαλείς τιμές.

Για να τερματίσεις ομαλά, σε άλλη κονσόλα:

```powershell
New-Item -ItemType File -Force build/adaptive_stop
Get-Content build/adaptive_state.json
```

Όταν το status γίνει `stopped`, η χαμηλή ταχύτητα έχει επανέλθει. Αν κλείσει βίαια ο ελεγκτής ή κοπεί η USB, οι προσωρινές ταχύτητες εκπνέουν περίπου σε 12 s. Ο updater ζητά από τον τοπικό ελεγκτή να σταματήσει πριν ανοίξει τη σειριακή θύρα. Μη χρησιμοποιείς δεύτερο serial monitor ταυτόχρονα.

## 7. GPIO, LED και LCD

Δες τον [οδηγό hardware και τις εντολές](HARDWARE_GR.md).

## 8. TinyML

Δες τον [οδηγό εκπαίδευσης και inference](TINYML_GR.md). Ο ελεγκτής λαμβάνει την πρόταση των κόμβων, αλλά επιβεβαιώνει τον ρυθμό με πραγματική επικοινωνία.

## 9. Τι επαληθεύτηκε και τι όχι

Στους τρεις κόμβους εγκαταστάθηκε Stage 0 μία φορά, επαληθεύτηκε η εγγραφή Stage 1/app μέσω USB και D8, και οι συνδυασμένες δοκιμές ταχύτητας πέρασαν 900/900 πακέτα στα 500 kbaud/48 kbit/s. Ο USB gateway στον Node2 δεν δοκιμάστηκε λόγω πρόσβασης στη θύρα, και οι GPIO D4 και δύο LCD έχουν επαληθευτεί, ενώ το πρώτο μοντέλο TinyML πρόβλεψης ταχύτητας εκτελείται στους τρεις κόμβους· οι υπόλοιποι αισθητήρες και η ευρύτερη AI συνεργασία αποτελούν επόμενη φάση. Δες τα [αναλυτικά αποτελέσματα](BOOT_BUILD_TEST_GR.md) και την [αρχιτεκτονική](BOOT_PROTOCOL_DRAFT_GR.md). Η χρήση σε διαφορετικό hardware προϋποθέτει νέες μετρήσεις, όχι υπόθεση ότι οι ταχύτητες είναι καθολικές.

## 10. Προστασία και άδεια

Κράτησε το `private/` μόνο τοπικά ή σε ελεγχόμενο κρυπτογραφημένο backup. Το `LICENSE` είναι MIT. Οι εικόνες εφαρμογής είναι δημόσιες, αλλά κάθε εγκατάσταση δημιουργεί δικό της κλειδί. Δεν πρέπει να κοινοποιείται production Stage 0 ή dump Flash/EEPROM.
