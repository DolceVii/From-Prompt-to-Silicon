# Οδηγός πειραματικών αρχείων Expert

**Για απλή εγκατάσταση:** χρησιμοποιήστε το κανονικό ZIP/installer της σταθερής έκδοσης στο [κεντρικό README](../README.md). Δεν χρειάζεται να κατεβάσετε ή να εκτελέσετε κάθε αρχείο Python. Ο πειραματικός κλάδος δεν αντικαθιστά το σταθερό installer.

## Χρήση και περιήγηση
- [Πηγή Expert για ATmega328P/PB](source/NLP_BUS_v041/): firmware και TinyML μέσα στο chip.
- [Host Agent](source/nlp_agent.py), [πρωτόκολλο και batch](source/nlp_batch.py), [ασφαλής συνεδρία](source/nlp_safe_session.py): βασικό λογισμικό επικοινωνίας. Τα βοηθητικά Python modules είναι εξαρτήσεις, όχι ξεχωριστά προγράμματα προς εκτέλεση.
- [Agent Studio](source/studio/README_STUDIO_GR.md): γραφικό περιβάλλον. Ο φάκελος έχει δικές του οδηγίες και αρχεία START/INSTALL.
- [Οδηγίες Expert](source/START_HERE_GR.md) και [τεχνική τεκμηρίωση](source/EXPERT_GR.md).

## Ανάπτυξη και επαλήθευση (προαιρετικά)
- Οι δύο επιλεγμένοι [πηγαίοι έλεγχοι](source/tests/) και ο [υπολογισμός χαρακτηριστικών](source/tools/NLP_V049_Health_Features_Offline/) παρέχονται για περιήγηση. Τα πλήρη εργαλεία, tests και work βρίσκονται αποκλειστικά στο πλήρες ZIP.
- Η σταθερή πηγή αναφοράς baseline_firmware βρίσκεται στο πλήρες ZIP για σύγκριση, όχι σε δεύτερο εμφανές αντίγραφο.
- Το REPRODUCE_EXPERIMENTAL_OFFLINE.ps1 του πλήρους ZIP αναπαράγει τις offline δοκιμές. Η πηγή bootloader/build είναι υλικό ανάπτυξης, όχι διαδικασία εγγραφής.
- [Αποτελέσματα δοκιμών](README.md) · [Πλήρες ZIP](NLP_V049_Expert_Experimental_Full_Source.zip?raw=true) · [SHA256 των αρχείων](source/SOURCE_MANIFEST.sha256).

Ο φάκελος source εμφανίζει 65 επιλεγμένα αρχεία, byte προς byte ίδια με το επαληθευμένο ZIP των 296 αρχείων, στις ίδιες σχετικές διαδρομές. Για πλήρη αναπαραγωγή χρησιμοποιήστε το ZIP, που διατηρεί όλες τις υπόλοιπες πηγές και δοκιμές. Δεν περιλαμβάνονται ιδιωτικά κλειδιά, UID ή έτοιμες εικόνες firmware. Δημιουργός: Georgios Kourtidis, άδεια MIT, με διατήρηση των ειδοποιήσεων LGPL του WireController.
