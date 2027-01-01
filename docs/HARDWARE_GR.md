# Οδηγός hardware: GPIO και LCD

[English](HARDWARE_EN.md) | Ελληνικά

Η νέα εφαρμογή ελέγχει D4 και δύο τύπους LCD. Οι λειτουργίες ενεργοποιούνται από τον host μία φορά και συνεχίζουν στον κόμβο. Η γρήγορη συνεδρία ελέγχεται από `adaptive_link.py`. Οι εντολές `nlpctl.py` περνούν μέσω του ίδιου ελεγκτή (δεν ανοίγουν δεύτερη σειριακή σύνδεση).

## D4 / PD4

Σύνδεσε LED με κατάλληλη αντίσταση περιορισμού ρεύματος. D4 HIGH ανάβει το LED στην επαληθευμένη συνδεσμολογία. D0/D1 είναι USB-UART, D8 είναι NLP-BUS, D13 είναι ένδειξη Stage 0, δεν χρησιμοποιούνται ως γενικές έξοδοι. Η πρώτη έκδοση υποστηρίζει αποκλειστικά D4 στο GPIO API.

```powershell
python tools/nlpctl.py --uid UID on
python tools/nlpctl.py --uid UID status
python tools/nlpctl.py --uid UID off
python tools/nlpctl.py --uid UID blink --interval-ms 500
python tools/nlpctl.py --uid UID stop
```

Το `interval-ms` είναι το μισό της περιόδου (αλλαγή στάθμης ανά τόσο χρόνο). 20-10000 ms. Η απάντηση περιέχει κατάσταση, πραγματική στάθμη PIN, διάστημα, μετρητή μεταβάσεων. Μετά από reset η λειτουργία αρχικοποιείται σε OFF.

## LCD 16×2 HD44780

Το δοκιμασμένο παράλληλο κύκλωμα του Node3:

| LCD | Arduino |
|---|---|
| RS | D12 |
| E | D11 |
| R/W | D2, ο driver το κρατά LOW |
| D4 | D7 |
| D5 | D6 |
| D6 | D5 |
| D7 | D3 |

VSS στη γείωση, VDD και VO/contrast σύμφωνα με την πλακέτα LCD, backlight μέσω κατάλληλου περιορισμού. Ο driver δεν ενεργοποιεί αυτά τα pins χωρίς εντολή config.

Η LCD του Node2 έχει I²C backpack PCF8574, SDA=A4, SCL=A5, κοινή γείωση και τροφοδοσία σύμφωνα με το backpack. Η συσκευή αναγνωρίστηκε στη διεύθυνση 0x27. Το mapping είναι P0 RS, P1 RW, P2 E, P3 BL, P4-P7 data. Η TWI επικοινωνία λειτουργεί στα 50 kHz στην επαληθευμένη πλακέτα. Στην αυτόματη αναγνώριση ελέγχονται γνωστές διευθύνσεις backpack, μην ενεργοποιείς auto-detect σε άγνωστες I²C συσκευές με συγκρουόμενες διευθύνσεις.

```powershell
python tools/nlpctl.py --uid UID_NODE2 lcd-config --lcd-kind i2c
python tools/nlpctl.py --uid UID_NODE3 lcd-config --lcd-kind parallel
python tools/nlpctl.py --uid UID_NODE2 lcd-status
python tools/nlpctl.py --uid UID_NODE3 lcd-status
```

`ready=1`, `error=0`, `address=39` (0x27) στο I²C. Ο driver παράλληλης LCD δεν μπορεί να διαβάσει το οπτικό περιεχόμενο: χρειάζεται οπτικός έλεγχος. Ο μετρητής `updates` επιβεβαιώνει ολοκλήρωση της μεταφοράς.

```powershell
python tools/nlpctl.py --uid UID_NODE2 lcd-text --line1 "NLP-BUS 2.0" --line2 "Node 2 ONLINE"
python tools/nlpctl.py --uid UID_NODE3 lcd-text --line1 "NLP-BUS 2.0" --line2 "Node 3 ONLINE"
python tools/nlpctl.py --uid UID_NODE2 lcd-clock
python tools/nlpctl.py --uid UID_NODE3 lcd-clock
```

Η LCD δέχεται έως 16 ASCII χαρακτήρες ανά γραμμή. Στα τρέχοντα προφίλ app-v31 η εντολή `lcd-clock` ενεργοποιεί εμφάνιση κοινής ώρας Ελλάδας και θερμοκρασίας RTC. Χωρίς έγκυρο κοινό χρόνο/θερμοκρασία εμφανίζονται παύλες. Ο Timer0 παρέχει τοπικό μονότονο χρόνο, όχι την απόλυτη UTC αναφορά. [RTC](RTC_GR.md).

Η νέα εντολή `lcd-rtc-header --line1 "NLP-BUS v31"` διατηρεί τον τίτλο και ανανεώνει τοπικά τη δεύτερη γραμμή από το RTC. Βλ. τον [οδηγό app-v31](COMBINED_V31_GR.md).

## Πρωτόκολλο (application)

- `0x30` GPIO: payload action, pin, interval/value little-endian uint16. Απάντηση `0xB0`.
- `0x31` LCD: payload action + δεδομένα (status=0, config=1, text=2, clock=3, RTC header=4). Απάντηση `0xB1`, με status, τύπο, ready, διεύθυνση, error, clock, μετρητή updates και ημερομηνία/ώρα. Στη νεότερη έκδοση περιέχει επίσης TWI status και μετρητή retry.
- Οι εντολές διατηρούν το πλαίσιο UID/CRC και διαχειρίζονται από τον gateway και τον adaptive controller. Η αυθεντικοποίηση firmware είναι ξεχωριστή από τις εφαρμοστικές εντολές, το φυσικό bus πρέπει να είναι σε ελεγχόμενο περιβάλλον.

Λειτουργίες που επαληθεύτηκαν σε προγενέστερες μελέτες hardware: 3 LED ON/OFF και ανεξάρτητο blink, 2 LCD με κείμενο επιβεβαιωμένο οπτικά, ανανέωση ημερολογίου χωρίς συνεχή εντολή από τον υπολογιστή. Σε προγενέστερες μελέτες hardware της 2.1.0 επαληθεύτηκαν επίσης η τοπική εκτέλεση του μοντέλου TinyML, η αυτόματη ανίχνευση DS3231 και οι πραγματικοί buffers ώρας/θερμοκρασίας στις δύο LCD.

Δημιουργός: Georgios Kourtidis: From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.
