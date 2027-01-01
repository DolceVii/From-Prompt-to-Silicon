# Ευρετήριο τεκμηρίωσης NLP-BUS

[English](README_EN.md) | Ελληνικά


[Οδηγός αναπαραγωγής](../REPRODUCIBILITY_GR.md) και [ευρετήριο πειραματικών δεδομένων](EVIDENCE_INDEX_GR.md).

Η τρέχουσα αναθεώρηση firmware είναι η **app-v30**. Οι Node1 και Node2 χρησιμοποιούν τα αμετάβλητα HEX της κανονικής εφαρμογής PB/P και ο Node3 το [συνδυασμένο προφίλ](COMBINED_V30_GR.md), με κοινόχρηστη SRAM και χωριστή περιοχή καταγραφής. Ο τρέχων πηγαίος κώδικας του υπολογιστή περιλαμβάνει την αναθεώρηση [2.1.0-h2](AGENT_GR.md). Η αρχιτεκτονική συνδυάζει αναγνώριση υπηρεσιών, απευθείας εργασίες μεταξύ κόμβων, κοινόχρηστη SRAM με έλεγχο έκδοσης, RTC, τοπικό TinyML, ψηφιακή διάγνωση και OTA με έλεγχο γνησιότητας. [Αρχική σελίδα](../README_GR.md).

Τα HEX, τα τεκμήρια μετρήσεων app-v29 και το [αρχειοθετημένο πακέτο Windows](../install/NLP_BUS_2.1.0.zip?raw=true) διατηρούνται για αναπαραγωγή. Το συγκεκριμένο αρχείο περιέχει την εγκατάσταση των μετρήσεων και όχι το τρέχον [πακέτο εκτέλεσης v30 για Windows](../install/NLP_BUS_v30_Runtime.zip?raw=true).

## 1. Εγκατάσταση και λειτουργία

- [Οδηγός εγκατάστασης](TUTORIAL_GR.md), [hardware](HARDWARE_GR.md), [AI adapter](AGENT_GR.md) και [tool schema](AI_TOOLS.json).
- [Τρέχων bootloader και πρωτόκολλο](BOOT_PROTOCOL_DRAFT_GR.md), [συντήρηση/OTA](MAINTENANCE_GR.md) και [μοντέλο ασφαλείας](SECURITY_MODEL_GR.md).
- [Συνεργασία CPU και κοινόχρηστη SRAM](PEER_GR.md), [RTC](RTC_GR.md), [καταγραφή παλμών](TRACE_GR.md), [TinyML](TINYML_GR.md).
- [Τρέχον manifest](NLP_BUS_Release_Manifest.json) | [πλήρης βιβλιογραφία](BIBLIOGRAPHY_GR.md).

## 2. Δημοσιευμένη επαλήθευση της app-v29

- [Διόρθωση Timer1 και πραγματικές δοκιμές v29](NLP_BUS_v29_Timer1_GR.md).
- [Δοκιμή μεγάλης διάρκειας v29 (περίπου 8 ώρες)](NLP_BUS_v29_LongDuration_GR.md), [978 στιγμιότυπα CSV](NLP_BUS_v29_LongDuration_20261231.csv) και [έλεγχος](../tools/verify_long_duration_v29.py).
- [Τεχνική αναφορά (PDF, ελληνικά)](NLP_BUS_Experimental_Report_20261225.pdf) και [αγγλική έκδοση (PDF)](NLP_BUS_Research_Analysis_EN.pdf). Διακρίνεται η τρέχουσα αρχιτεκτονική app-v30 από τις μετρήσεις v29 και προγενέστερων εκδόσεων. [Συμπληρωματική ανάλυση](NLP_BUS_Research_Analysis_GR.md).

Η πλήρης δοκιμή v29 επαλήθευσε 900/900 αποκρίσεις και 2.290 αποθηκευμένα πλαίσια με έγκυρο CRC. Η χωριστή δειγματοληπτική δοκιμή μεγάλης διάρκειας κατέγραψε 78.384 επιτυχείς λογικές επικοινωνίες, μία αρχική αστοχία D8 που ανακτήθηκε και καμία τελική απώλεια. Δεν αποτελεί συνεχή έλεγχο κάθε υπηρεσίας.

- [Σύγκριση πρωτοκόλλων](PROTOCOL_COMPARISON_GR.md), [μήτρα σφαλμάτων](FAULT_MATRIX_GR.md), [σταθερότητα](STABILITY_GR.md).

## 3. Ιστορικά τεκμήρια έρευνας (δεν είναι εκδόσεις εγκατάστασης)

Διατηρούνται οι παλαιότερες πραγματικές μετρήσεις και αποτυχημένες δοκιμές, με τις αρχικές ετικέτες τους, ώστε να αναπαράγονται οι συγκρίσεις της ενιαίας αναφοράς. Δεν περιλαμβάνονται παλαιά εγκαταστάσιμα HEX. Τα παρακάτω αποτελέσματα ανήκουν στις αρχικές εκδόσεις firmware και δεν αποτελούν επανάληψη των δοκιμών στην app-v30.

- [Τελική 150λεπτη δοκιμή v28](NLP_BUS_v28_Final_150min_GR.md), [δεδομένα 151 δειγμάτων](NLP_BUS_v28_Final_150min_20261226.json), [διάγραμμα](NLP_BUS_v28_Final_150min_20261226.png).
- [E19/E20 : ανάλυση](NLP_BUS_Review_Validation_GR.md), [δεδομένα](NLP_BUS_Review_Validation_20261226.json), [μετρήσεις](NLP_BUS_Review_Experiments_20261226.png) και [παλμοί](NLP_BUS_Review_Waveforms_20261226.png).
- [Αρχιτεκτονική συμβολή, E21/E21b και στοιχεία ανάκτησης](ARCHITECTURE_EVIDENCE_GR.md) | [E21](NLP_BUS_E21_Recovery_20261226.json) | [E21b](NLP_BUS_E21b_Identity_20261226.json).

- [Ιστορικό αλλαγών](../CHANGELOG.md) | [αρχικό build](BUILD_TEST_GR.md) | [ιστορική έρευνα bootloader](BOOTLOADER_RESEARCH_GR.md) | [έλεγχοι bootloader](BOOT_BUILD_TEST_GR.md).
- [v25](NLP_BUS_Corrections_v25_GR.md), [v26](NLP_BUS_Corrections_v26_GR.md), [v27](NLP_BUS_Corrections_v27_GR.md), [διορθώσεις v28](NLP_BUS_Corrections_v28_GR.md).
- [E1-E5 και μετρήσεις](NLP_BUS_Research_Results_20261226.json) | [CSV 10.900 αιτημάτων](NLP_BUS_Research_Trials_20261226.csv) | [manifest](NLP_BUS_Research_Trial_Manifest_20261226.json).
- [Ε11/Ε13](NLP_BUS_E11_E13_Validation_20261226.json) | [E14](NLP_BUS_E14_Analysis_GR.md) | [E14 δεδομένα](NLP_BUS_E14_Validation_20261226.json) | [πραγματικά ticks και ανάκτηση](NLP_BUS_Waveforms_Recovery_20261226.json).
- [Φωτογραφίες πρωτοτύπου](media/).
- [Λήψη βίντεο ζωντανών διαγνωστικών LCD](https://raw.githubusercontent.com/DolceVii/From-Prompt-to-Silicon/main/docs/media/nlp-bus-live-diagnostics-20261226.mp4).

Οι τεχνικές αναφορές τεκμηριώνουν την τρέχουσα αρχιτεκτονική και τις συνοδευτικές πειραματικές μετρήσεις με τις αντίστοιχες εκδόσεις τους.

Η τρέχουσα δίγλωσση αναφορά v30 των 56 σελίδων αναπαράγεται με το [εργαλείο παραγωγής αναφοράς](../tools/render_v29_focused_report.py) από πλήρες αντίγραφο Git. Ο κώδικας και οι προϋποθέσεις περιγράφονται στον [οδηγό αναπαραγωγής](../REPRODUCIBILITY_GR.md). Η αρχική ελληνική έκδοση 47 σελίδων διατηρείται στο commit 191a8cf56ab0e418daa8148bddf23715320763e2. Οι τιμές SHA-256 των τρεχόντων PDF περιλαμβάνονται στο [αρχείο έκδοσης](NLP_BUS_Release_Manifest.json).

[Άδειες και προέλευση](../NOTICE.md) | [Στοιχεία αναφοράς](../CITATION.cff).

Τα πρωτότυπα δημόσια τεκμήρια του δημιουργού διατίθενται με [CC BY 4.0](../licenses/CC-BY-4.0.txt). Τα δικαιώματα τρίτων παραμένουν αμετάβλητα. Αναφορά: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS.
