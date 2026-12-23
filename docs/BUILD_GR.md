# NLP-BUS v0.45 Agent IO | Μεταγλώττιση και εγκατάσταση σε Windows

**Υποστηριζόμενη κληρονομημένη διαδρομή.** Η ενιαία v0.45 προσθέτει τοπικές υπηρεσίες OP13, metadata και νέα dual-root βαθμίδα. Βλ. [νέες υπηρεσίες](PERIODIC_SERVICES_GR.md). Η v0.46 αφορά μόνο offline host proof. Η αρχική εγκατάσταση φυσικού root απαιτεί εξωτερικό ISP.


**Οδηγός συμβατής legacy λειτουργίας v0.17.** Για το νέο compact firmware v0.27 απαιτείται ρητά επιλεγμένο compact transport και host v0.28. Βλ. [compact USB](COMPACT_USB_GR.md). Μη χρησιμοποιείτε τις παλιές ASCII εντολές προς compact firmware. Η έκδοση host v0.28 έχει περάσει 217 offline δοκιμές, δεν υποστηρίζεται αυτόματη επιλογή transport.


Η v0.17 είναι η γενική εφαρμογή IO για ATmega. Ο bootloader και η αυθεντικοποίηση OTA της v0.6 παραμένουν συμβατά στα 8 kbit/s. Τα παρακάτω βήματα χρειάζονται μόνο για πρώτη εγκατάσταση ή ενημέρωση της εφαρμογής, όχι για τις καθημερινές live εντολές.

## 1. Εργαλεία και φάκελοι

Εκτελέστε τις εντολές από τη ρίζα του πακέτου. Χρησιμοποιήθηκε Arduino AVR Core 1.8.8, AVR-GCC 7.3.0-atmel3.6.1-arduino7 και AVRDUDE 8.0.0-arduino1. Ο compiler πρέπει να υποστηρίζει `atmega328pb`. Μην διαλέξετε 328P για να παρακάμψετε έλλειψη υποστήριξης PB.

```powershell
py -m pip install -r requirements.txt
$arduino = Join-Path $env:LOCALAPPDATA 'Arduino15\packages\arduino'
$avr = Join-Path $arduino 'tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin'
$core = Join-Path $arduino 'hardware\avr\1.8.8'
$du = Join-Path $arduino 'tools\avrdude\8.0.0-arduino1'
$avrdude = Join-Path $du 'bin\avrdude.exe'
$conf = Join-Path $du 'etc\avrdude.conf'
$local = Join-Path $env:LOCALAPPDATA 'NLP-BUS\bench-A'
$keyDir = Join-Path $local 'key'
New-Item -ItemType Directory -Force $local | Out-Null
```

Αν οι εκδόσεις ή η διαδρομή διαφέρουν, βρείτε τους πραγματικούς φακέλους του Arduino15 και προσαρμόστε τις μεταβλητές. Το `bench-A` είναι ενδεικτικός ιδιωτικός φάκελος έξω από το Git.

## 2. Δημιουργία ή επιλογή τοπικού κλειδιού

**Νέος πάγκος, μία φορά:**

```powershell
py .\nlp_upload.py keygen --out "$keyDir"
```

Δημιουργούνται `key.h` για τη μεταγλώττιση του bootloader και `nlp.key` για τον uploader. Είναι το ίδιο μυστικό σε δύο μορφές, όχι δύο εναλλάξιμα ανεξάρτητα κλειδιά. Το εργαλείο αρνείται να αντικαταστήσει υπάρχον αρχείο. Ελέγξτε μόνο ότι υπάρχουν, χωρίς να τυπώσετε τα περιεχόμενα. Φυλάξτε και τα δύο σε ασφαλές αντίγραφο με περιορισμένη πρόσβαση. Σε κοινόχρηστο Windows PC επιβεβαιώστε τα δικαιώματα του φακέλου στον Explorer. Μην τα βάλετε σε cloud sync, issue, release, commit, screenshots ή chat.

**Υπάρχων πάγκος:** μην τρέξετε ξανά `keygen`. Ορίστε το `$keyDir` στον ασφαλή φάκελο του υπάρχοντος, ταιριαστού ζεύγους. Ένα καινούργιο κλειδί δεν κάνει OTA σε ήδη ρυθμισμένους κόμβους. Αν χαθεί το κλειδί, επαναπροβλέψτε τους δικούς σας κόμβους μέσω ISP με αντίγραφα και ελεγχόμενη διαδικασία, όχι μέσω του κανονικού OTA.

**Μένουν τοπικά:** κλειδιά, τα αρχεία bootloader HEX/ELF, το combined HEX, αντίγραφα Flash/EEPROM, ιδιωτικά πλάνα OTA και logs. Ο bootloader ενσωματώνει το κλειδί στο build. Μην ανεβάζετε ούτε αντίγραφα ούτε παράγωγα που το περιέχουν.

## 3. Μεταγλώττιση εφαρμογής και bootloader

| MCU | Υπογραφή MCU μέσω ISP | Προφίλ |
| --- | --- | --- |
| ATmega328P | `1E 95 0F` | `agent_8k` |
| ATmega328PB | `1E 95 16` | `pb_agent_8k` |

Παράδειγμα 328P. Για PB αλλάξτε **και** τις δύο μεταβλητές. Κρατήστε ίδια τιμή PHY στην εφαρμογή, στον bootloader και στα υπόλοιπα μέλη του διαύλου.

```powershell
$mcu = 'atmega328p'
$profile = 'agent_8k'
$bootOut = Join-Path $local $mcu
py .\nlp_build.py $profile --avr "$avr" --core "$core"
.\bootloader\Build-Bootloader.ps1 -AvrBin "$avr" -Mcu $mcu -Phy 8 -KeyDirectory "$keyDir" -OutputDirectory "$bootOut"
py .\nlp_upload.py merge --app ".\firmware\$profile\application.hex" --boot "$bootOut\nlp_boot.hex" --out "$bootOut\combined.hex"
```

Σταματήστε σε κάθε σφάλμα. Το build ελέγχει τα όρια μνήμης. Το merge ελέγχει τις περιοχές Flash. Στο πακέτο υπάρχουν μόνο **application-only** HEX. Το εργαλείο `prepare` ελέγχει υποχρεωτικά το SHA-256 του HEX, τα όρια εφαρμογής και τα στοιχεία του manifest. Το δημόσιο πακέτο διαθέτει προελεγμένο HEX εφαρμογής, όχι ELF. Εάν μεταγλωττίσετε τοπικά, ελέγχεται επίσης το hash του ELF που παράγεται όταν υπάρχει. Μην ανακατεύετε HEX και manifest διαφορετικών builds.

## 4. ISP: σύνδεση, επιβεβαίωση και πρώτη εγκατάσταση

1. Φορτώστε το παράδειγμα **ArduinoISP** σε ξεχωριστό Nano/Uno από το Arduino IDE. Στη διάταξη αναφοράς το Arduino-as-ISP εμφανίστηκε σε ξεχωριστή COM και χρησιμοποιήθηκε στα 19200 baud.
2. Με τροφοδοσίες κλειστές και τον στόχο απομονωμένο από D8 και άλλα περιφερειακά, συνδέστε τα παρακάτω. Δώστε ρεύμα από **μία μόνο** συμβατή πηγή. Μην ενώνετε ανεξάρτητες τροφοδοσίες ή τάσεις διαφορετικών επιπέδων.

| Nano προγραμματιστής | Nano-τύπου στόχος | Σήμα |
| --- | --- | --- |
| D10 | RESET | Reset προγραμματισμού |
| D11 | D11 / MOSI | Δεδομένα προς στόχο |
| D12 | D12 / MISO | Δεδομένα από στόχο |
| D13 | D13 / SCK | Ρολόι |
| GND | GND | Κοινή αναφορά |
| 5 V | 5 V, μόνο αν τροφοδοτεί ο προγραμματιστής | Μία πηγή τροφοδοσίας |

Αν ανοίγοντας τη COM γίνεται auto-reset στον προγραμματιστή, χρησιμοποιήστε το 10 µF του οδηγού Arduino: + στο RESET του **προγραμματιστή**, − στο GND, αφού φορτώσετε το ArduinoISP. Δεν μπαίνει στο RESET του στόχου. Επαληθεύστε το pinout αν η πλακέτα δεν είναι Nano-τύπου.

3. Επιβεβαιώστε τη φυσική signature πριν από κάθε εγγραφή. Αν δεν ταιριάζει, σταματήστε. Μην χρησιμοποιήσετε `-F`.

```powershell
$ispPort = 'COMx'  # Παράδειγμα: COM του ξεχωριστού προγραμματιστή
$isp = @('-C',$conf,'-c','arduino_as_isp','-P',$ispPort,'-b','19200','-p',$mcu)
& $avrdude @isp -v
```

4. Πάρτε backup σε **νέο** ιδιωτικό φάκελο ανά κόμβο. Οι εντολές αυτού του τμήματος εκτελούνται από εκεί ώστε τα ονόματα των αρχείων AVRDUDE να είναι σχετικά.

```powershell
$backup = Join-Path $local ('backup-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory $backup | Out-Null
Push-Location $backup
& $avrdude @isp -U flash:r:flash_before.hex:i -U eeprom:r:eeprom_before.bin:r
& $avrdude @isp -U lfuse:r:lfuse.txt:h -U hfuse:r:hfuse.txt:h -U efuse:r:efuse.txt:h -U lock:r:lock.txt:h
Pop-Location
```

Ελέγξτε ότι οι αναγνώσεις πέτυχαν. Για αναβάθμιση υπάρχοντος κόμβου κρατήστε την **EEPROM του ίδιου κόμβου** για να μη χαθούν UID, capabilities και κατάσταση OTA. Μην κλωνοποιείτε EEPROM άλλου κόμβου. Σε μονάδα που ήταν ήδη σε διακοπείσα ενημέρωση, ακολουθήστε ανάκτηση πριν από τυχόν επαναφορά EEPROM.

5. Ο bootloader απαιτεί boot section 4 KiB και reset προς αυτό. Στον **συγκεκριμένο** πάγκο 16 MHz με εξωτερικό ρολόι οι επιβεβαιωμένες τιμές ήταν LFUSE/HFUSE/EFUSE `FF/D8/FD`. Δεν τις εφαρμόζετε τυφλά σε άλλο hardware. Αν το δικό σας ρολόι, brown-out ή ρυθμίσεις διαφέρουν, ελέγξτε το datasheet του MCU πριν αλλάξετε fuse. Για την ακριβή διαμόρφωση του πάγκου, εάν μόνο το HFUSE πρέπει να αλλάξει και το έχετε επαληθεύσει, η εντολή είναι `& $avrdude @isp -U hfuse:w:0xD8:m`. Διατηρήστε RESET και SPI programming ενεργά.

6. Μόνο αφού ελέγξετε backup, στόχο, τροφοδοσία και fuses: κάντε chip erase, γράψτε και επαληθεύστε το **combined** HEX. Το chip erase μπορεί να διαγράψει EEPROM και να επαναφέρει lock bits. Για υφιστάμενο υγιή κόμβο, πριν επιστρέψει στον δίαυλο επαναφέρετε την EEPROM του ίδιου κόμβου. Για νέα πλακέτα αφήστε την κενή ώστε να αποκτήσει δικό της UID. Αν κατά το erase διατηρήθηκε προϋπάρχουσα EEPROM, μην την αντιμετωπίζετε ως κενή.

```powershell
Copy-Item -LiteralPath "$bootOut\combined.hex" -Destination "$backup\combined.hex"
Push-Location $backup
& $avrdude @isp -e -D -U flash:w:combined.hex:i -U flash:v:combined.hex:i
# Μόνο για αναβάθμιση υπάρχοντος υγιούς κόμβου:
# & $avrdude @isp -D -U eeprom:w:eeprom_before.bin:r -U eeprom:v:eeprom_before.bin:r
Pop-Location
```

7. Αποσυνδέστε ISP, επαναφέρετε D8/GND και τροφοδοσία. Περιμένετε join. Ορίστε αναγνωριστικά σε σταθερή σειρά με `NODE 1` κ.λπ. από τη **δική τους** σειριακή σύνδεση, εφόσον είναι ελεύθερα. Ελέγξτε `STATUS`, `FIRMWARE INFO` και `DISCOVER`. Η v0.17 Agent IO δεν χρησιμοποιεί προκαθορισμένα LED ή device-specific capabilities. Ελέγξτε τους ελεύθερους πόρους, χωρίς εγγραφή:

```powershell
py .\nlp_agent.py --port COMx discover
py .\nlp_io.py --port COMx --node 2 resources
```

Χρησιμοποιήστε την πραγματική COM και τα αναγνωριστικά που επέστρεψε το discovery. Οι D0/D1 και D8 είναι δεσμευμένες. Οι ρυθμίσεις GPIO/διαύλων είναι δυναμικές και χάνονται σε reset, όχι μόνιμα EEPROM profiles. Αν μεταβαίνετε από v0.6, καθαρίστε τις παλιές δηλωμένες δεσμεύσεις πριν την αναβάθμιση, όπως αναφέρεται στον οδηγό Agent IO.

## 5. OTA: ενημέρωση εφαρμογής πάνω στον δίαυλο

1. Κλείστε GUI και serial monitors. Κρατήστε σταθερή τροφοδοσία. Ο κόμβος με USB είναι ο **gateway**, όχι ο στόχος της ίδιας ενημέρωσης. Για να ενημερώσετε τον gateway, μετακινήστε το USB σε άλλον λειτουργικό κόμβο και κάντε νέο discovery.
2. Επιλέξτε τοπικά χτισμένο profile που ταιριάζει σε MCU, PHY και capabilities. Ο μετρητής είναι ο επόμενος επιτρεπτός βάσει των ιδιωτικών καταγραφών της εγκατάστασης. Δεν αντιγράφετε τον μετρητή ενός demo ή άλλου κόμβου.
3. Παράδειγμα για μια **νέα** εγκατάσταση, με στόχο 2, επιβεβαιωμένο πρώτο counter 1 και gateway στη COM5. Το `prepare` δεν γράφει flash. Ελέγξτε χειροκίνητα σχέδιο και hash πριν από την επόμενη εντολή.

```powershell
py .\nlp_agent.py --port COMx discover
$plan = Join-Path $local 'node2_plan.json'
py .\nlp_agent.py --port COMx prepare 2 agent_8k 1 --differential --out "$plan"
Get-Content -LiteralPath $plan
# Μόνο μετά τον έλεγχο και με το hash του τρέχοντος σχεδίου:
$approved = Read-Host 'Reviewed approval_sha256'
py .\nlp_agent.py --port COMx deploy --plan "$plan" --approve $approved --key "$keyDir\nlp.key"
```

Για Full Fast χρησιμοποιήστε `--fast` αντί για `--differential`. Ο οδηγός `nlp_agent.py` χρησιμοποιεί την επαληθευμένη αρχική διαδρομή μεταφοράς από προεπιλογή. Το `nlp_upload.py upload` διαθέτει προαιρετικό `--pipeline-window 2` για δύο εκκρεμή πλαίσια, το οποίο δοκιμάστηκε με επιτυχία σε πραγματικό πάγκο. Η επιλογή παραμένει πειραματική: χρησιμοποιήστε την μόνο μετά από έλεγχο του πραγματικού gateway, UID, MCU, counter και hash του image, με αποκλειστική σειριακή σύνδεση, την υπάρχουσα ιδιωτική εγκατάσταση και δυνατότητα ανάκτησης μέσω ISP. Το `--help` περιγράφει ορίσματα. Ο εγκατεστημένος bootloader παραμένει αμετάβλητος. Κριτήριο επιτυχίας: τελικό ACK, επανεμφάνιση ίδιου UID, σωστό MCU/PHY και απάντηση API 0x0900 μέσω του `nlp_io.py resources`. Ένα αναβόσβημα D13 δεν είναι απόδειξη επιτυχίας. Αν χαθεί η σύνδεση, μη διακόψετε αμέσως την τροφοδοσία και μην αλλάξετε αυθαίρετα counter. Ελέγξτε την πραγματική κατάσταση και τις οδηγίες ανάκτησης. Σε περίπτωση αποτυχίας επανένταξης κρατήστε διαθέσιμο το ISP και τα ιδιωτικά αντίγραφα. Δεν υπάρχει A/B rollback.

## 6. Παραδείγματα και έλεγχοι v0.17

```powershell
$env:PYTHONPATH = (Get-Location).Path
py -m unittest discover -s tests
py .\nlp_agent_io.py
py .\examples\i2c_discovery.py --port COMx --nodes 1 2 3 --allow-write
py .\examples\batch_lcd_clock.py --port COMx --bridge 1 --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
py .\examples\pc_stats_lcd.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

Τα παραδείγματα απαιτούν τη διαμόρφωση του πραγματικού πάγκου, διαθέσιμη COM και συμβατές ηλεκτρικές στάθμες. Το παράδειγμα στατιστικών υπολογιστή αφορά τα Windows. Διαβάστε τη συνδεσμολογία στο [αναφορά Agent IO](PROTOCOL_GR.md) και στα [παραδείγματα](../examples/README.md) πριν επιτρέψετε εγγραφές. Η I²C διεύθυνση δεν πιστοποιεί μόνη της το μοντέλο περιφερειακού. Η εφαρμογή v0.17 δεν αναβαθμίζει τον bootloader μέσω OTA. Για σύνδεση πραγματικού AI agent με τον διαύλο, χρησιμοποιήστε το [εγχειρίδιο MCP](INVENTORY_MCP.md) και την [εφαρμογή Studio](../studio/README_STUDIO_GR.md).

Ο πλήρης [τεχνικός οδηγός v0.17](NLP_BUS_v045_Protocol_Reference_GR.pdf) περιγράφει το API και το πρωτόκολλο.


## 7. Αυτόνομη ενημέρωση του ίδιου κόμβου USB

Η βασική εντολή `deploy` ενημερώνει απομακρυσμένο στόχο και δεν αλλάζει τον κόμβο USB. Η ειδική, χωριστή διαδρομή RLY2 προετοιμάζει δύο βοηθητικές εφαρμογές με υπογεγραμμένες σελίδες και εφεδρική εικόνα για τον στόχο USB. Εφαρμόστηκε στον Node1, με τον Node2 ως αποθήκη και τον Node3 ως προγραμματιστή. Όταν ο στόχος USB εισέλθει στον bootloader, δεν υπάρχει άμεση σειριακή πρόσβαση σε άλλους κόμβους. Ο υπολογιστής παραμένει αδρανής κατά την εγγραφή.

Η διαδικασία απαιτεί ρητή αποδοχή του κινδύνου, ανεξάρτητο ISP διαθέσιμο για ανάκτηση, το ήδη σωστό ιδιωτικό κλειδί, συμβατές εφαρμογές/MCU, ακριβή counter και έλεγχο πλήρους εικόνας. Δεν είναι εγγυημένη ανάκτηση σε αυθαίρετη αλλοίωση EEPROM ή βλάβη όλων των βοηθητικών κόμβων. Μην επανεκκινείτε, αποσυνδέετε, γράφετε νέες εικόνες ή επαναλαμβάνετε αβέβαιη ενεργοποίηση κατά την εργασία. Ο ίδιος ο bootloader δεν αναβαθμίζεται. Οι ακριβείς επιλογές εντολών του βοηθητικού εργαλείου παρέχονται στη [χωριστή τεκμηρίωση RLY2](../relay/README.md).

## Ρητά compact build profiles v0.27

Τα `size_compact_peer_agent_8k` (ATmega328P) και `pb_size_compact_peer_agent_8k` (ATmega328PB) είναι τα κοινά compact profiles και **δεν περιέχουν helper**. Για τοπική μεταγλώττιση απαιτούνται οι σωστές AVR/core διαδρομές και ρητά ελεγμένο `--peer-pin`/`--peer-interval-ms` μόνο κατόπιν επιβεβαίωσης της εγκατάστασης. Η υπηρεσία peer παραμένει disarmed. Τα helper profiles είναι ξεχωριστά εργαστηριακά εργαλεία, όχι κοινή εφαρμογή παραγωγής. Τα παλαιότερα normal legacy profiles διατηρούνται για συμβατότητα, δεν είναι τα ίδια HEX με compact. Flash common P 26.314 B, PB 26.648 B, SRAM 997 B. Το bootloader/PHY παραμένει αμετάβλητο.

## Ειδικευμένη μεταγλώττιση v0.45

Η κοινή εφαρμογή χρησιμοποιεί το controller-only WireController με αρχικά LGPL notices. Χωρίς NLP_MASTER_ONLY=1 χρησιμοποιείται upstream πλήρης Arduino Wire (το fit δεν εγγυάται). Τα αρχεία που προέρχονται από Arduino AVR core διατηρούν τους δικούς τους όρους, όχι την MIT του πρωτότυπου NLP-BUS. Η προετοιμασία/διάθεση απαιτεί unsigned app-only HEX με αυστηρό έλεγχο περιοχής μνήμης. Μεταγλώττιση v0.45 κοινής P/PB εφαρμογής 28.040/28.388 B, SRAM 974 B. Οι εικόνες root που ενσωματώνουν μυστικό είναι ιδιωτικές, ποτέ δημόσια διανομή.

### Πρώτη φυσική βαθμίδα dual-root και επόμενη εφαρμογή

Με νέα προστατευμένη βαθμίδα πρώτα ISP και ακριβής επαλήθευση MCU/εφαρμογής/EEPROM/fuses/lock. Στον συγκεκριμένο πάγκο επαληθεύτηκαν αμετάβλητα FF/D8/FD και 0xEF/BLB11=0 στους τρεις κόμβους. Μην αντιγράφετε fuse/lock τιμές σε άλλο chip χωρίς έλεγχο του επίσημου datasheet και της πραγματικής εγκατάστασης. Η επιβεβαιωμένη UART ενημέρωση Node1 PB ήταν 222/222 σελίδες, 51,11 s μέχρι τελικό ACK στην ίδια USB. Απαιτήθηκε χειροκίνητο RESET και απομόνωση D8 με pull-up· η ενεργή κοινή γραμμή χωρίς RESET δεν επικυρώθηκε. Αυτή είναι ενημέρωση εφαρμογής, όχι αντικατάσταση προστατευμένου root. Διατηρήστε ανεξάρτητο ISP και ιδιωτικές υπογεγραμμένες εικόνες.
