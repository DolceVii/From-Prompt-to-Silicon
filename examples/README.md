# Παραδείγματα εργαστηρίου v0.49

Το τρέχον firmware χρησιμοποιεί compact USB και δίαυλο 12 kbit/s. Για απλή read-only αναγνώριση και γνωστή ενεργή περιφέρεια χρησιμοποιήστε `nlp_compact_cli.py` με ρητή επιλογή transport, επιβεβαιωμένο gateway UID, κόμβο και scope. [Γρήγορη εκκίνηση](../docs/QUICKSTART_GR.md). Τα παραδείγματα Python στον φάκελο παρέχουν κλάσεις GPIO/I²C LCD, semantic batch, typed group και μετρήσεις. Μην εκτελείτε legacy entry points χωρίς αντίστοιχο transport· το common firmware δεν αποδέχεται παλιές ASCII εντολές.

Πραγματική συνδεσμολογία δοκιμών: Node2 I²C backpack 0x27 (A4/A5), Node3 παράλληλη LCD HD44780: RS D12, E D11, RW D2, δεδομένα D7,D6,D5,D3. D4 για γνωστό εξωτερικό LED ανά κόμβο. Χρήση μόνο μετά από επιβεβαίωση τροφοδοσίας και σύνδεσης. [Εγχειρίδιο και οδηγίες](../docs/NLP_BUS_v049_Manual_GR.pdf).
