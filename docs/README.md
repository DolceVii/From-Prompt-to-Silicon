# Ευρετήριο τεκμηρίωσης NLP-BUS

[English](README_EN.md) | Ελληνικά


[Οδηγός αναπαραγωγής](../REPRODUCIBILITY_GR.md) και [ευρετήριο πειραματικών δεδομένων](EVIDENCE_INDEX_GR.md).

Η τρέχουσα εγκατάσταση είναι **2.1.0 / app-v29**. Το ZIP διατηρεί τη συγκεκριμένη έκδοση εγκατάστασης. Τα μεταγενέστερα δεδομένα και οι έλεγχοι δημοσιεύονται στο πλήρες Git repository. [Λήψη ZIP](../install/NLP_BUS_2.1.0.zip?raw=true) · [Αρχική σελίδα](../README_GR.md).

## 1. Εγκατάσταση και λειτουργία

- [Οδηγός εγκατάστασης](TUTORIAL_GR.md), [hardware](HARDWARE_GR.md), [AI adapter](AGENT_GR.md) και [tool schema](AI_TOOLS.json).
- [Πρωτόκολλο και bootloader](BOOT_PROTOCOL_DRAFT_GR.md), [συντήρηση/OTA](MAINTENANCE_GR.md) και [μοντέλο ασφαλείας](SECURITY_MODEL_GR.md).
- [Συνεργασία CPU και κοινόχρηστη SRAM](PEER_GR.md), [RTC](RTC_GR.md), [καταγραφή παλμών](TRACE_GR.md), [TinyML](TINYML_GR.md).
- [Τρέχον manifest](NLP_BUS_Release_Manifest.json) · [πλήρης βιβλιογραφία](BIBLIOGRAPHY_GR.md).

## 2. Τρέχουσα τεκμηρίωση v29 και ιστορικά πειράματα v28

- [Διόρθωση Timer1 και πραγματικές δοκιμές v29](NLP_BUS_v29_Timer1_GR.md).
- [Δοκιμή μεγάλης διάρκειας v29 (περίπου 8 ώρες)](NLP_BUS_v29_LongDuration_GR.md), [978 στιγμιότυπα CSV](NLP_BUS_v29_LongDuration_20261231.csv) και [έλεγχος](../tools/verify_long_duration_v29.py).

- [Ενιαία τεχνική και επιστημονική αναφορά (PDF, ελληνικά)](NLP_BUS_Experimental_Report_20261225.pdf) και [αγγλική έκδοση (PDF)](NLP_BUS_Research_Analysis_EN.pdf). Και οι δύο ακολουθούν την αρχική διάταξη 47 σελίδων, με τις ενότητες v29 για το Timer1 και τη δοκιμή μεγάλης διάρκειας πριν από τη βιβλιογραφία. Διατίθενται χωριστά και οι [σημειώσεις ανάλυσης στα ελληνικά](NLP_BUS_Research_Analysis_GR.md).
- [Τελική 150λεπτη δοκιμή v28](NLP_BUS_v28_Final_150min_GR.md), [δεδομένα 151 δειγμάτων](NLP_BUS_v28_Final_150min_20261226.json), [διάγραμμα](NLP_BUS_v28_Final_150min_20261226.png).
- [E19/E20 — ανάλυση](NLP_BUS_Review_Validation_GR.md), [δεδομένα](NLP_BUS_Review_Validation_20261226.json), [μετρήσεις](NLP_BUS_Review_Experiments_20261226.png) και [παλμοί](NLP_BUS_Review_Waveforms_20261226.png).
- [Σύγκριση πρωτοκόλλων](PROTOCOL_COMPARISON_GR.md), [μήτρα σφαλμάτων](FAULT_MATRIX_GR.md), [σταθερότητα](STABILITY_GR.md).

- [Αρχιτεκτονική συμβολή, E21/E21b και στοιχεία ανάκτησης](ARCHITECTURE_EVIDENCE_GR.md) · [E21](NLP_BUS_E21_Recovery_20261226.json) · [E21b](NLP_BUS_E21b_Identity_20261226.json).

## 3. Ιστορικά τεκμήρια έρευνας (δεν είναι εκδόσεις εγκατάστασης)

Διατηρούνται οι παλαιότερες πραγματικές μετρήσεις και αποτυχημένες δοκιμές, με τις αρχικές ετικέτες τους, ώστε να αναπαράγονται οι συγκρίσεις της ενιαίας αναφοράς. Δεν περιλαμβάνονται παλαιά εγκαταστάσιμα HEX.

- [Ιστορικό αλλαγών](../CHANGELOG.md) · [αρχικό build](BUILD_TEST_GR.md) · [ιστορική έρευνα bootloader](BOOTLOADER_RESEARCH_GR.md) · [έλεγχοι bootloader](BOOT_BUILD_TEST_GR.md).
- [v25](NLP_BUS_Corrections_v25_GR.md), [v26](NLP_BUS_Corrections_v26_GR.md), [v27](NLP_BUS_Corrections_v27_GR.md), [διορθώσεις v28](NLP_BUS_Corrections_v28_GR.md).
- [E1–E5 και μετρήσεις](NLP_BUS_Research_Results_20261226.json) · [CSV 10.900 αιτημάτων](NLP_BUS_Research_Trials_20261226.csv) · [manifest](NLP_BUS_Research_Trial_Manifest_20261226.json).
- [Ε11/Ε13](NLP_BUS_E11_E13_Validation_20261226.json) · [E14](NLP_BUS_E14_Analysis_GR.md) · [E14 δεδομένα](NLP_BUS_E14_Validation_20261226.json) · [πραγματικά ticks και ανάκτηση](NLP_BUS_Waveforms_Recovery_20261226.json).
- [Φωτογραφίες πρωτοτύπου](media/).
- [Λήψη βίντεο ζωντανών διαγνωστικών LCD](https://raw.githubusercontent.com/DolceVii/From-Prompt-to-Silicon/main/docs/media/nlp-bus-live-diagnostics-20261226.mp4).

Η ενιαία επιστημονική αναφορά τεκμηριώνει την αρχιτεκτονική και τις πειραματικές μετρήσεις του NLP-BUS.

Ο αρχικός ενοποιημένος κορμός αναπαράγεται με `tools/render_unified_report.py` και το PDF του commit `55e410750427f3a279bf299ea42253d776f3d374` ως `--base`. Οι μεταγενέστερες ενσωματωμένες σελίδες της v29 και της δοκιμής μεγάλης διάρκειας δεν παράγονται αυτόματα από το παλαιότερο script. Η αρχική ελληνική έκδοση των 47 σελίδων παραμένει διαθέσιμη στο ιστορικό του Git, στο commit `191a8cf56ab0e418daa8148bddf23715320763e2`. Οι ενημερωμένες ελληνικές και αγγλικές αναφορές παρατίθενται παραπάνω, με τις τιμές ελέγχου SHA-256 στο [αρχείο έκδοσης](NLP_BUS_Release_Manifest.json).
