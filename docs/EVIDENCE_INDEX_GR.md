# Ευρετήριο ερευνητικών τεκμηρίων

[English](EVIDENCE_INDEX.md) | Ελληνικά


Κάθε αποτέλεσμα συνδέεται με τα δημόσια τεκμήριά του. Οι ιστορικές δοκιμές διατηρούν τις αρχικές εκδόσεις firmware. Η τρέχουσα v29 δεν μεταβάλλει αναδρομικά τις παλαιότερες μετρήσεις.

| Πείραμα | Δημόσια δεδομένα και ανάλυση | Πεδίο και περιορισμοί |
|---|---|---|
| Ρυθμός επικοινωνίας και ανάκτηση, v25 και παλαιότερα | [E1–E5](NLP_BUS_Research_Results_20261226.json), [10.900 αιτήματα](NLP_BUS_Research_Trials_20261226.csv), [manifest](NLP_BUS_Research_Trial_Manifest_20261226.json), [έλεγχος](../tools/verify_research_data.py), [ανάλυση](NLP_BUS_Research_Analysis_GR.md) | Έλεγχος ρυθμού και ανάκτηση στη συγκεκριμένη διάταξη. Διατηρούνται αποτυχημένες και ανολοκλήρωτες δοκιμές. |
| OTA, επανένταξη και άδεια συντήρησης, v26/v27 | [E07/E08](NLP_BUS_E07_E08_Validation_20261226.json), [E09](NLP_BUS_E09_Validation_20261226.json), [έλεγχος v26](../tools/verify_v26_data.py), [έλεγχος v27](../tools/verify_v27_data.py), [συντήρηση](MAINTENANCE_GR.md) | 621 αποδεκτές και επαληθευμένες εντολές σελίδων υποψήφιου firmware (207 ανά κόμβο), όχι μετρημένοι φυσικοί κύκλοι εγγραφής Flash. Έλεγχος ορίων ουράς και στοίβας. Ο έλεγχος v27 αφορά το ιστορικό HEX και τα ιδιωτικά κλειδιά δεν δημοσιεύονται. |
| Κοινόχρηστη SRAM και συνεργασία κόμβων, v28 | [E11/E13](NLP_BUS_E11_E13_Validation_20261226.json), [έλεγχος](../tools/verify_v28_data.py), [E19/E20](NLP_BUS_Review_Validation_20261226.json), [ανάλυση](NLP_BUS_Review_Validation_GR.md), [υπηρεσία peer](PEER_GR.md) | 128 B σε δύο ιδιοκτήτες. Το CAS απορρίπτει παρωχημένες εκδόσεις. Η συνεργασία κόμβων προσφέρει αυτονομία, όχι αποδεδειγμένη επιτάχυνση. |
| Ανάκτηση ACK και ταυτότητα συναλλαγής, v28 | [E21](NLP_BUS_E21_Recovery_20261226.json), [E21b](NLP_BUS_E21b_Identity_20261226.json), [εργαλείο](../tools/e21_recovery_probe.py), [έλεγχος](../tools/verify_e21_data.py), [αρχιτεκτονική](ARCHITECTURE_EVIDENCE_GR.md) | 48 + 32 συναλλαγές. Επιλεγμένες επιβεβαιώσεις αποκρύφτηκαν στον host μετά την ορθή λήψη, όχι μέσω ηλεκτρικής αλλοίωσης D8. Η ανάκτηση χωρίς διπλή εγγραφή περιορίζεται από την προσωρινή μνήμη συναλλαγών. |
| Πρόβλεψη ζεύξης και παλινδρόμηση | [Μετρήσεις εκπαίδευσης/επικύρωσης](../ml/link_measurements.csv), [μοντέλο](../ml/link_model.json), [εργαλείο εκπαίδευσης](../tools/train_link_model.py), [E14 δεδομένα](NLP_BUS_E14_Validation_20261226.json), [ανάλυση](NLP_BUS_E14_Analysis_GR.md), [έλεγχος](../tools/verify_e14_data.py), [E20](NLP_BUS_Review_Validation_20261226.json) | 568 πακέτα εκπαίδευσης σε 12 διαφορετικούς ρυθμούς από 12 έως 100 kbit/s και, χωριστά, 600 πακέτα επικύρωσης μόνο στα 48 kbit/s. Αντιστοιχισμένο φορτίο και χωριστό σύνολο ελέγχου E14. Δεν αποδείχθηκε γενική υπεροχή. Το εναλλακτικό μοντέλο στον host δεν εγκαταστάθηκε στον MCU. |
| Συγχρονισμός και ανάκτηση RTC | [Ανάκτηση RTC](NLP_BUS_RTC_Recovery_20261225.json), [κυματομορφές](NLP_BUS_Waveforms_Recovery_20261226.json), [RTC](RTC_GR.md), [δοκιμές C](../tests/RTC_RECOVERY_TESTS.md) | Η χρονική σήμανση ολοκλήρωσης πλαισίου δεν είναι μέτρηση ακμής UTC υψηλής ακρίβειας. Οι μετρητές παλμών SCL δεν είναι αναλογικές κυματομορφές. |
| Ψηφιακή καταγραφή και ανάλυση πακέτων | [Δεδομένα](NLP_BUS_Waveforms_Recovery_20261226.json), [καταγραφέας](TRACE_GR.md), [πείραμα Flipper](../experiments/flipper-analyzer/README.md), [μετρήσεις Flipper](../experiments/flipper-analyzer/data/) | Ψηφιακοί χρόνοι και επιλεγμένα broadcast CRC επαληθεύονται ανεξάρτητα. Οι ανωνυμοποιημένες συνόψεις διευθυνόμενων πλαισίων δεν διατηρούν τα πλήρη bytes. |
| v28, δοκιμή 150 λεπτών | [151 στιγμιότυπα, έλεγχοι και σύνοψη](NLP_BUS_v28_Final_150min_20261226.json), [ιστορικό manifest](NLP_BUS_v28_Release_Manifest_20261226.json), [έλεγχος](../tools/verify_final_v28_data.py), [αναφορά](NLP_BUS_v28_Final_150min_GR.md) | 23.652 επιτυχείς λογικές επικοινωνίες USB/D8 (7.884 USB και 15.768 D8), 16.962 επιτυχείς εργασίες peer, 280 ανακτήσεις, 124 έλεγχοι μνήμης, ελάχιστη άθικτη περιοχή στοίβας 286 B. Καμία καταγεγραμμένη τελική απώλεια ή ανιχνευμένη επανεκκίνηση. |
| Διόρθωση χρονισμού v29 | [Σύγκριση host](../experiments/flipper-analyzer/data/V29_48_host_comparison.json), [2.290 ανωνυμοποιημένα πλαίσια](../experiments/flipper-analyzer/data/V29_48_full_frames.csv), [φόρτος USB μετά τη διόρθωση](../experiments/flipper-analyzer/data/V29_gateway_USB_host_stress.json), [παλμός πριν τη διόρθωση](../experiments/flipper-analyzer/media/nlp-bus-v28-timer1-wrap.png), [ανάλυση](NLP_BUS_v29_Timer1_GR.md) | 900 επαληθευμένες αποκρίσεις και 2.290 πλαίσια με έγκυρο CRC. Οι μετρητές φόρτου UART/RTC πριν από τη διόρθωση και η διαγνωστική κυματομορφή παρέχονται ως σύνοψη/εικόνα, όχι πλήρης ωμή καταγραφή. |
| v29, δοκιμή μεγάλης διάρκειας (περίπου 8 ώρες) | [978 στιγμιότυπα controller](NLP_BUS_v29_LongDuration_20261231.csv), [σύνοψη](NLP_BUS_v29_LongDuration_GR.md), [έλεγχος](../tools/verify_long_duration_v29.py) | 78.384 επιτυχείς επικοινωνίες εντός του διαστήματος, μία ανάκτηση D8, καμία τελική απώλεια και τρεις κόμβοι σε κάθε στιγμιότυπο. Οι μετρήσεις LCD, οι απόλυτες ώρες και οι αθροιστικοί μετρητές παρέχονται ως σύνοψη. Το τελευταίο P95 αφορά κυλιόμενο παράθυρο. |

## Αμετάβλητες εκδόσεις και βιβλιογραφική αναφορά

Οι σύνδεσμοι Git αντιστοιχούν σε συγκεκριμένες εκδόσεις. Η αναφορά κάθε συνόλου δεδομένων περιλαμβάνει τον δημιουργό, τον τίτλο, την έκδοση ή το έτος και τη σχετική διεύθυνση.

| Τεκμήριο | Έκδοση |
|---|---|
| Firmware v27 trace για E09 | [v27](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/1a711284fe56b06b89653f3c29f314be32d6fabe) |
| v28 αρχιτεκτονική και CAS E21/E21b | [v28](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/8f66e9ee758883a52b3fbd914d6fcf3d582c3033) |
| v29 Timer1 firmware και μετρήσεις | [v29](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/235fd50473f180e9753359befa0ce9ef208e3e1e) |
| Πακέτο εγκατάστασης Windows v29 | [έκδοση εγκατάστασης](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/151e173a160d3beedd594c6c742bd2616f8c1e05) |
| Δεδομένα δοκιμής μεγάλης διάρκειας v29 | [δεδομένα](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/200f911856d7c441c1a33c18fad291cc444756fb) |
| Αρχική ελληνική τεχνική αναφορά 47 σελίδων | [ιστορική αναφορά](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/191a8cf56ab0e418daa8148bddf23715320763e2) |
| Τρέχουσες αντίστοιχες τεχνικές αναφορές 47 σελίδων | [Ελληνικά](NLP_BUS_Experimental_Report_20261225.pdf), [Αγγλικά](NLP_BUS_Research_Analysis_EN.pdf) |

Η αναπαραγωγή συνδέεται με την ακριβή έκδοση Git της αξιολόγησης. Ο [οδηγός αναπαραγωγής](../REPRODUCIBILITY_GR.md) περιλαμβάνει τις διαδικασίες επαλήθευσης.
