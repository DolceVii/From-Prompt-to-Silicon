# From Prompt to Silicon: Single-Wire AI Control for ATmega

**AI talks to hardware.** An early-stage, single-wire protocol for AI-to-chip communication on ATmega328P and ATmega328PB.

> **Start here:** [Try the demo, no board required](docs/QUICKSTART_EN.md) · [Δοκιμή στα ελληνικά](#δοκιμή-χωρίς-πλακέτα) · [Download v0.6 preview](https://github.com/DolceVii/From-Prompt-to-Silicon/releases/tag/v0.6.0)

**The project is about how AI communicates with hardware, not about blinking LEDs.** Each node describes the capabilities it exposes so that an AI assistant can turn a prompt into a live command or deploy firmware for autonomous operation. With the right driver or sketch, a node could display data on an LCD, report temperature or GPS data, or track motion with a gyroscope. The assistant runs on the PC; the ATmegas execute commands or their local firmware. We chose the modest 8-bit ATmega as a starting point to test the communication idea on simple hardware. ESP32, Raspberry Pi, and Jetson are possible next platforms, not validated targets in v0.6.

`AI assistant on PC` → `USB gateway` → `one D8 data line + common GND` → `ATmega nodes`

Το **From Prompt to Silicon** είναι ένα πρώιμο πρωτότυπο που χρησιμοποιεί το πρωτόκολλο **NLP-BUS v0.6 (Neural Language Protocol Bus)** για επικοινωνία ανάμεσα σε βοηθούς AI και μικροελεγκτές. Ένας βοηθός στον υπολογιστή ανακαλύπτει τι προσφέρει κάθε κόμβος (π.χ. LED, PWM ή ADC) και μεταφράζει μια οδηγία σε εντολές προς το chip, μέσω ενός USB gateway. Ο ATmega εκτελεί τις εντολές ή το firmware του· **δεν τρέχει μοντέλο AI**.

Στον πάγκο, αφού δηλώθηκαν τα τρία LED με `CONFIG`, ο χειριστής ζήτησε από το Dot: **«Πράσινο κάθε 1 s, κόκκινο κάθε 0,5 s, κίτρινο κάθε 2 s.»** Δεν έγραψε κώδικα. Η δοκιμή έγινε πρώτα live και στη συνέχεια με αυτόνομο firmware που συνέχισε στους κόμβους χωρίς να χρειάζεται το Dot ή ο υπολογιστής. Χρησιμοποιήθηκαν τρεις κόμβοι, ένα καλώδιο σήματος D8, κοινή γείωση και PHY 8 kbit/s.

[Τεχνική προδιαγραφή πρωτοκόλλου (PDF)](docs/NLP_BUS_v06_Protocol_Reference_GR.pdf) · [Ελληνικό εγχειρίδιο (PDF)](docs/NLP_BUS_v06_Manual_GR.pdf) · [Πλήρης οδηγός Windows, ISP και OTA](docs/BUILD_GR.md) · [Μετρήσεις και όρια](docs/BENCH_GR.md)

## Δοκιμή χωρίς πλακέτα

Σε Windows με Python 3 και Tcl/Tk, ανοίξτε PowerShell στη ρίζα του φακέλου:

```powershell
py -m pip install -r requirements.txt
.\studio\Start_Demo.cmd
```

Το **Control Studio** δείχνει κόμβους, δυνατότητες και τελευταίες αναγνώσεις. Υποστηρίζει DISCOVER, GET, SET για συμβατές εξόδους, IDENTIFY και καταγραφή CSV. Για πραγματικό πάγκο ανοίξτε το `studio\Start_Control_Studio.cmd`, διαλέξτε τη σωστή COM και συνδεθείτε. Οι εγγραφές είναι απενεργοποιημένες μέχρι να τις επιτρέψετε. Το Studio δεν εγκαθιστά firmware.

![AI talks to hardware: τρεις φωτογραφίες του πραγματικού πάγκου και ενδεικτικές χρήσεις για LCD, θερμοκρασία, GPS και κίνηση](docs/media/ai-talks-to-hardware.jpg)

*Οι φωτογραφίες δείχνουν τη δοκιμή με τα LED. Το καρτελάκι παρουσιάζει χρήσεις του ίδιου διαύλου πέρα από αυτή τη δοκιμή.*

## Πέρα από τα LED

Το LED είναι η μικρότερη δυνατή επίδειξη. Η ιδέα είναι να ζητάς από το AI **«διάβασε τη θερμοκρασία», «δείξε την στην LCD» ή «πες μου πότε αλλάζει προσανατολισμό»**, και η εντολή να φτάνει στον κατάλληλο κόμβο μέσω του ίδιου NLP-BUS. Οι δυνατότητες που βλέπει το AI εξαρτώνται από το firmware κάθε κόμβου.

| Χρήση | Τι υπάρχει σήμερα |
| --- | --- |
| Θερμοκρασία | Drivers DS18B20 και TMP102, στα αντίστοιχα profiles |
| LCD | Παράδειγμα sketch για LCD με PCF8574 μέσω I²C |
| GPS | Παράδειγμα λήψης δεδομένων NMEA μέσω SoftwareSerial |
| Γυροσκόπιο / κίνηση | Πιθανή επέκταση. Χρειάζεται δικό του driver ή sketch και δοκιμή |

Τα παραδείγματα LCD και GPS δείχνουν την ενσωμάτωση περιφερειακών. Για να εμφανιστεί μια δική τους λειτουργία ως εντολή του διαύλου, το firmware πρέπει να την εκθέσει αντίστοιχα. [Παραδείγματα](examples/README.md)

## Γιατί ξεκινήσαμε με ATmega

Διαλέξαμε επίτηδες τους **ATmega328P / ATmega328PB**: ένας απλός 8-bit μικροελεγκτής μάς επέτρεψε να δοκιμάσουμε πρώτα την επικοινωνία, χωρίς μοντέλο AI πάνω στο chip και χωρίς να εξαρτόμαστε από ασύρματο δίκτυο. Το AI έμενε στον υπολογιστή και οι κόμβοι εκτελούσαν τις εντολές ή το τοπικό firmware.

Τι θα μπορούσαμε να δοκιμάσουμε με ισχυρότερο υλικό;

| Πλατφόρμα | Πιθανή χρήση |
| --- | --- |
| ESP32 | Γέφυρα Wi‑Fi προς κόμβους του διαύλου |
| Raspberry Pi | Τοπικός κόμβος ελέγχου, καταγραφή δεδομένων και ενσωμάτωση με εφαρμογές Linux |
| Jetson | Επεξεργασία εικόνας ή τοπική εκτέλεση μοντέλου, με εντολές προς τους κόμβους βάσει όσων ανιχνεύει |

Αυτές είναι κατευθύνσεις για επόμενες δοκιμές. Η **v0.6 έχει δοκιμαστεί στον τρικόμβο πάγκο με ATmega**, όχι σε ESP32, Raspberry Pi ή Jetson.

## Δύο τρόποι ελέγχου από το Dot

- **Live:** Το Dot χρησιμοποιεί το συνδεδεμένο PC και τη σειριακή θύρα του gateway για να διαβάσει ή να αλλάξει εξόδους. Αν ο χρονισμός εκτελείται από το PC, σταματά όταν σταματήσει η διαδικασία που στέλνει τις εντολές.
- **Αυτόνομο firmware:** Το Dot μπορεί να κάνει build και να περάσει την εφαρμογή μέσω του εργαλείου OTA ή μέσω ISP όταν χρειάζεται bootloader. Μετά το flash, ο κώδικας εκτελείται πάνω στον AVR. Δεν χρειάζεται να μένει ανοιχτό το Dot ή το PC, αλλά ο κόμβος χρειάζεται τροφοδοσία. Δεν απαιτείται Dot για χειροκίνητη χρήση των εργαλείων.

Στον πάγκο δοκιμάστηκαν και οι δύο τρόποι: πράσινο κάθε 1 s, κόκκινο κάθε 0,5 s και κίτρινο κάθε 2 s. Αυτά είναι διαστήματα μεταξύ αλλαγών κατάστασης, όχι πλήρεις περίοδοι. Με ενεργό αυτόνομο blink, ένα χειροκίνητο SET ισχύει μέχρι την επόμενη αλλαγή του firmware.

## Πραγματικός πάγκος

**USB / 115200 baud** προς έναν κόμβο-gateway. **D8 / 8 kbit/s** μεταξύ των κόμβων, με εξωτερικό pull-up στα 3,3 V στο δοκιμασμένο κύκλωμα και κοινό GND. Όλοι οι κόμβοι και οι bootloaders χρησιμοποιούν το ίδιο PHY. Ξεκινήστε με κοντά καλώδια και ελέγξτε τα λογικά επίπεδα για τις δικές σας πλακέτες.

```powershell
py .\nlp_agent.py --port COM5 discover
py .\nlp_client.py --port COM5 --seconds 5 raw GET 2 RED
```

Το `COM5`, το `2` και το `RED` είναι παραδείγματα· χρησιμοποιήστε τα δικά σας στοιχεία discovery.

## Τι έχει δοκιμαστεί

| Στον πάγκο τριών κόμβων | Αποτέλεσμα |
| --- | --- |
| Ανάγνωση GPIO στα 8 kbit/s | 200/200 επιτυχείς απομακρυσμένες αναγνώσεις |
| Πλήρες Fast OTA, 157 σελίδες | 3′14″ μέχρι ACK, 4′45″ μέχρι επιβεβαιωμένη επανένταξη |
| Differential OTA, μία αλλαγμένη σελίδα | 59″ μέχρι ACK, 2′30″ μέχρι επιβεβαιωμένη επανένταξη |
| 16 kbit/s | Δεν ολοκληρώθηκε καθαρό discovery σε τρεις σαρώσεις |

Οι χρόνοι αφορούν τη συγκεκριμένη διάταξη και δεν είναι υποσχέσεις για άλλο δίκτυο. [Συνθήκες και περιορισμοί των μετρήσεων](docs/BENCH_GR.md).

## Περιεχόμενα

| Φάκελος ή αρχείο | Τι περιλαμβάνει |
| --- | --- |
| `bootloader/` | Πηγαίος κώδικας και build script για 328P / 328PB |
| `NLP_BUS_v041/` | Πηγαίος κώδικας εφαρμογής v0.6. Το όνομα φακέλου είναι ιστορικό. |
| `firmware/` | Έτοιμο application-only HEX και manifest για κάθε MCU στα 8 kbit/s, χωρίς blink από προεπιλογή |
| `studio/` | Control Studio, συντομεύσεις Windows και δοκιμή demo |
| `examples/` | Blink, GPS, LCD μέσω I²C, hardware/software SPI, PWM με εξωτερικό driver |
| `nlp_*.py` | Μεταγλώττιση, δημιουργία τοπικού κλειδιού, CLI, επικύρωση και OTA |
| `docs/` | Εγχειρίδιο, πλήρης οδηγός build, συνδεσμολογία και αποτελέσματα |

## Πριν από το πρώτο flash

Για **νέα εγκατάσταση**, δημιουργήστε το δικό σας κλειδί έξω από το αποθετήριο. Για **υπάρχουσα εγκατάσταση**, χρησιμοποιήστε το υπάρχον κλειδί. Δεν διανέμονται `nlp.key`, `key.h`, EEPROM/Flash dumps, bootloader HEX ή combined HEX. Το ιδιωτικό bootloader HEX χτίζεται τοπικά, με το κλειδί της εγκατάστασης. Δείτε τον [οδηγό build](docs/BUILD_GR.md).

Το OTA εδώ ενημερώνει την **εφαρμογή**, όχι τον bootloader. Χρειάζεται διαφορετικός κόμβος ως USB gateway. Δεν υπάρχει A/B rollback. Τα 16 kbit/s δεν επιβεβαιώθηκαν με τους τρεις κόμβους· η έκδοση αναφοράς είναι στα 8 kbit/s.

**Κατάσταση:** Πειραματική προεπισκόπηση. Δεν είναι πρόταση για παραγωγή ή για έλεγχο κρίσιμου εξοπλισμού.

## Try it on your bench

Reproduced the demo or added a peripheral? [Share your results](https://github.com/DolceVii/From-Prompt-to-Silicon/issues/new). The most useful report includes the MCU, node count, link speed, approximate cable length, and what did or didn't work. Please keep keys and EEPROM/flash dumps private.

## Άδεια

[MIT](LICENSE)
