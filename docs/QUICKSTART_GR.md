# Γρήγορη εκκίνηση v0.49

1. Επιβεβαιώστε ATmega328P ή ATmega328PB, τροφοδοσία/16 MHz, κοινό GND και pull-up D8 στα 3,3 V. Χρησιμοποιείτε μόνο κόμβους με ίδιο PHY 12 kbit/s.
2. Η πρώτη εγκατάσταση του αντίστοιχου PACK8 root απαιτεί ISP και εξατομικευμένο κλειδί. [Οδηγίες](V049_BUILD_GR.md). Δεν υπάρχουν δημόσια κλειδιά ή έτοιμο ιδιωτικό bootloader HEX.
3. Στον υπολογιστή συνδέστε USB σε έναν επιβεβαιωμένο κόμβο. Εγκαταστήστε τις εξαρτήσεις και εκτελέστε read-only αναγνώριση:

```powershell
python -m pip install -r requirements.txt
python nlp_agent.py --port COMx --transport compact --gateway 1 discover
python nlp_compact_cli.py --port COMx --transport compact --gateway 1 --node 2 inventory
```

Αντικαταστήστε COMx και αριθμούς κόμβων με τους πραγματικούς. Η αναγνώριση πρέπει να είναι πλήρης χωρίς προειδοποιήσεις. Για ενεργές λειτουργίες απαιτούνται το ακριβές UID πύλης, έγκριση εγγραφής, επιβεβαιωμένη συνδεσμολογία και οριοθετημένα pin/διευθύνσεις. Μην χρησιμοποιείτε γενικό legacy updater ως υποκατάστατο του PACK8.

[Εγχειρίδιο PDF](NLP_BUS_v049_Manual_GR.pdf) · [Προδιαγραφή](NLP_BUS_v049_Protocol_Reference_GR.pdf) · [Αναφορά πραγματικών δοκιμών](V049_FIXED12_ALL3_ACTUAL_GR.md)
