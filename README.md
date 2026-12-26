# From Prompt to Silicon | NLP-BUS 2.1.0

**Βασική έκδοση 2.1.0 για την επαληθευμένη εγκατάσταση τριών ATmega328P/PB στα 48 kbit/s NLP και 500 kbaud USB.** Η αρχική 2.1.0 ενσωματώνει κοινό χρόνο RTC, συμπαγή ουρά έως τριών πλαισίων, αποθήκευση εκκρεμούς peer απάντησης και αυτόματη συντήρηση για αναβαθμίσεις OTA. Οι μετρήσεις περιλαμβάνουν πραγματική συνεχόμενη δοκιμή 150 λεπτών. Η προαιρετική λειτουργία ψηφιακής καταγραφής είναι πειραματική και επαληθεύτηκε σε έναν PB. Δεν διεκδικείται καθολική παραγωγική σταθερότητα ή πιστοποίηση.

**AI talks to hardware**

**Δημιουργός: Georgios Kourtidis (Γεώργιος Κουρτίδης)**


### Συμπληρωματικές πραγματικές δοκιμές E19/E20 στην v28 (26/12/2026)

- Ε19: 16 matched ζεύγη SRAM, 32/32 μεταφορές ακριβείς, 24/24 ανταγωνιστικές CAS με έναν νικητή (9 host, 15 peer). Αρχική διπλή σειρά 8 ζεύγη, διακοπή στην 9η για μη αντιστοιχισμένη job απάντηση. Χωριστή επανάληψη με ταυτοποίηση και ήρεμο polling: 16/16 ζεύγη, 32/32 εργασίες. Ανάκτηση 4/4 αρχικών blocks ανά σειρά. Δεν αποδείχθηκε αιτία της αστοχίας ή επικάλυψη όλων των εργασιών.
- E20: 20/20 πραγματικά ζεύγη, 960 αιτήματα arms, 0 τελικές απώλειες. Στα 3 ζεύγη διαφορετικής απόφασης στα 52 kbit/s: 15/72 πρώτες αστοχίες TinyML, 4/72 κανόνας. Μικρό n, p=0,25· όχι τεκμηριωμένη γενική υπεροχή. 3/3 νέες ακριβείς ψηφιακές broadcast λήψεις μετά την επιστροφή στα 48 kbit/s.
- Η σειρά 151 δειγμάτων του 150λεπτου εμπλουτίστηκε με uptime/session aliases, raw counters, peer failures και GPIO για ανεξάρτητο επανυπολογισμό. Native C έλεγχος επιβεβαίωσε τον περιορισμό επαναχρησιμοποίησης nonce μετά από reset. Firmware/Stage0/1/μοντέλο αμετάβλητα.
- [Ανάλυση E19/E20](docs/NLP_BUS_Review_Validation_GR.md) · [Δημόσια δεδομένα](docs/NLP_BUS_Review_Validation_20261226.json) · [Τεχνική αναφορά](docs/NLP_BUS_Experimental_Report_20261225.pdf) · [Επιστημονική σύνθεση](docs/NLP_BUS_Research_Analysis_GR.pdf). Offline: `python tools/analyze_review_validation.py`, `python tools/verify_final_v28_data.py`.

### Τελικός πραγματικός έλεγχος v28 (26/12/2026)

150 λεπτά, 151/151 δείγματα: 23.652 host συναλλαγές (7.884 USB και 15.768 D8), 16.962 peer εργασίες, 280 ανακτημένες αστοχίες, μηδέν τελικές απώλειες και ανιχνευμένες επανεκκινήσεις. 124/124 read-only έλεγχοι τεσσάρων blocks SRAM (128 B), 453/453 RTC και 302/302 LCD, min watermark 286 B. Ίδια v28, ίδιο μοντέλο και έξι HEX στα 48 kbit/s / 500 kbaud. [Ανάλυση](docs/NLP_BUS_v28_Final_150min_GR.md) · [Δεδομένα](docs/NLP_BUS_v28_Final_150min_20261226.json).

### Επαληθευμένη σύγκριση TinyML και κανόνα E14 (26/12/2026)

Ίδιο firmware v28 και ίδιο εκπαιδευμένο μοντέλο. 32/32 αντιστοιχισμένα blocks, 768 πραγματικά αιτήματα. Πρώτες αστοχίες TinyML 3/384, κανόνας 0/384, τελικές απώλειες 0. Ίδια απόφαση στις 16/16 συγκρίσεις· δεν τεκμηριώνεται γενική υπεροχή του TinyML. Ο host εκπαιδεύει χωριστό shadow challenger μόνο στα αρχικά ζεύγη, με παγωμένο held-out έλεγχο, χωρίς εγκατάσταση. Stress 48 kbit/s: 8/8 πλήρη ζεύγη, 384 αιτήματα, 0 τελικές απώλειες και ίδια απόφαση και στα 8/8· δεν συγχωνεύεται με την κύρια δοκιμή. Επανέλεγχος: 255 host, 189 peer, 0 τελικές απώλειες, min watermark 286 B. [Ανάλυση E14](docs/NLP_BUS_E14_Analysis_GR.md) · [Δεδομένα](docs/NLP_BUS_E14_Validation_20261226.json) · [Σύγκριση πρωτοκόλλων](docs/PROTOCOL_COMPARISON_GR.md) · [Πίνακας σφαλμάτων](docs/FAULT_MATRIX_GR.md).

### Επαληθευμένες διορθώσεις εφαρμογής v28 (26/12/2026)

Οι τρεις φυσικοί κόμβοι λειτουργούν πλέον με την εσωτερική αναθεώρηση v28, χωρίς αλλαγή Stage 0/1· το trace HEX Node3 αμετάβλητο. 621/621 σελίδες OTA. Extended SRAM transaction identity, ακριβές replay τελευταίου CAS, έλεγχος peer body/operation/query και τοπική πολιτική issuer. 2/2 πραγματικά αποκρυφθέντα CAS ACK ανακτήθηκαν με μία μόνο εγγραφή, τροποποιημένο payload απορρίφθηκε. 8/8 αντιστοιχισμένες μεταφορές 32 B ανά τρόπο host-mediated/peer και 8/8 ίδιες TinyML προβλέψεις. Διάμεσο peer copy 563.371 ms πριν και 176.333 ms με ήπιο polling 100 ms· 8/8 πρώτες απόπειρες. 16/16 συγκρούσεις CAS με έναν νικητή και σωστά τελικά bytes, 4/4 blocks αποκατεστημένα σε κάθε run. Τελικός έλεγχος 100.9 s: 255/255 host, 189 peer, 1 ανακτήσεις, 0 τελικές απώλειες και 0 ανιχνευμένες επανεκκινήσεις, min watermark 286 B. 77 Python, 8 C, 6 HEX. [Ανάλυση v28](docs/NLP_BUS_Corrections_v28_GR.md) · [Δεδομένα](docs/NLP_BUS_E11_E13_Validation_20261226.json) · [Μοντέλο απειλών](docs/SECURITY_MODEL_GR.md). Το authenticated OTA δεν αυθεντικοποιεί όλο το runtime.

### Επαληθευμένες διορθώσεις εφαρμογής v27 (26/12/2026)

Οι τρεις φυσικοί κόμβοι ελέγχθηκαν προηγουμένως με την εσωτερική αναθεώρηση v27 στο ίδιο NLP-BUS 2.1.0, χωρίς αλλαγή Stage 0/1. Σε αντιστοιχισμένες πραγματικές δοκιμές Node3, η ελάχιστη αχρησιμοποίητη στοίβα αυξήθηκε από 202 σε 286 B (+84 B), με την ίδια στατική SRAM 1.631 B. Συντηρητική ανάλυση compiler/ISR: 235 → 156 B. Και οι δύο εκδόσεις ολοκλήρωσαν 72/72 echo, 4/4 πλήρη πακέτα 162 B, 4/4 raw λήψεις και 3/3 καταγραφές στο όριο 104 ακμών. Διορθώθηκε η αποκλειστική ιδιοκτησία buffer μεταξύ ISR και main. Σύντομος τελικός έλεγχος 99,5 s: 255/255 host, 191 peer, 4 ανακτήσεις, 0 τελικές απώλειες/ανιχνευμένες επανεκκινήσεις, RTC 6/6, 286 B min watermark. 65 Python, 8 C suites, 6 HEX. [Ανάλυση v27](docs/NLP_BUS_Corrections_v27_GR.md) · [Δεδομένα](docs/NLP_BUS_E09_Validation_20261226.json).

### Επαληθευμένες διορθώσεις εφαρμογής v26 (26/12/2026)

Οι τρεις φυσικοί κόμβοι ελέγχθηκαν προηγουμένως με v26, στο ίδιο NLP-BUS 2.1.0, χωρίς αλλαγή Stage 0/1. Επαληθεύτηκαν 621/621 σελίδες OTA. Ελεγχόμενη απόκρυψη απαντήσεων Node3: μηδενικές οριστικές απώλειες στους υγιείς κόμβους, επανένταξη στα 48 kbit/s. Κορεσμός: 1.834 προσφερόμενα αιτήματα, 1.635 απορρίψεις ουράς Node1, 5 λήξεις Node3 και επαναφορά και των τριών μετά τη λήξη άδειας. 3/3 ακριβείς νέες ψηφιακές καταγραφές μετά την ανάκτηση. Σύντομος έλεγχος 100,4 s: 258/258 host, 191 peer jobs, 5 ανακτήσεις πρώτης απόπειρας, 0 τελικές απώλειες ή ανιχνευμένες επανεκκινήσεις, min watermark 204 B, RTC έγκυρο σε όλα τα δείγματα. 65/65 Python tests, 8 native C suites, 6 αναπαραγώγιμα HEX. [Ανάλυση v26](docs/NLP_BUS_Corrections_v26_GR.md) · [Πραγματικά δεδομένα](docs/NLP_BUS_E07_E08_Validation_20261226.json).

### Επαληθευμένες διορθώσεις εφαρμογής v25 (26/12/2026)

Οι τρεις φυσικοί κόμβοι ελέγχθηκαν προηγουμένως με την εσωτερική αναθεώρηση εφαρμογής v25, στο ίδιο NLP-BUS 2.1.0 και χωρίς αλλαγή Stage 0/1. Επαληθεύτηκαν 621/621 σελίδες OTA, 4/4 peer αντιγραφές SRAM με operation ID, 4/4 απορρίψεις παρωχημένης CAS, 8/8 πλήρη αποκωδικοποιημένα πλαίσια, 3/3 πραγματικές λήψεις ακμών και 9/9 αντιστοιχισμένες τοπικές/peer προβλέψεις. Σύντομος επανέλεγχος 99 s: 258/258 host, 188/188 peer, 5 αρχικές αστοχίες ανακτημένες, 0 οριστικές, 6/6 έγκυρα RTC δείγματα. Τα 150λεπτα πειράματα ανήκουν στις προηγούμενες αναθεωρήσεις v23/v24. Δημοσιεύτηκαν 10.900 ανωνυμοποιημένα αιτήματα E1/E2R/E3/E4 και επαναϋπολογισμός συγκεντρωτικών αποτελεσμάτων. Βλ. [διορθώσεις και πραγματικές δοκιμές](docs/NLP_BUS_Corrections_v25_GR.md), [manifest έκδοσης](docs/NLP_BUS_Release_Manifest.json), [CSV δεδομένων](docs/NLP_BUS_Research_Trials_20261226.csv).

### Αναφορά δημιουργού και έργου

Σε κάθε χρήση, παρουσίαση, αναδημοσίευση ή παράγωγο έργο, να αναφέρετε σαφώς το όνομα του δημιουργού και τον σύνδεσμο του πρωτότυπου repository:

> Georgios Kourtidis – From Prompt to Silicon / NLP-BUS — https://github.com/DolceVii/From-Prompt-to-Silicon

Η άδεια MIT απαιτεί τη διατήρηση του copyright και του κειμένου της άδειας στα αντίγραφα ή ουσιώδη τμήματα του λογισμικού. Η εμφανής αναφορά στον δημιουργό και το αρχικό repository ζητείται ώστε να αναγνωρίζεται σωστά η προέλευση του έργου. Βλέπε [NOTICE.md](NOTICE.md) και [CITATION.cff](CITATION.cff).

[Λήψη πλήρους πακέτου Windows (ZIP)](install/NLP_BUS_2.1.0.zip?raw=true) · [Ελληνικό tutorial εγκατάστασης](docs/TUTORIAL_GR.md) · [Πρωτόκολλο](docs/BOOT_PROTOCOL_DRAFT_GR.md) · [Πραγματικές δοκιμές](docs/BOOT_BUILD_TEST_GR.md)

## Τι είναι το NLP-BUS;

Το Neural Language Protocol Bus (NLP-BUS) είναι πρωτόκολλο επικοινωνίας μικροελεγκτών σε κοινή γραμμή 3,3 V. Στην υλοποίηση με τρεις ATmega328P/PB οι κόμβοι αυτοπεριγράφουν τις υπηρεσίες τους, επικοινωνούν απευθείας, αναθέτουν εργασίες, χρησιμοποιούν TinyML για την εκτίμηση της αξιοπιστίας του διαύλου και αναβαθμίζονται μέσω της κοινής γραμμής. Ο AI adapter αναγνωρίζει τις διαθέσιμες υπηρεσίες και τις αντιστοιχίζει σε εντολές hardware.

Η έκδοση 2.1.0 υλοποιήθηκε και δοκιμάστηκε στο φυσικό πρωτότυπο: τρεις έξοδοι GPIO, αυτόνομο blink, δύο LCD 16×2 (παράλληλη και I²C), κοινή ώρα RTC, κατανεμημένες εργασίες, ανάκτηση επικοινωνίας και αναβάθμιση μέσω διαύλου. Τα αποτελέσματα των ολοκληρωμένων δοκιμών παρατίθενται παρακάτω.

## Αρχιτεκτονική

- ATmega328P / ATmega328PB, 16 MHz, 32 KiB Flash, 2 KiB SRAM.
- D8 (PB0/ICP1): κοινή γραμμή open-drain, χωρίς ενεργή οδήγηση HIGH, pull-up 3,3 V και κοινή γείωση. Έλεγχος σύγκρουσης, χρονισμός Timer1, CRC-16.
- USB-UART: κάθε συμβατός κόμβος με δικό του USB μπορεί να λειτουργήσει ως gateway.
- UID 11 bytes: namespace + 10 bytes εργοστασιακού serial στον 328PB, ή UID που εκχωρείται μία φορά στην EEPROM του 328P.
- Stage 0: μικρός προστατευμένος πυρήνας ανάκτησης (4.054 ή 4.084 bytes). D13 αναβοσβήνει κατά την αναμονή bootloader/αναβάθμισης.
- Stage 1 και application: ξεχωριστές αναβαθμίσιμες περιοχές Flash. Έλεγχος αυθεντικότητας Chaskey-12, προστασία εκδόσεων, επαλήθευση κάθε σελίδας και πλήρους εικόνας. Αρχικό ISP μία φορά, μετά USB ή NLP-BUS.
- D4 GPIO: ON/OFF, ανάγνωση στάθμης, αυτόνομο blink με μετρητή μεταβάσεων. LCD 16×2: παράλληλη HD44780 και I²C PCF8574, κείμενο και αυτόνομο ημερολόγιο.
- TinyML: εκπαιδευμένη λογιστική παλινδρόμηση με 568 πραγματικά πακέτα. Κάθε κόμβος εκτελεί inference (περίπου 9,3 μs) και δίνει συντηρητική σύσταση, την οποία ο host επαληθεύει με πραγματικά πακέτα. [Εξήγηση και δεδομένα](docs/TINYML_GR.md).
- Αυτόνομη συνεργασία: απευθείας ανάθεση TinyML σε άλλο chip, ticket, έως δύο επαναλήψεις, cache αποτελέσματος, timeout και μετρητές. [Οδηγός peer-to-peer](docs/PEER_GR.md).
- Κοινή ώρα από προαιρετικό DS3231 (Node1), UTC εσωτερικά, αυτόματη αναγνώριση της υπηρεσίας και τοπική ώρα Ελλάδας / θερμοκρασία στις δύο LCD. [RTC και συγχρονισμός](docs/RTC_GR.md).
- Συμπαγής ουρά έως τριών πλαισίων και cache εκκρεμούς peer απάντησης. Διαγνωστικοί μετρητές CRC, συγκρούσεων, overflow, απορρίψεων και αναμονής. Αυτόματη συντήρηση OTA με επαληθευμένα leases, χρονική λήξη και επαναφορά λειτουργιών. Δεν μεταβάλλεται ο προστατευμένος Stage 0. [OTA και διάγνωση](docs/MAINTENANCE_GR.md).
- Αυτοπεριγραφή κόμβων και AI tool adapter: αναγνώριση gateway/UID χωρίς χειροκίνητη αντιστοίχιση, ζωντανή περιγραφή MCU/μνήμης/ενεργών resources και σημασιολογική επιλογή στόχου. [Οδηγός agent](docs/AGENT_GR.md) · [AI tool schema](docs/AI_TOOLS.json).
- Κανονική γρήγορη συνεδρία: 500.000 baud USB και 48 kbit/s D8. Ο host ελέγχει τα πακέτα, ανακτά παροδικές απώλειες με retry και μειώνει ρυθμό αν ανιχνεύσει τελικές ή συστηματικές απώλειες και διατηρεί ασφαλή ανάκτηση 250.000 baud / 12 kbit/s. Αν σταματήσει ο host, όλοι επιστρέφουν στην ασφαλή επικοινωνία.

### Διάταξη μνήμης (byte addresses)

| Περιοχή | Διευθύνσεις | Χωρητικότητα |
|---|---|---:|
| Εφαρμογή | 0x0000–0x677F | 26.496 B |
| Metadata εφαρμογής | 0x6780–0x67FF | 128 B |
| Stage 1 | 0x6800–0x6F7F | 1.920 B |
| Metadata Stage 1 | 0x6F80–0x6FFF | 128 B |
| Stage 0 | 0x7000–0x7FFF | 4.096 B |

## Πειράματα και μετρήσεις (24–26/12/2026)

| Δοκιμή | Αποτέλεσμα |
|---|---|
| Εγκατάσταση Stage 0 | 3/3 κόμβοι |
| Stage 1 & application update | 6/9 διαδρομές gateway μέσω Node1 και Node3 |
| USB 250 kbaud | 30/30 |
| USB 500 kbaud | 500/500 στη διευρυμένη δοκιμή |
| D8 48 kbit/s | 200/200 στη διευρυμένη δοκιμή |
| D8 50 kbit/s | 40/40, στα 52 kbit/s άρχισαν απώλειες |
| Ταυτόχρονα USB 500 kbaud + D8 48 kbit/s | 900/900 σωστά πακέτα |
| GPIO / αυτόνομο blink | 3/3 κόμβοι, οπτική επιβεβαίωση |
| LCD / αυτόνομη ώρα | 2/2 οθόνες, οπτική επιβεβαίωση κειμένου και refresh ανά δευτερόλεπτο |
| TinyML inference | 21/21 ακριβείς αντιστοιχίες σε τρεις κόμβους, 149 κύκλοι τυπικά |
| Peer-to-peer | 91/91 λογικές εργασίες με 3 retries, 0 τελικές αποτυχίες, και τουλάχιστον 29 εργασίες χωρίς host |
| Αυτοπεριγραφή / AI adapter | 3/3 MCU, 12/12 resources, αυτόματη επιλογή I²C LCD και απόρριψη αμφίσημης εντολής |
| Αυτόματη επιλογή ρυθμού | 1 Mbaud / 56 kbit/s απέτυχαν, υποβάθμιση σε 500 kbaud / 48 kbit/s επιτυχής |
| Συνεχής δοκιμή alpha.7 (60 min) | 6.769/6.769 εργασίες peer, 139 επαναλήψεις, 0 τελικές απώλειες, 0 ανιχνευμένα reset |
| Δοκιμή host alpha.8 | 22/22 unit tests και επιτυχής δοκιμή ανάκτησης από κλείδωμα αρχείου Windows |
| Ελεγχόμενη σύγκριση 12/24/36/48 kbit/s | 480 πακέτα, 0 τελικές απώλειες· στα 48 kbit/s μόνο 1/120 πρώτη απώλεια |
| Συνεχής δοκιμή alpha.9 (150 min) | 16.885/16.885 εργασίες peer, 529 επαναλήψεις, 0 τελικές απώλειες, 0 ανιχνευμένα reset, σταθερά 48 kbit/s και 500 kbaud USB |

- Αυτονομία 600,11 s χωρίς σειριακή επικοινωνία host και με ενεργή τροφοδοσία: 1.101/1.101 εργασίες, 43 επαναλήψεις, 3 GPIO και 2 LCD συνέχισαν αυτόνομα.
- 309/309 γενικοί λειτουργικοί έλεγχοι (267 προβλέψεις TinyML, 21 GPIO, 6 LCD, 12 περιγραφές/έλεγχοι εντολών και 3 peer), 283/283 παράλληλες εργασίες.
- Ελεγχόμενη διακοπή σειριακής επικοινωνίας κατά την αναβάθμιση Stage 1 του Node3: μετά το ACK μιας σελίδας, διακοπή 5 s, ανάκτηση από Stage 0 και εγγραφή 15/15 σελίδων, FINISH/RUN, τρεις εφαρμογές ενεργές, χωρίς ISP. Δεν αφαιρέθηκε η τροφοδοσία.
- Πειραματικός ψηφιακός καταγραφέας Node3 (Timer1/ICP1, επιλεγόμενη λειτουργία capture): 7/7 πραγματικά πλαίσια, τέσσερα στα 12 kbit/s και τρία στα 48 kbit/s, πλήρης αποκωδικοποίηση και έγκυρο CRC. Οι κυματομορφές περιλαμβάνονται στην τεχνική αναφορά. Η λήψη είναι περιορισμένη χρονικά και δεν αποτελεί αναλογικό παλμογράφο.

- Έλεγχος μετά την πειραματική καταγραφή και την ανάκτηση Stage 1: 120 s, 9/9 δείγματα, 225/225 peer εργασίες, 6 επαναλήψεις, μηδέν τελικές απώλειες και ανιχνευμένα reset.

- Πραγματική φυσική αποσύνδεση του κοινού USB και ψυχρή εκκίνηση: 3/3 εφαρμογές αναγνωρίστηκαν με μηδενικούς μετρητές. Στον Node3, δεύτερη διακοπή μετά ACK της πρώτης σελίδας Stage 1: boot ανάκτησης, 15/15 σελίδες σε 3,82 s, FINISH/RUN χωρίς ISP. Τελικός έλεγχος 120 s: 227/227 peer, 8 επαναλήψεις, 0 τελικές απώλειες και 0 ανιχνευμένα reset. Δεν έγινε ανεξάρτητη μέτρηση τάσης ούτε διακοπή στο εσωτερικό της φυσικής εγγραφής σελίδας. Οι τρεις διαδρομές USB Node2 δεν επαληθεύτηκαν λόγω φυσικής μη πρόσβασης.

### Επαληθευμένες δοκιμές έκδοσης 2.1.0

| Δοκιμή | Αποτέλεσμα |
|---|---|
| Ενδιάμεση RTC λειτουργική δοκιμή | 260 αιτήματα, 16 ανακτημένες πρώτες αποτυχίες, 205/205 peer εργασίες, 1.332/1.332 αναγνώσεις RTC |
| Ενδιάμεση RTC συνεχής δοκιμή 107,5 min | 16.080 αιτήματα, 679 πρώτες αποτυχίες, 1 τελική απώλεια· η έκδοση δεν έγινε stable |
| Διπλή ουρά, 20 min | 3.111/3.111 αιτήματα, 30 πρώτες αποτυχίες ανακτημένες, 2.264/2.264 peer εργασίες, 312 αναμονές δεύτερης ουράς |
| Ενδιάμεση δοκιμή 11 min | 1.794/1.794 αιτήματα, 3 προσωρινές απορρίψεις απάντησης, 0 τελικές· διορθώθηκε η χωρητικότητα ουράς |
| Αυτόματη συντήρηση OTA από USB Node1 | Node2 38,36 s, Node3 38,39 s, gateway 6,19 s· 207/207 σελίδες ανά στόχο, ανάκτηση λειτουργιών |
| Τελική δοκιμή 150 min | 23.308/23.308 ολοκληρωμένα αιτήματα, 264 πρώτες αποτυχίες, 266 επαναλήψεις, 0 τελικές απώλειες |
| Κατανεμημένη εργασία | 17.033 ολοκληρωμένες, 0 αποτυχίες, 0 ανιχνευμένες επανεκκινήσεις |
| Πραγματικές μετρήσεις RTC | 143/144 συγχρονισμένες τριάδες, διάμεσος 4 ms, P95 12 ms |
| Περιθώριο stack | 449 / 449 / 228 bytes (watermark, Node1/2/3) |

Στην τελική δοκιμή το ποσοστό επιτυχίας πρώτης προσπάθειας ήταν 98,867%, και των ολοκληρωμένων αιτημάτων μετά από επαναλήψεις 100% για το συγκεκριμένο παράθυρο. Η cache συγκράτησε 0 έτοιμες απαντήσεις και η συμπαγής ουρά 2.482 μεταδόσεις (19 στην τρίτη λογική θέση) στις μετρημένες περιόδους. Οι διαγνωστικοί μετρητές φυσικού επιπέδου και οι περιορισμοί παρατίθενται στο report. Δεν ισχυριζόμαστε μηδενική πιθανότητα σφάλματος για κάθε τοπολογία.

[Αναλυτικά πειραματικά αποτελέσματα σταθερότητας](docs/STABILITY_GR.md). [Τεχνική αναφορά αρχιτεκτονικής, πρωτοκόλλου και πειραμάτων (PDF)](docs/NLP_BUS_Experimental_Report_20261225.pdf).

Τα αποτελέσματα αφορούν τη συγκεκριμένη καλωδίωση. Δεν αποτελούν εγγύηση για κάθε μήκος γραμμής, pull-up ή USB-UART.

Οδηγίες προαιρετικής λειτουργίας: [ψηφιακή καταγραφή D8](docs/TRACE_GR.md).

### Επαληθευμένη ενσωματωμένη αναθεώρηση 26/12/2026 (ίδιο NLP-BUS 2.1.0)

Η νέα πειραματική αναθεώρηση διατηρεί τη σχεδίαση και το ήδη εγκατεστημένο Stage 0/Stage 1. Οι εσωτερικές εκδόσεις εφαρμογής του δοκιμασμένου συστήματος είναι Node1/Node2 v23 (οριοθετημένη κοινή SRAM) και Node3 v24 (ψηφιακό καταγραφικό).

- Αυτόνομη απελευθέρωση I²C του RTC. Μετά από OTA Node1, καταγράφηκαν SDA LOW πριν, δύο παλμοί SCL και SDA/SCL HIGH μετά, έγκυρη πηγή RTC. Η προηγούμενη ανάκτηση χωρίς reset διατηρείται χωριστά.
- E4: 16/16 σκέλη, 3.200/3.200 αιτήματα και 466/466 peer εργασίες. Η παράλληλη peer κίνηση αύξησε τις αρχικές αστοχίες κατά 1 ποσοστιαία μονάδα, αλλά καμία τελική απώλεια.
- E5: 128 B με προσωρινή υποβάθμιση ποιότητας RTC, 52 kbit/s 80/80 στη μικρή σειρά, 56 kbit/s αποτυχία επαλήθευσης. Επαναφορά στα 48 kbit/s. Όχι απόδειξη απόλυτου φυσικού ορίου.
- Node3: 19/20 πλήρεις σύντομες καταγραφές ακμών με CRC/RTC token, 12/12 πλήρη αποκωδικοποιημένα πλαίσια (16–162 B) και 3/3 παλαιού τύπου raw-edge regression. Η ωμή καταγραφή μεγάλου πλαισίου δεν ισοδυναμεί με την αποκωδικοποιημένη συλλογή.
- Κοινή λογική SRAM: 128 B σε δύο ιδιοκτήτες (64 B/κόμβο), 27/27 έλεγχοι, 24/24 άμεσες peer αντιγραφές, 5/5 συγκρούσεις εκδοχής CAS με έναν νικητή. Node3 παρατηρητής, όχι ιδιοκτήτης. Η πρώτη μερική εκτέλεση διατηρείται, 20 jobs και απώλεια ACK, με μεταγενέστερη επιβεβαίωση ήδη ολοκληρωμένης εργασίας.
- Ιστορική ενσωματωμένη δοκιμή v23/v24: 150.5 λεπτά, 23.544 host, 16.974 peer, 348 αρχικές αστοχίες που ανακτήθηκαν, μηδέν καταγεγραμμένες τελικές απώλειες/reset, 504/504 έλεγχοι ακεραιότητας SRAM. Ρυθμός 500 kbaud USB/48 kbit/s D8. Οι έλεγχοι SRAM είναι read-only επαλήθευση εκδόσεων και SHA-256, όχι μακρά σειρά συνεχών εγγραφών.

Η κοινόχρηστη SRAM είναι byte-addressed λογικός χώρος ιδιοκτητών μέσω του D8, όχι ενιαία φυσική μνήμη. [Οδηγός peer και SRAM](docs/PEER_GR.md) · [Καταγραφικό](docs/TRACE_GR.md) · [Αναφορά με πραγματικούς παλμούς και κώδικα](docs/NLP_BUS_Experimental_Report_20261225.pdf).

### Επιπλέον φυσικές καταγραφές και επαλήθευση ανάκτησης (26/12/2026)

- 9 διαφορετικά επιβεβαιωμένα ψηφιακά payloads στα 48 kbit/s, 4 στα 52 kbit/s και επαλήθευση AAAA μετά την επιστροφή στα 48 kbit/s. Τα σχήματα 22–43 της [τεχνικής αναφοράς](docs/NLP_BUS_Experimental_Report_20261225.pdf) περιλαμβάνουν πλήρεις ακμές, μεγέθυνση payload, αποσπάσματα χωρίς επιβεβαίωση CRC, σύγκριση ταχυτήτων και μετρημένη διαδικασία ανάκτησης.
- 47/47 ολοκληρωμένες δοκιμές echo και πλήρεις αποκωδικοποιημένες απαντήσεις στα 48 kbit/s. Μία επιπλέον δοκιμή δεν εκτελέστηκε επειδή δεν οπλίστηκε το καταγραφικό. Στα 52 kbit/s μία συναλλαγή 48 B απέτυχε και στις δύο προσπάθειες (257,067/260,832 ms, καμία απάντηση στην καταγραφή). Διακοπή, επιστροφή στα 48 kbit/s και επιτυχία στο ίδιο payload σε 34,839 ms, πλήρες πλαίσιο 64 B και CRC OK. Επιβεβαιώθηκε η κανονική λειτουργία των τριών κόμβων.
- Δύο αυτόματες αποδεσμεύσεις I²C κατά την ιστορική δοκιμή v23/v24 (8 παλμοί SCL έκαστη, μετρημένοι από firmware), επιπλέον της αποδέσμευσης εκκίνησης (2 παλμοί). Δεν πρόκειται για καταγραφή αναλογικής κυματομορφής SCL. Ο Node3 καταγράφει τη D8.
- Μετρημένη συνεργασία v23/v24: Node1 3.844, Node2 7.982, Node3 5.148 κατανεμημένες εκτελέσεις. 24/24 απευθείας αντιγραφές, 5/5 αγώνες CAS, 504/504 έλεγχοι ακεραιότητας της λογικής SRAM των 128 B. Ενημερωμένη σύγκριση PJON, Firmata, Jacdac, Grace και TeenyLIME στην αναφορά.
- [Πραγματικά ticks, αποκωδικοποιημένα payloads και μετρήσεις ανάκτησης (JSON)](docs/NLP_BUS_Waveforms_Recovery_20261226.json). Χωρίς ιδιωτικά UID.

### Επιστημονική τεχνική σύνθεση και αναπαραγωγή μετρήσεων

- [Αναλυτική επιστημονική τεχνική τεκμηρίωση PDF (ελληνικά)](docs/NLP_BUS_Research_Analysis_GR.pdf) και [επεξεργάσιμο κείμενο](docs/NLP_BUS_Research_Analysis_GR.md). Η [εκτενής τεχνική αναφορά](docs/NLP_BUS_Experimental_Report_20261225.pdf) διατηρεί τα πλήρη διαγράμματα, τις καταγραφές και τη δομή της. Πρόκειται για τεχνική τεκμηρίωση του έργου, όχι άρθρο που υποβλήθηκε ή έγινε αποδεκτό σε περιοδικό.
- [Ευρετήριο και αριθμητικά αποτελέσματα E1-E5, OTA, SRAM, TinyML και συγκρίσεων](docs/NLP_BUS_Research_Results_20261226.json). [Ακμές, αποτυχημένες λήψεις και πραγματική επανάληψη](docs/NLP_BUS_Waveforms_Recovery_20261226.json). [Πρωτότυπο διάγραμμα RTC (ταυτόσημο σε αναφορά και ανάλυση)](docs/NLP_BUS_RTC_Suppression_20261225.png). Τα 130 πραγματικά κοινά γεγονότα και οι καταστάσεις των Node2/3 περιέχονται στο JSON. Τα πειράματα διατηρούνται ανά έκδοση και συνθήκη. Δεν δημοσιεύονται ιδιωτικά UID, κλειδιά ή άγνωστα ακατέργαστα frames.
- Επαλήθευση δεδομένων χωρίς υλικό, COM ή πρόσθετες εξαρτήσεις: `python tools/verify_research_data.py`. Επανακωδικοποιεί τις πραγματικές λήψεις από ticks, ελέγχει CRC και SHA-256 ωφέλιμων bytes, επαναλήψεις και συγκεντρωτικούς μετρητές. Οι αρχικοί 50 έλεγχοι Python πέρασαν: `python -m unittest discover -s tests -q`.
- Προαιρετική αναπαραγωγή PDF σε υπολογιστή που διαθέτει ReportLab και PyMuPDF (Times New Roman στα Windows ή Liberation Serif όπου υπάρχει): `python tools/render_research_analysis.py`. Δεν αλλάζει firmware ή ρυθμίσεις διαύλου. Τα scripts και τα δεδομένα αποτελούν χωριστή ερευνητική τεκμηρίωση από το runtime.

## Φωτογραφίες του πρωτοτύπου

![Δύο οθόνες LCD στο φυσικό πρωτότυπο NLP-BUS](docs/media/v08-dual-lcd-live.jpg)
![Πειραματική εμφάνιση δεδομένων υπολογιστή σε LCD](docs/media/v08-pc-stats-live.jpg)
![Σύγχρονη ένδειξη ώρας και θερμοκρασίας στις δύο LCD του πρωτοτύπου NLP-BUS (26/12/2026)](docs/media/rtc-dual-lcd-live-20261226.jpg)

## Γρήγορη εκκίνηση

1. Κατέβασε και αποσυμπίεσε το ZIP σε έναν φάκελο.
2. Διάβασε το [tutorial](docs/TUTORIAL_GR.md) πριν συνδέσεις τροφοδοσίες ή ISP. Εκτέλεσε `SETUP_WINDOWS.cmd` για τους ελέγχους εξαρτήσεων.
3. Δημιούργησε ιδιωτικό Stage 0 ανά chip με `tools/provision.py` και επαλήθευσε backup πριν εγκαταστήσεις. Το δημόσιο πακέτο δεν περιέχει κλειδιά ή προσωπικά backup.
4. Εκτέλεσε discovery, φόρτωσε Stage 1 και εφαρμογή και ενεργοποίησε τον ελεγκτή προσαρμοστικής ταχύτητας.

Για έλεγχο LED και LCD, δες τον [οδηγό hardware](docs/HARDWARE_GR.md).

## Φάκελοι

- `src/`: νέος πηγαίος κώδικας AVR και πρωτόκολλο.
- `firmware/`: κοινά HEX των εφαρμογών και Stage 1, χωρίς μυστικά.
- `tools/`: provisioning, updater, δοκιμές ταχύτητας και adaptive link.
- `tests/`: δοκιμές host και AVR simulator.
- `ml/`: πραγματικά δεδομένα εκπαίδευσης και μοντέλο TinyML.
- `docs/`: ελληνική τεκμηρίωση, βιβλιογραφία, μετρήσεις, φωτογραφίες.
- `install/`: πλήρες λειτουργικό πακέτο λογισμικού.

## Βιβλιογραφία

1. Microchip/Atmel, [ATmega328P Datasheet, Boot Loader Support](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf#page=229).
2. Microchip, [ATmega328PB Datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/40001906C.pdf), και [Unique device serial number](https://onlinedocs.microchip.com/oxy/GUID-CBDC1838-0100-4F26-A45A-134958193C3B-en-US-4/GUID-6D4BB10B-985D-4E72-B3CE-B759DD89B4FA.html).
3. Microchip, [AVR109: Self Programming](https://ww1.microchip.com/downloads/en/Appnotes/doc1644.pdf).
4. ISO/IEC, [29192-6:2019 Lightweight cryptography — Message authentication codes](https://www.iso.org/standard/71116.html).
5. MCUboot, [Design documentation](https://docs.mcuboot.com/design) και [serial recovery](https://docs.mcuboot.com/serial_recovery.html), ως σχεδιαστική αναφορά, όχι ως εξάρτηση.
6. Microchip, [CAN fundamentals](https://developerhelp.microchip.com/xwiki/bin/view/applications/can/overview/fundamentals/) και [LIN responder overview](https://onlinedocs.microchip.com/oxy/GUID-B7666D4F-36FA-49F5-A6B9-6E459341A91F-en-US-2/index.html?contextId=LIN-RESPONDER-GETTING-STARTED), ως αναφορές για κοινό μέσο και ανάκτηση επικοινωνίας.
7. WCH, [CH340 USB-UART](https://www.wch.cn/products/CH340.html).
8. FTDI, [FT232R USB-UART Datasheet](https://www.ftdichip.com/Support/Documents/DataSheets/ICs/DS_FT232R_V212.pdf) · [Virtual COM Port (VCP) drivers](https://ftdichip.com/drivers/vcp-drivers/).


9. Hitachi, [HD44780U (LCD-II) datasheet](https://cdn.sparkfun.com/assets/9/5/f/7/b/HD44780.pdf), τεκμηρίωση του κατασκευαστή.
10. Texas Instruments, [PCF8574 I²C I/O expander datasheet](https://www.ti.com/lit/ds/symlink/pcf8574.pdf).
11. NXP, [UM10204 I²C-bus specification and user manual](https://www.nxp.com/docs/en/user-guide/UM10204.pdf).
12. N. Mouha et al., [Chaskey: An Efficient MAC Algorithm for 32-bit Microcontrollers](https://lirias.kuleuven.be/71599), 2014· N. Mouha, [Chaskey-12, status update](https://eprint.iacr.org/2015/1182.pdf), 2015.
13. NIST, [FIPS 197 AES](https://csrc.nist.gov/pubs/fips/197/final), [SP 800-38B CMAC](https://csrc.nist.gov/pubs/sp/800/38/b/upd1/final), για τη σύγκριση και τις δοκιμές AES-CMAC.
14. CRC RevEng, [Catalogue of CRC algorithms: CRC-16/IBM-3740 (CCITT-FALSE)](https://reveng.sourceforge.io/crc-catalogue/16.htm), παράμετροι CRC-16.
15. D. R. Cox, [The Regression Analysis of Binary Sequences](https://doi.org/10.1111/j.2517-6161.1958.tb00292.x), 1958, στατιστική αναφορά για το μοντέλο πρόβλεψης.

### Εξαρτήσεις και εργαλεία

16. [GNU AVR-GCC](https://gcc.gnu.org/) και [AVR-LibC 2.0.0](https://github.com/avrdudes/avr-libc/tree/avr-libc-2_0_0-release), μεταγλώττιση και runtime AVR.
17. [AVRDUDE](https://github.com/avrdudes/avrdude) και [Arduino as ISP](https://docs.arduino.cc/built-in-examples/arduino-isp/ArduinoISP), αρχική εγκατάσταση.
18. [Python](https://docs.python.org/3/) και C. Liechti, [pySerial](https://github.com/pyserial/pyserial), επικοινωνία και εργαλεία host.
19. Microchip, [MPLAB X Simulator](https://developerhelp.microchip.com/xwiki/bin/view/software-tools/ides/x/debugging/simulator/), εξομοίωση AVR.

Οι άδειες των βιβλιοθηκών και των εργαλείων διατηρούνται. Βλέπε [NOTICE.md](NOTICE.md).

### Συναφείς εργασίες (αναφορές σύγκρισης, όχι εξαρτήσεις)

20. T. Ball et al., [Jacdac: Service-Based Prototyping of Embedded Systems](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/), PLDI 2024.
21. [PJON](https://github.com/gioblu/PJON), λογισμικό multi-master single-wire δικτύων.
22. [Firmata protocol](https://github.com/firmata/protocol), επικοινωνία host–MCU και αναγνώριση δυνατοτήτων.
23. W3C, [Web of Things Thing Description 1.1](https://www.w3.org/TR/wot-thing-description/), περιγραφή συσκευών.
24. H. Ren, D. Anicic, T. A. Runkler, [TinyOL: TinyML with Online-Learning on Microcontrollers](https://arxiv.org/abs/2103.08295), 2021.
25. [TDMiL: Tiny Distributed Machine Learning for Microcontroller-Based Interconnected Devices](https://ieeexplore.ieee.org/document/10745482/), και [Decentralized Distributed Sequential Neural Networks Inference on Low-Power Microcontrollers](https://www.mdpi.com/1424-8220/25/15/4595).
26. [Grace: Low-cost time-synchronized GPIO tracing for IoT testbeds](https://research.chalmers.se/en/publication/535417), αναφορά σχετικά με την καταγραφή σημάτων.

Περισσότερα: [Έρευνα bootloader και πρωτοκόλλων](docs/BOOTLOADER_RESEARCH_GR.md).

27. Microchip, [Timer1 Input Capture Interrupt](https://onlinedocs.microchip.com/oxy/GUID-93DE33AC-A8E1-4DD9-BDA3-C76C7CB80969-en-US-2/GUID-02F9F4F0-0467-4D39-8374-F896EB1E6C87.html), [ATmega328PB Using the Input Capture Unit](https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-A55E12E2-5F05-4C0F-A588-BF0347326DEE.html).
28. [sigrok-pico](https://github.com/pico-coder/sigrok-pico), συναφές έργο λογικής καταγραφής.
29. [ReportLab](https://www.reportlab.com/docs/reportlab-userguide.pdf), [PyMuPDF](https://pymupdf.readthedocs.io/), εργαλεία παραγωγής και ελέγχου PDF.

30. Analog Devices, [DS3231 Datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf).
31. M. Maróti et al., [The Flooding Time Synchronization Protocol](https://graphics.stanford.edu/courses/cs321/Private/Readings/Maroti_M_11_3_2004_The_Floodi.pdf), SenSys 2004.
32. J. Elson et al., [Fine-Grained Network Time Synchronization using Reference Broadcasts](https://www.usenix.org/conference/osdi-02/fine-grained-network-time-synchronization-using-reference-broadcasts), OSDI 2002.
33. AUTOSAR, [Time Synchronization over CAN](https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SWS_TimeSyncOverCAN.pdf), R21-11.
34. M. Gergeleit, H. Streich, [Distributed High-Resolution Real-Time Clock using CAN](https://can-cia.org/fileadmin/cia/documents/proceedings/1994_gergeleit.pdf), 1994.
35. K. Srinivasan et al., [The β-factor](https://sing.stanford.edu/site/assets/publications/sensys08srinivasan.pdf), SenSys 2008.
36. J. Wen et al., [Link Quality Estimation Model](https://www.rn.inf.tu-dresden.de/uploads/Publikationen/ICC2014final.pdf), ICC 2014.
37. [P²IT: Predicting Packet Interarrival Time](https://tns.thss.tsinghua.edu.cn/sun/publications/2013.15.pdf), IEEE MASS 2013.
38. J. Gama et al., [On evaluating stream learning algorithms](https://doi.org/10.1007/s10994-012-5320-9), 2013.
39. [Matplotlib](https://matplotlib.org/stable/), διαγράμματα, και [Microsoft C/C++ Build Tools](https://learn.microsoft.com/en-us/cpp/build/building-on-the-command-line?view=msvc-170), τοπικοί έλεγχοι C.

## Άδεια

MIT, Copyright © 2026 Georgios Kourtidis (From Prompt to Silicon / NLP-BUS). Βλέπε [LICENSE](LICENSE).
