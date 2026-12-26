# From Prompt to Silicon | NLP-BUS 2.1.0

**AI talks to hardware — Neural Language Protocol Bus**

**Δημιουργός: Georgios Kourtidis (Γεώργιος Κουρτίδης)**

## Τρέχουσα έκδοση

**NLP-BUS 2.1.0 / εφαρμογή v28, με διορθωμένο offline verifier (26/12/2026).** Μία τρέχουσα έκδοση εγκατάστασης: τα έξι δημόσια HEX, το firmware και το μοντέλο TinyML παραμένουν αμετάβλητα. Διορθώθηκε η υπερχείλιση των 16-bit μετρητών peer και LCD στον offline verifier. 85/85 Python tests, συμπεριλαμβανομένων τεσσάρων νέων ελέγχων. Οι πραγματικές μετρήσεις v28 δεν αλλάζουν.

**[Λήψη πλήρους τρέχοντος πακέτου Windows (ZIP)](install/NLP_BUS_2.1.0.zip?raw=true)** · [Οδηγός εγκατάστασης](docs/TUTORIAL_GR.md) · [Manifest έκδοσης](docs/NLP_BUS_Release_Manifest.json)

Το GitHub διαθέτει μόνο τις τρέχουσες εικόνες εγκατάστασης. Οι παλαιότερες αναθεωρήσεις και μετρήσεις διατηρούνται για επιστημονική αναπαραγωγιμότητα στο [ιστορικό αλλαγών](CHANGELOG.md) και στην [τεκμηρίωση](docs/README.md), όχι ως εναλλακτικές εκδόσεις firmware.

## Τι είναι το NLP-BUS

Το NLP-BUS είναι πρωτόκολλο και αρχιτεκτονική επικοινωνίας μικροελεγκτών σε κοινή γραμμή 3,3 V. Οι τρεις ATmega328P/PB αυτοπεριγράφουν τις υπηρεσίες τους, εκτελούν αυτόνομα εργασίες, ανταλλάσσουν δεδομένα σε λογικά κοινή SRAM, αξιοποιούν TinyML για εκτίμηση αξιοπιστίας, συγχρονίζονται μέσω RTC και αναβαθμίζονται μέσω του ίδιου διαύλου. Ο προσαρμογέας AI αντιστοιχίζει εντολές σε πραγματικές δυνατότητες hardware.

## Γρήγορη εκκίνηση

1. Κατέβασε και αποσυμπίεσε το τρέχον ZIP σε έναν φάκελο.
2. Διάβασε το [tutorial](docs/TUTORIAL_GR.md) και τον [οδηγό hardware](docs/HARDWARE_GR.md) πριν συνδέσεις τροφοδοσίες ή ISP. Εκτέλεσε SETUP_WINDOWS.cmd για τους ελέγχους εξαρτήσεων.
3. **Μόνο για νέο, μη προετοιμασμένο chip:** δημιούργησε ιδιωτικό Stage 0 ανά chip με tools/provision.py και επαλήθευσε backup πριν εγκαταστήσεις. Το δημόσιο ZIP δεν περιέχει ιδιωτικά κλειδιά, UID ή αντίγραφα EEPROM.
4. Για ήδη προετοιμασμένους κόμβους, κάνε discovery, φόρτωσε το κατάλληλο Stage 1/firmware εφόσον απαιτείται και ενεργοποίησε τον ελεγκτή προσαρμοστικής ταχύτητας (RUN_ADAPTIVE.cmd). Μην επανεγκαθιστάς Stage 0 χωρίς ανάγκη.

## Αρχιτεκτονική

- ATmega328P / ATmega328PB, 16 MHz, 32 KiB Flash, 2 KiB SRAM.
- D8 (PB0/ICP1): κοινή γραμμή open-drain, χωρίς ενεργή οδήγηση HIGH, pull-up 3,3 V και κοινή γείωση. Έλεγχος σύγκρουσης, χρονισμός Timer1, CRC-16.
- USB-UART: κάθε συμβατός κόμβος με δικό του USB μπορεί να λειτουργήσει ως gateway.
- UID 11 bytes: namespace + 10 bytes εργοστασιακού serial στον 328PB, ή UID που εκχωρείται μία φορά στην EEPROM του 328P.
- Stage 0: μικρός προστατευμένος πυρήνας ανάκτησης (4.054 ή 4.084 bytes). D13 αναβοσβήνει κατά την αναμονή bootloader/αναβάθμισης.
- Stage 1 και application: ξεχωριστές αναβαθμίσιμες περιοχές Flash. Έλεγχος αυθεντικότητας Chaskey-12, προστασία εκδόσεων, επαλήθευση κάθε σελίδας και πλήρους εικόνας. Αρχικό ISP μία φορά, μετά USB ή NLP-BUS.
- D4 GPIO: ON/OFF, ανάγνωση στάθμης, αυτόνομο blink με μετρητή μεταβάσεων. LCD 16×2: παράλληλη HD44780 και I²C PCF8574, κείμενο και αυτόνομο ημερολόγιο.
- TinyML: εκπαιδευμένη λογιστική παλινδρόμηση με 568 πραγματικά πακέτα. Κάθε κόμβος εκτελεί inference (περίπου 9,3 μs) και δίνει συντηρητική σύσταση, την οποία ο host επαληθεύει με πραγματικά πακέτα. [Εξήγηση και δεδομένα](docs/TINYML_GR.md).
- Κατανεμημένη λογική SRAM: 128 B σε τέσσερα blocks των 32 B στους Node1/2, με owner, epoch/version και CAS. Δεν αποτελεί ενιαία φυσική μνήμη. [Συνεργασία και μνήμη](docs/PEER_GR.md).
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

## Επαληθευμένα αποτελέσματα της v28

| Έλεγχος | Αποτέλεσμα στο φυσικό πρωτότυπο |
|---|---|
| Ταχύτητα κανονικής λειτουργίας | 48 kbit/s D8, 500 kbaud USB |
| Ενσωματωμένη συνεχής δοκιμή 150 λεπτών | 151/151 έγκυρα δείγματα, 23.652 συναλλαγές host, 16.962 peer εργασίες |
| Ανάκτηση επικοινωνίας | 280 ανακτημένες αρχικές αστοχίες D8, 0 τελικές απώλειες και 0 ανιχνευμένες επανεκκινήσεις |
| RTC και LCD | 453/453 έγκυρες καταστάσεις RTC (151 τριάδες), 302/302 καταστάσεις LCD |
| Λογική SRAM, έλεγχος ακεραιότητας | 124/124 read-only έλεγχοι τεσσάρων blocks, 128 B |
| Ε19, ενεργή SRAM | 32/32 αντιστοιχισμένες μεταφορές, 24/24 ανταγωνιστικές CAS με έναν νικητή |
| Ε19, διπλές εργασίες | 8 αρχικά ζεύγη, διακοπή στην 9η για μη αντιστοιχισμένη απάντηση job· χωριστή επανάληψη 16/16 ζεύγη (32/32 εργασίες), αποκατάσταση 4/4 blocks ανά σειρά |
| Ε20, TinyML/κανόνας | 960 αιτήματα, 0 τελικές απώλειες· 3/20 ζεύγη διαφορετικής απόφασης, 15/72 έναντι 4/72 πρώτων αστοχιών (p=0,25) |
| Νέες ψηφιακές καταγραφές μετά E20 | 3/3 ακριβή broadcast πλαίσια, CRC OK |
| Ελάχιστο stack watermark | 286 B σε Node3 |
| Offline validation | 85/85 Python tests, έξι αμετάβλητα HEX, διορθωμένος 16-bit verifier |

Η αρχική αποτυχία διπλής εργασίας παραμένει καταγεγραμμένη. Δεν αποδείχθηκε αιτία της αστοχίας ή γενικευμένη επικάλυψη εργασιών. Η λειτουργία TinyML επαληθεύτηκε, όχι η υπεροχή του έναντι κανόνα. Οι μετρήσεις αφορούν τη συγκεκριμένη τρικόμβη διάταξη, όχι εγγύηση για κάθε τοπολογία.

- [Τεχνική αναφορά (PDF)](docs/NLP_BUS_Experimental_Report_20261225.pdf) και [επιστημονική ανάλυση (PDF)](docs/NLP_BUS_Research_Analysis_GR.pdf).
- [Τελική 150λεπτη δοκιμή v28](docs/NLP_BUS_v28_Final_150min_GR.md) · [ανωνυμοποιημένα δεδομένα](docs/NLP_BUS_v28_Final_150min_20261226.json).
- [Ε19/Ε20 — ανάλυση](docs/NLP_BUS_Review_Validation_GR.md) · [πρωτογενείς καταγραφές](docs/NLP_BUS_Review_Validation_20261226.json).
- [Πραγματικά ticks και ανάκτηση](docs/NLP_BUS_Waveforms_Recovery_20261226.json) · [σύγκριση πρωτοκόλλων](docs/PROTOCOL_COMPARISON_GR.md) · [μήτρα σφαλμάτων](docs/FAULT_MATRIX_GR.md).

### Offline έλεγχοι (χωρίς COM ή αλλαγή hardware)

- python tools/verify_final_v28_data.py
- python tools/verify_research_data.py
- python tools/analyze_review_validation.py
- python -m unittest discover -s tests -q
- python tools/verify_release.py

Το νέο regression ελέγχει συνθετική υπερχείλιση των uint16 μετρητών (65.535 → 0) μέσα σε αντίγραφο των δημοσιευμένων δεδομένων. Το uptime παραμένει uint32. Δεν αλλοιώνονται οι καταγραφές.

### Όρια και ασφάλεια

- Πραγματικές OTA διαδρομές: 6/9. Οι τρεις μέσω USB Node2 δεν επαληθεύτηκαν. Δεν έγιναν δοκιμές φυσικής διακοπής ισχύος μέσα στην εγγραφή Flash.
- Η ψηφιακή καταγραφή ακμών δεν αποτελεί αναλογικό παλμογράφο. Τα πλήρη αποκωδικοποιημένα πλαίσια και οι ψηφιακές κυματομορφές διακρίνονται στα PDF.
- Η πτητική epoch δεν εγγυάται διαχρονική αντι-επανάληψη αν επαναχρησιμοποιηθεί το nonce μετά από reset. Η αυθεντικοποίηση OTA δεν αυθεντικοποιεί όλο το runtime.
- [Μοντέλο ασφαλείας](docs/SECURITY_MODEL_GR.md) · [OTA](docs/MAINTENANCE_GR.md). Η επιστημονική ανάλυση δεν αποτελεί υποβληθέν ή αποδεκτό άρθρο.

## Φάκελοι

| Φάκελος | Περιεχόμενο |
|---|---|
| src/ | Τρέχων πηγαίος κώδικας AVR και πρωτόκολλο |
| firmware/ | Έξι τρέχοντα δημόσια HEX, χωρίς μυστικά |
| tools/ | Provisioning, updater, runtime και offline έλεγχοι |
| tests/ | Έλεγχοι κώδικα και αναπαραγωγιμότητας |
| ml/ | Μοντέλο TinyML και δεδομένα εκπαίδευσης |
| docs/ | [Ευρετήριο ελληνικής τεκμηρίωσης, τρέχοντα και ιστορικά τεκμήρια](docs/README.md) |
| install/ | Ένα πλήρες τρέχον ZIP |

## Φωτογραφίες του πρωτοτύπου

![Σύγχρονη ένδειξη ώρας και θερμοκρασίας στις δύο LCD του NLP-BUS](docs/media/rtc-dual-lcd-live-20261226.jpg)

[Όλες οι φωτογραφίες του έργου](docs/media/).

## Αναφορά δημιουργού και έργου

Georgios Kourtidis — From Prompt to Silicon / NLP-BUS — https://github.com/DolceVii/From-Prompt-to-Silicon

MIT, Copyright © 2026 Georgios Kourtidis. Διατηρήστε την άδεια και το copyright σε αντίγραφα ή ουσιώδη τμήματα. Βλ. [LICENSE](LICENSE), [NOTICE](NOTICE.md) και [CITATION.cff](CITATION.cff).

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
