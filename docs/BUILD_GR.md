# NLP-BUS v0.6 | Build και εγκατάσταση σε Windows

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

Αν οι εκδόσεις ή η διαδρομή διαφέρουν, βρείτε τους πραγματικούς φακέλους του Arduino15 και προσαρμόστε τις μεταβλητές. Το `bench-A` είναι παράδειγμα ιδιωτικού φακέλου έξω από το Git.

## 2. Δημιουργία ή επιλογή τοπικού κλειδιού

**Νέος πάγκος, μία φορά:**

```powershell
py .\nlp_upload.py keygen --out "$keyDir"
```

Δημιουργούνται `key.h` για τη μεταγλώττιση του bootloader και `nlp.key` για τον uploader. Είναι το ίδιο μυστικό σε δύο μορφές, όχι δύο εναλλάξιμα ανεξάρτητα κλειδιά. Το εργαλείο αρνείται να αντικαταστήσει υπάρχον αρχείο. Ελέγξτε μόνο ότι υπάρχουν, χωρίς να τυπώσετε τα περιεχόμενα. Φυλάξτε και τα δύο σε ασφαλές αντίγραφο με περιορισμένη πρόσβαση. Σε κοινόχρηστο Windows PC επιβεβαιώστε τα δικαιώματα του φακέλου στον Explorer. Μην τα βάλετε σε cloud sync, issue, release, commit, screenshots ή chat.

**Υπάρχων πάγκος:** μην τρέξετε ξανά `keygen`. Ορίστε το `$keyDir` στον ασφαλή φάκελο του υπάρχοντος, ταιριαστού ζεύγους. Ένα καινούργιο κλειδί δεν κάνει OTA σε ήδη ρυθμισμένους κόμβους. Αν χαθεί το κλειδί, επαναπροβλέψτε τους δικούς σας κόμβους μέσω ISP με αντίγραφα και ελεγχόμενη διαδικασία, όχι μέσω του κανονικού OTA.

**Μένουν τοπικά:** κλειδιά, τα αρχεία bootloader HEX/ELF, το combined HEX, αντίγραφα Flash/EEPROM, ιδιωτικά πλάνα OTA και logs. Ο bootloader ενσωματώνει το κλειδί στο build. Μην ανεβάζετε ούτε αντίγραφα ούτε παράγωγα που το περιέχουν.

## 3. Build εφαρμογής και bootloader

| MCU | Signature μέσω ISP | Profile |
| --- | --- | --- |
| ATmega328P | `1E 95 0F` | `basic_8k` |
| ATmega328PB | `1E 95 16` | `pb_basic_8k` |

Παράδειγμα 328P. Για PB αλλάξτε **και** τις δύο μεταβλητές. Κρατήστε ίδια τιμή PHY στην εφαρμογή, στον bootloader και στα υπόλοιπα μέλη του διαύλου.

```powershell
$mcu = 'atmega328p'
$profile = 'basic_8k'
$bootOut = Join-Path $local $mcu
py .\nlp_build.py $profile --avr "$avr" --core "$core"
.\bootloader\Build-Bootloader.ps1 -AvrBin "$avr" -Mcu $mcu -Phy 8 -KeyDirectory "$keyDir" -OutputDirectory "$bootOut"
py .\nlp_upload.py merge --app ".\firmware\$profile\application.hex" --boot "$bootOut\nlp_boot.hex" --out "$bootOut\combined.hex"
```

Σταματήστε σε κάθε σφάλμα. Το build ελέγχει τα όρια μνήμης. Το merge ελέγχει τις περιοχές Flash. Στο πακέτο υπάρχουν μόνο **application-only** HEX. Μεταγλωττίστε το profile τοπικά πριν από το `prepare` για OTA, επειδή το εργαλείο ελέγχει και το ELF που παράγεται τοπικά.

### Αυτόνομο blink στο D4

Για να αναπαραγάγετε το πείραμα σε νέους κόμβους, κάντε build μία παραλλαγή για κάθε MCU και διάστημα. Με `--out` κρατάτε χωριστά τις εικόνες. Το D4 πρέπει να έχει δηλωθεί ως `GPIO_OUT`.

```powershell
py .\nlp_build.py pb_basic_8k --avr "$avr" --core "$core" --blink-ms 1000 --out "$local\green"
py .\nlp_build.py basic_8k    --avr "$avr" --core "$core" --blink-ms 500  --out "$local\red"
py .\nlp_build.py pb_basic_8k --avr "$avr" --core "$core" --blink-ms 2000 --out "$local\yellow"
```

Για ISP, κάντε merge το HEX της κάθε παραλλαγής με τον αντίστοιχο ιδιωτικό bootloader. Για το ελεγχόμενο OTA με το CLI, χτίστε την επιθυμητή παραλλαγή στο προεπιλεγμένο `firmware/<profile>/` (παραλείψτε `--out`), φτιάξτε νέο σχέδιο και ολοκληρώστε τη μία ενημέρωση πριν αλλάξετε το profile στον δίσκο. Μην κάνετε commit τις τοπικές παραλλαγές πάνω από τα δύο στάνταρ HEX.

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
$ispPort = 'COM7'  # Παράδειγμα: COM του ξεχωριστού προγραμματιστή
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

7. Αποσυνδέστε ISP, επαναφέρετε D8/GND και τροφοδοσία. Περιμένετε join. Ορίστε αναγνωριστικά σε σταθερή σειρά με `NODE 1` κ.λπ. από τη **δική τους** σειριακή σύνδεση, εφόσον είναι ελεύθερα. Ελέγξτε `STATUS`, `FIRMWARE INFO` και `DISCOVER`. Ορίστε capabilities από συνδεδεμένο gateway, χρησιμοποιώντας τα ID που βρήκε το discovery:

```text
CONFIG 1 ADD GREEN GPIO_OUT D4
CONFIG 2 ADD RED GPIO_OUT D4
CONFIG 3 ADD YELLOW GPIO_OUT D4
DESCRIBE 2
GET 2 RED
SET 2 RED ON
```

Το SET είναι εγγραφή. Κάντε το μόνο με συνδεδεμένο ασφαλές φορτίο (π.χ. LED με αντίσταση). Δοκιμάστε έναν κόμβο κάθε φορά και στο τέλος επιβεβαιώστε ότι φαίνονται και οι τρεις.

## 5. OTA: ενημέρωση εφαρμογής πάνω στον δίαυλο

1. Κλείστε GUI και serial monitors. Κρατήστε σταθερή τροφοδοσία. Ο κόμβος με USB είναι ο **gateway**, όχι ο στόχος της ίδιας ενημέρωσης. Για να ενημερώσετε τον gateway, μετακινήστε το USB σε άλλον λειτουργικό κόμβο και κάντε νέο discovery.
2. Επιλέξτε τοπικά χτισμένο profile που ταιριάζει σε MCU, PHY και capabilities. Ο μετρητής είναι ο επόμενος επιτρεπτός βάσει των ιδιωτικών καταγραφών της εγκατάστασης. Δεν αντιγράφετε τον μετρητή ενός demo ή άλλου κόμβου.
3. Παράδειγμα για μια **νέα** εγκατάσταση, με στόχο 2, επιβεβαιωμένο πρώτο counter 1 και gateway στη COM5. Το `prepare` δεν γράφει flash. Ελέγξτε χειροκίνητα σχέδιο και hash πριν από την επόμενη εντολή.

```powershell
py .\nlp_agent.py --port COM5 discover
$plan = Join-Path $local 'node2_plan.json'
py .\nlp_agent.py --port COM5 prepare 2 basic_8k 1 --differential --out "$plan"
Get-Content -LiteralPath $plan
# Μόνο μετά τον έλεγχο και με το hash του τρέχοντος σχεδίου:
$approved = Read-Host 'Reviewed approval_sha256'
py .\nlp_agent.py --port COM5 deploy --plan "$plan" --approve $approved --key "$keyDir\nlp.key"
```

Για Full Fast χρησιμοποιήστε `--fast` αντί για `--differential`. Κριτήριο επιτυχίας: τελικό ACK, επανεμφάνιση ίδιου UID/capabilities και λειτουργική δοκιμή GET ή blink. Ένα αναβόσβημα D13 δεν είναι απόδειξη επιτυχίας. Αν χαθεί η σύνδεση, μη διακόψετε αμέσως την τροφοδοσία και μην αλλάξετε αυθαίρετα counter. Ελέγξτε την πραγματική κατάσταση και τις οδηγίες ανάκτησης. Σε περίπτωση αποτυχίας επανένταξης κρατήστε διαθέσιμο το ISP και τα ιδιωτικά αντίγραφα. Δεν υπάρχει A/B rollback.

## 6. Παραδείγματα και έλεγχοι

```powershell
py .\nlp_sketch.py .\examples\Blink\Blink.ino --profile basic_8k --pin 5 --avr "$avr" --core "$core"
py .\nlp_sketch.py .\examples\LCD_PCF8574\LCD_PCF8574.ino --profile basic_8k --pin 18 --pin 19 --library Wire --avr "$avr" --core "$core"
$env:PYTHONPATH = (Get-Location).Path
py -m unittest discover -s tests
py .\studio\test_console.py
```

Το παράδειγμα Blink χρησιμοποιεί D5 και δεν είναι ο scheduler D4 του τρικόμβου πειράματος. Κρατήστε D0/D1 για USB, D8 για NLP-BUS και D13 για status. Το hardware SPI μοιράζεται το D13 ως SCK και απενεργοποιεί IDENTIFY στην εφαρμογή του sketch· ο bootloader μπορεί ακόμη να το χρησιμοποιεί, άρα κρατήστε κάθε CS ανενεργό στο reset/OTA με εξωτερικό pull-up. Το Motor_PWM οδηγεί είσοδο εξωτερικού driver, ποτέ απευθείας μοτέρ.

