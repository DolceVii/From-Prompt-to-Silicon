# From Prompt to Silicon / NLP-BUS
## Ενιαίο πειραματικό πακέτο Expert, 12 kbit/s

**ΠΕΙΡΑΜΑΤΙΚΗ ΕΚΔΟΣΗ, όχι stable και όχι πακέτο αυτόματης εγκατάστασης.** Η κεντρική αποθήκη, η σταθερή v0.49 και ο bootloader δεν αλλάχθηκαν από τη δημιουργία του παρόντος πακέτου. Στο πραγματικό εργαστηριακό δίκτυο, Node2 ATmega328P και Node3 ATmega328PB έχουν ήδη δοκιμασμένη πειραματική εφαρμογή Expert μετά από επιβεβαιωμένες αναβαθμίσεις. Ο Node1 ATmega328PB παραμένει σταθερή USB gateway v0.49. Όλοι στα 12 kbit/s.

Δημιουργός: Georgios Kourtidis. Άδεια MIT για πρωτότυπο κώδικα του έργου. WireController: διατήρηση των upstream LGPL ειδοποιήσεων και όρων σύμφωνα με NOTICE.md και WireController/COPYING.LESSER. Βλέπε CITATION.cff.

## Περιεχόμενο
- NLP_BUS_v041: ακριβής τελική πηγή Expert layout. Περιλαμβάνει phase fix, compact resource/lease fixes, αρχικό TinyML selector0 και Expert selector1.
- baseline_firmware: ακριβής σταθερή πηγή αναφοράς για ανεξάρτητη σύγκριση PHY. Ο πηγαίος κώδικας bootloader παραμένει αναφορά, δεν έχει γίνει νέα έκδοσή του.
- Host MCP / Agent Studio: integrated scoped ownership, περιοδικές υπηρεσίες, read-only παλιό synthetic OP14 selector0. Το νέο Expert selector1 παραμένει χωριστός, ρητός πειραματικός έλεγχος στα tools.
- tools: health feature pipeline, Node2/Node3 individual harness, dual strict trace/tolerant, fixed mixed workload. Κάθε εργαλείο έχει δικό του README_GR.md και offline tests. Απαιτείται ρητά επιβεβαιωμένη ιδιωτική σύμβαση συσκευών για πραγματικό hardware test.
- training: παγωμένα, ανωνυμοποιημένα συγκεντρωτικά timing windows και συνθετικές περιπτώσεις (train/holdout CSV, real_normal_snapshot.json, train_advisory.py, telemetry_model.json). Δεν υπάρχουν raw live logs, πραγματικά UID, κλειδιά, counters συσκευών ή OTA signer scripts.
- evidence: αναμενόμενα unsigned build manifests και offline proofs, χωρίς compiled images.

Το πακέτο περιέχει πλήρη πηγή εφαρμογής και τα εργαλεία δοκιμής. Η παραγωγή κλειδιών, υπογραφή, προετοιμασία/εκτέλεση OTA και εξειδικευμένα updater scripts έχουν αφαιρεθεί ή απενεργοποιηθεί σκόπιμα. Το συμβατό βοηθητικό nlp_upload.py εκτελεί μόνο καθαρό CRC/Intel HEX parsing και απορρίπτει upload. Η απαραίτητη υπάρχουσα ξεχωριστή διαδικασία αναβάθμισης δεν περιλαμβάνεται.

## Expert model: τι κάνει πραγματικά
Model ID nlpbus-health-120-v1, OP14 selector a=1/b=0, 4 signed bytes. Από 120 ρητά εισερχόμενες timing measurements host σε unloaded workload, 40 ανά node, κανονικοποίηση median, max, count>100ms, count>500ms. Κορεσμός int8. Score = 287 +20*x0+24*x1+6*x2, κλάση 1 αν score>=0, διαφορετικά 0. Feature mask 0x0EEFFFFF, περιλαμβάνει bit27/Expert και bit26/παλιό μοντέλο.

Είναι πραγματική inference εκτέλεση στο MCU, όχι LLM. Η τρέχουσα εκπαίδευση χρησιμοποιεί **host-derived** χρονικές μετρήσεις, όχι αυτόνομα αποκτώμενο local bus telemetry. Η κλάση είναι συμβουλευτική. Δεν ενεργοποιεί GPIO, I2C, LCD ή διορθώσεις διαύλου. Ανεπαρκές discovery διαχειρίζεται με ανεξάρτητο gate, όχι με πρόβλεψη του μοντέλου. Δεν υπάρχει ακόμη εκπαιδευμένη αυτόνομη τοπική διάγνωση, ούτε CPU/RAM pooling.

25 πραγματικά επιτυχημένα unloaded windows από το ίδιο bench, 14 train και 11 holdout. 600 συνθετικές ανωμαλίες, 336 train/264 holdout, όχι πραγματικές μετρήσεις βλάβης. Holdout ML: 11/11 φυσιολογικά αποδεκτά, 210/264 συνθετικές ανωμαλίες εντοπίστηκαν. Απλό threshold baseline: 9/11 και 255/264 αντίστοιχα. Συνεπώς δεν αποδεικνύεται υπεροχή του ML ή πραγματική ανίχνευση βλάβης. Ανεξάρτητη ακριβής parity κανονικοποίησης 625/625 διανύσματα.

## Πραγματικές εργαστηριακές δοκιμές (συγκεντρωτικά αποτελέσματα)
| Δοκιμή | Αποτέλεσμα |
|---|---|
| Node3 individual Expert | 100/100 ακριβή αριθμητικά αποτελέσματα |
| Node2 individual Expert | 100/100 ακριβή αριθμητικά αποτελέσματα |
| Πρώτη dual strict | 65 ακριβή αποτελέσματα, στη συνέχεια timeout στον Node3, διακοπή χωρίς retry |
| Ξεχωριστή dual strict trace μετά ασφαλή επανέλεγχο | 200/200 ακριβή, host roundtrip median Node2 232.594 ms, Node3 233.869 ms |
| Ξεχωριστή dual tolerant | 200/200 ακριβή, μηδέν καταγεγραμμένες recovery retries |
| 2 LCD και 3 LED | Πραγματική δοκιμή PASS |
| Fixed mixed αυτόνομο workload LED/LCD + Expert | 20/20 ακριβή, επιτυχής cleanup |

Το πρώτο timeout δεν αποκρύπτεται. Δεν έχει αποδειχθεί συγκεκριμένη αιτία ή οριστική διόρθωσή του. Η επιτυχία σε μεταγενέστερες δοκιμές δεν το αναιρεί. Δεν πρόκειται για παράλληλη εκτέλεση CPU: dual tests είναι διαδοχικά εναλλασσόμενες εντολές μέσω Node1. Ο host roundtrip χρόνος δεν είναι χρόνος αριθμητικής inference του AVR. Οι αριθμητικές συμφωνίες δεν είναι ακρίβεια πραγματικής διάγνωσης.

## Ακριβή unsigned firmware builds
| MCU | Flash | Ελεύθερη Flash | Static SRAM |
|---|---:|---:|---:|
| ATmega328P (Node2) | 27986 B | 686 B | 974 B |
| ATmega328PB (Node3) | 28318 B | 354 B | 974 B |

P Intel HEX SHA256: 48f89647a3a4df047c7339b83f8b653f73145fd6652c637c9c4b72179d0cf914
P raw application SHA256: 806e602f3f0640770c2d728d84ebaba92dcf4a41f691c7cef26250f52afd7a03
PB Intel HEX SHA256: 7e696832927f370368c4ee7fc83433d139e93c6a8dc8c3ceab93f51ba902d341
PB raw application SHA256: 4fbaff3f411ec315dcb28bb826b84130f63c1c9310e232a16d21d5360a6d635c

Δεν περιέχονται HEX/ELF ή compiled binaries στο ZIP. Αναπαραγωγή με AVR-GCC 7.3.0-atmel3.6.1-arduino7 και Arduino AVR core 1.8.8. Το ELF debug hash μπορεί να αλλάξει με άλλη διαδρομή, αλλά τα HEX hashes και strict PHY comparison πρέπει να παραμείνουν ακριβή. v0.49 baseline P/PB επίσης αναπαράγεται. Strict linked PHY PASS: P readBit RCALL -4038/-4058, PB -4006/-4026. Linked inference parity 102676 vectors ανά μοντέλο και MCU, τέσσερις συνδυασμοί, μηδέν αποκλίσεις.

## Τελικός offline έλεγχος πακέτου
274/274 Python/mock tests (224 host χωρίς OTA, 20 Studio, 30 επιμέρους feature/harness tests), 6/6 native C++ suites, 625/625 feature parity και 102676 linked arithmetic vectors ανά μοντέλο/MCU χωρίς αποκλίσεις. Αναπαραγωγή exact candidate και stable reference HEX, strict PHY PASS. Τα tests OTA/signer που απαιτούν την αφαιρεμένη διαδικασία δεν συμπεριλαμβάνονται. Βλέπε evidence/offline_test_summary.json.

## Αναπαραγωγή offline
1. Εξαγωγή σε ανεξάρτητο φάκελο και έλεγχος SOURCE_MANIFEST.sha256.
2. Python 3, ακριβές AVR toolchain/core, MSVC 2022 Build Tools.
3. Εκτέλεση REPRODUCE_EXPERIMENTAL_OFFLINE.ps1. Περιλαμβάνει frozen-snapshot training, feature parity, exact P/PB build hashes, linked arithmetic, stable baseline rebuild και strict PHY gate, native firmware και host/mixed harness mock tests. Οι σταθερές εικόνες παράγονται μόνο ως τοπικά test fixtures. Δεν κάνει COM ή upload. Δεν κατεβάζει εργαλεία.
4. Τα πραγματικά harnesses απαιτούν χωριστή ρητή εκτέλεση από χειριστή με ήδη εγκατεστημένο/επιβεβαιωμένο firmware, διαθέσιμο αποκλειστικό COM, ιδιωτικό contract και νέο αρχείο αποτελεσμάτων. Στα tools υπάρχει ξεχωριστή ελληνική τεκμηρίωση. Καμία αυτόματη αναβάθμιση ή αλλαγή stable.

Σταθερή βάση 32ff5d0cb00abf885811c52ef14f5c443cbc4418. Το πακέτο παραμένει experimental, με σαφείς περιορισμούς.
