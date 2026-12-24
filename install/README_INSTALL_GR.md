# NLP-BUS v0.49 | Πακέτο εγκατάστασης (12 kbit/s)

**Μία λήψη ZIP και εξαγωγή σε έναν φάκελο.** Περιλαμβάνει αποκλειστικά τα έτοιμα firmware P/PB, τον PACK8 root σε πηγαίο κώδικα, το host SDK, το Agent Studio, το εργαλείο προετοιμασίας νέου κόμβου και τις άδειες. Δεν χρειάζονται οι φάκελοι ανάπτυξης, παλιές εκδόσεις ή δοκιμαστικά αρχεία του GitHub. [Πλήρες εγχειρίδιο PDF](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/docs/NLP_BUS_v049_Manual_GR.pdf), [προδιαγραφή](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/docs/NLP_BUS_v049_Protocol_Reference_GR.pdf), [βιβλιογραφία](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/docs/REFERENCES_GR.md).

## Α. Σύνδεση προετοιμασμένων κόμβων

1. Απαιτείται Python 3 για Windows με Tkinter και pyserial. Εκτελέστε `INSTALL_WINDOWS.cmd` μία φορά για τοπικό περιβάλλον Studio (ζητά άδεια πριν εγκαταστήσει dependency). Δεν εγκαθιστά μοντέλο AI ή firmware.
2. Εκκινήστε `studio\START.cmd`. Επιλέξτε COM του USB gateway, node IDs και, για ενεργό scope, ακριβές UID πύλης, επιβεβαιωμένη συνδεσμολογία και άδεια ενεργών εντολών. Το Studio επιλέγει compact transport.
3. Ο κοινός δίαυλος χρησιμοποιεί D8 ανοικτής εκροής με εξωτερικό pull-up στα 3,3 V και κοινό GND. Όλοι οι κόμβοι στο ίδιο σταθερό PHY 12 kbit/s. Ο υπολογιστής εκτελεί το AI και ο AVR εκτελεί τις εντολές hardware.

Εναλλακτικά, read-only από κονσόλα: `python -m pip install -r requirements.txt` και `python nlp_agent.py --port COMx --transport compact --gateway 1 discover`. Επιβεβαιώστε τις ταυτότητες MCU/UID, την ένδειξη 12000 και μηδέν προειδοποιήσεις. COMx/ID είναι παραδείγματα προς αντικατάσταση.

## Β. Πρώτη εγκατάσταση σε νέο ATmega328P ή ATmega328PB

**Απαιτείται φυσικός ISP μία φορά.** Ο bootloader root δεν εγκαθίσταται μέσω USB/OTA. Η προετοιμασία που ακολουθεί είναι μόνο για νέο κόμβο. Σε υπάρχοντα κόμβο μην αντικαταστήσετε UID, counter ή EEPROM· κρατήστε την τρέχουσα ταυτότητα και το κλειδί. Δεν υπάρχουν κοινά ή δημοσιευμένα κλειδιά.

Χρειάζεται AVR-GCC 7.3.0-atmel3.6.1 (Arduino AVR core 1.8.8 για αναδόμηση εφαρμογής), πλακέτα με επαληθευμένο ρολόι 16 MHz, συμβατή τροφοδοσία, ISP και μετρημένο κύκλωμα. Μη δημιουργήσετε ιδιωτικά αρχεία μέσα στο GitHub checkout ή σε συγχρονιζόμενο φάκελο. Για το πρώτο σύνολο κόμβων δημιουργήστε μία φορά το ιδιωτικό κλειδί cohort:

```powershell
python nlp_upload.py keygen --out C:\NLP_Private\cohort
$avr="$HOME\AppData\Local\Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin"
python install\prepare_node.py --mcu atmega328p --node 1 --avr-bin $avr --key-file C:\NLP_Private\cohort\nlp.key --out C:\NLP_Private\node1 --new-node-only
```

Για PB χρησιμοποιήστε `--mcu atmega328pb`. Κάθε νέος κόμβος χρειάζεται χωριστό μη προϋπάρχοντα `--out` και μοναδικό ID 1, 2 ή 3 για την επαληθευμένη διάταξη. Η εντολή παράγει ιδιωτικό `flash.bin` (32 KiB εγκατάσταση εφαρμογής + εξατομικευμένο root), `eeprom.bin` (1 KiB αρχικοποιημένη μοναδική ταυτότητα, ιδιωτικό κλειδί και αρχικός counter 0) και ιδιωτικό αρχείο ταυτοποίησης. Δεν ανοίγει θύρα ούτε γράφει συσκευή.

### ISP (επαληθευμένη πλακέτα, νέος κόμβος μόνο)

Απομονώστε D8 από το bus και την τροφοδοσία USB του στόχου πριν συνδέσετε ανεξάρτητο ISP. Με classic 5 V Nano ως Arduino ISP: D10–RESET, D11–MOSI, D12–MISO, D13–SCK, κοινό GND. Μία μόνο κατάλληλη πηγή τροφοδοσίας. Για το Nano ISP, 10 µF RESET–GND (+ στο RESET) χρησιμοποιήθηκε στον πάγκο για αποφυγή auto-reset. Τροφοδοσία και εξωτερικό 16 MHz ρολόι πρέπει να έχουν ελεγχθεί πριν την αλλαγή fuses.

Πριν από οποιαδήποτε διαγραφή: διαβάστε signature/fuses/lock και κάντε διπλό ανεξάρτητο backup ολόκληρης Flash 32768 B και EEPROM 1024 B. Ακριβείς υπογραφές 1E950F (P) και 1E9516 (PB). Η δοκιμασμένη διάταξη χρησιμοποιεί LFUSE FF, HFUSE D8, EFUSE FD. Μην επιβάλλετε τα fuses σε διαφορετική πλακέτα ή άγνωστο ρολόι. Μην χρησιμοποιήσετε force override της signature. Δείτε το PDF και τις [οδηγίες PACK8](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/bootloader/PACK8_ROOT_GR.md).

Με τις επιβεβαιωμένες παραμέτρους ISP του συγκεκριμένου νέου στόχου, προγραμματίστε τα ιδιωτικά `flash.bin`, `eeprom.bin` και επαληθεύστε τα πλήρως με ανεξάρτητη ανάγνωση. Μόνο μετά από σωστό readback εφαρμόστε BLB11 lock EF, σύμφωνα με τον οδηγό, και επιβεβαιώστε fuses/lock ξανά. Μην γράψετε νέο `eeprom.bin` σε ήδη εγκατεστημένο κόμβο. Κρατήστε τα ιδιωτικά αρχεία ως αντίγραφα ασφαλείας. Η επίδειξη του v0.49 έγινε με ανεξάρτητο Nano ISP, αλλά το νέο εργαλείο προετοιμασίας ελέγχθηκε offline και δεν διεκδικεί φυσική δοκιμή σε κενό MCU.

## Άδειες

[MIT License](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/LICENSE), Copyright © 2026 Georgios Kourtidis, και [GNU LGPL 2.1 ή μεταγενέστερη](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/WireController/COPYING.LESSER) για WireController. Βλ. [NOTICE.md](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/NOTICE.md). Πλήρης αντίστοιχος πηγαίος κώδικας εφαρμογής και βιβλιοθήκης: [From Prompt to Silicon](https://github.com/DolceVii/From-Prompt-to-Silicon).
