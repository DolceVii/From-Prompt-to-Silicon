# NLP-BUS — RTC / κοινός χρόνος και θερμοκρασία

**Georgios Kourtidis** · https://github.com/DolceVii/From-Prompt-to-Silicon

## Υλικό και λειτουργία

Ο DS3231 είναι ήδη συνδεδεμένος στο Node1 (ATmega328PB), 5 V, GND, SDA=A4, SCL=A5. Τα SQW και 32kHz δεν χρησιμοποιούνται. Η μετάδοση NLP-BUS εξακολουθεί να γίνεται μόνο από την υπάρχουσα κοινή γραμμή D8. Ο Timer1 του φυσικού επιπέδου δεν μεταβάλλεται από τον RTC. Το ρολόι του DS3231 διατηρεί UTC, ενώ οι τοπικές οθόνες χρησιμοποιούν Europe/Athens (EET UTC+02:00, EEST UTC+03:00 με τον ισχύοντα κανόνα αλλαγής ώρας την τελευταία Κυριακή Μαρτίου/Οκτωβρίου στις 01:00 UTC). Δεν υποστηρίζεται αυθαίρετη ζώνη ώρας ή αλλαγή μελλοντικών κανόνων χωρίς ενημέρωση.

Κατά την εκκίνηση κάθε κόμβος κάνει μία περιορισμένη ανάγνωση της διεύθυνσης 0x68 μέσω TWI0. Εφόσον το ημερολόγιο είναι εύλογο, τα σχετικά δεσμευμένα bits του DS3231 είναι σωστά, OSF=0 και παρατηρηθεί πραγματική αλλαγή δευτερολέπτου, ο κόμβος ανακοινώνει κοινό χρόνο. Ο DS3231 δεν έχει ειδικό καταχωρητή αναγνωριστικού συσκευής· η αυτόματη αναγνώριση βασίζεται στην αναμενόμενη απόκριση/δεδομένα του γνωστού υλικού. Σε κόμβο χωρίς RTC δεν γίνονται περιοδικές αναγνώσεις μετά την πρώτη προσπάθεια (NACK/timeout). Σε ήδη αναγνωρισμένη πηγή που παύει να αποκρίνεται οι νέες προσπάθειες αραιώνουν. Η σύνδεση RTC μετά την εκκίνηση σε κόμβο όπου δεν ανιχνεύθηκε απαιτεί επανεκκίνηση/ρητό έλεγχο. Η δοκιμασμένη τοπολογία έχει **μία έγκυρη πηγή RTC**· δεν έχει υλοποιηθεί εκλογή ανάμεσα σε πολλές ταυτόχρονες φυσικές πηγές.

Χωρίς μπαταρία, πλήρης διακοπή τροφοδοσίας μπορεί να ακυρώσει την ημερομηνία. Όταν OSF=1 το firmware δεν ανακοινώνει έγκυρο χρόνο και δεν γράφει αυθαίρετη ώρα. Απαιτείται ρητή αρχικοποίηση από τον host. Η αρχικοποίηση γράφει UTC, επαληθεύει το ημερολόγιο με ανάγνωση και μόνο τότε εκκαθαρίζει OSF, χωρίς μεταβολή control register ή EN32kHz και χωρίς εκκαθάριση ενεργών alarm flags. Η πηγή ενεργοποιείται αυτόματα αφού παρατηρήσει επόμενο rollover.

## Χρονοσήμανση και ποιότητα

Ο τοπικός μονότονος μετρητής έχει βήμα 1 ms και δεν αλλάζει για διόρθωση ημερολογίου. Ο χρόνος UTC υπολογίζεται με ξεχωριστή αντιστοίχιση του τοπικού μετρητή. Η πηγή αναγνωρίζει rollover από περιοδικές αναγνώσεις RTC (ονομαστικά ανά 100 ms), εκτιμώντας το σημείο μετάβασης ανάμεσα στις αναγνώσεις. Μετά την πρώτη αντιστοίχιση η διόρθωση περιορίζεται σε ±10 ms ανά παρατηρούμενο δευτερόλεπτο, όχι με αλλαγή του PHY clock. Ο κόμβος εκπέμπει SYNC και FOLLOW-UP, με την εκτιμώμενη UTC χρονοσήμανση ολοκλήρωσης του frame από τη main loop. Ο δέκτης συσχετίζει την αντίστοιχη λήψη (επεξεργασία του ολοκληρωμένου frame) με τη δική του τοπική χρονοσήμανση. Οι μετρήσεις αυτές είναι **software timestamps 1 ms**, όχι καταγραφή της κοινής φυσικής ακμής σε μs/ns.

| Quality | Κατάσταση | Ερμηνεία |
|---:|---|---|
| 0 | invalid | Δεν διατίθεται έγκυρη UTC ώρα. |
| 1 | RTC source | Έγκυρο ημερολόγιο και πρόσφατο παρατηρούμενο rollover στην πηγή. |
| 2 | synchronized | Δύο διαδοχικά συνεπή ζεύγη μετά από επανεύρεση, υπόλοιπο ≤30 ms. Ένα μεμονωμένο χαμένο ζεύγος επιτρέπεται όταν η ηλικία είναι <3,5 s και το επόμενο υπόλοιπο παραμένει ≤30 ms. |
| 3 | holdover | Προηγούμενη επιβεβαιωμένη σύγκλιση, ηλικία από 3,5 έως <15 s, εκτίμηση με τοπικό ρολόι· όχι ίδια ακρίβεια με κατάσταση 2. |
| 4 | reacquiring | Προσωρινή σύγκλιση, ώρα εκτίμηση χωρίς επιβεβαιωμένο lock. |

Η λήψη παλαιών/ελλιπών ζευγών δεν χαρακτηρίζεται κλειδωμένη. Δεν πρόκειται για ασφαλή ή αυθεντικοποιημένη υπηρεσία χρόνου: το CRC αποκαλύπτει σφάλματα πλαισίου, όχι εσκεμμένη αλλοίωση. Ο RTC δεν χρησιμοποιείται για έλεγχο πρόσβασης, bootloader anti-rollback ή κρίσιμους χρονισμούς του PHY.

Η θερμοκρασία μεταδίδεται ως signed int16 σε μονάδες 0,25 °C (`temperature_q4`). Π.χ. τιμή 87 αντιστοιχεί σε 21,75 °C, στην LCD 21,8 °C. Είναι η εσωτερική μέτρηση του DS3231, όχι βαθμονομημένη θερμοκρασία περιβάλλοντος. Η ηλικία αναφοράς είναι ηλικία της τελευταίας ανάγνωσης/μετάδοσης του register, όχι ηλικία της εσωτερικής μετατροπής του αισθητήρα. Μετά από 5 s χωρίς πρόσφατη έγκυρη αναφορά δεν εμφανίζεται ψευδής θερμοκρασία.

## Εντολές χρήσης

Ξεκινήστε τον controller στη θύρα USB του gateway. Η αυτόματη αναγνώριση δεν απαιτεί UID. Το `inventory` εμφανίζει τα πραγματικά UID/υπηρεσίες του δικού σας δικτύου· στα παραδείγματα χρησιμοποιούνται placeholders, όχι πραγματικές ταυτότητες της πειραματικής εγκατάστασης.

```powershell
python tools/adaptive_link.py --port COM8 --start-bus 48000
python tools/nlp_agent.py inventory
python tools/nlpctl.py --uid <UID> describe
python tools/nlpctl.py --uid <UID> rtc-status
python tools/nlpctl.py --uid <UID> rtc-buffer
python tools/nlpctl.py --uid <UID> rtc-stack
```

Μόνο αν χρειάζεται αρχικοποίηση (π.χ. OSF=1 μετά από πλήρη διακοπή), συνδέστε USB στον ίδιο φυσικό κόμβο του RTC. Η εντολή είναι ρητή και δεν εκτελείται από το AI agent χωρίς εξουσιοδότηση. Το firmware επιβεβαιώνει ανάγνωση πριν εκκαθάριση OSF. Μην επαναλαμβάνετε αυτόματα μια εγγραφή με αμφίβολο ACK: ελέγξτε πρώτα την πραγματική κατάσταση με `rtc-status`.

```powershell
python tools/nlpctl.py --uid <UID_ΤΟΠΙΚΟΥ_GATEWAY_RTC> rtc-init --confirm-rtc-set
```

Οι υπηρεσίες RTC είναι διαθέσιμες προς ανάγνωση σε κάθε κόμβο. Η αρχικοποίηση ημερολογίου επιτρέπεται μόνο στον φυσικά USB-συνδεδεμένο κόμβο RTC (όχι απομακρυσμένη εγγραφή μέσω άλλου gateway).

Για οθόνες 16×2:

```powershell
python tools/nlpctl.py --uid <UID_I2C_LCD> lcd-config --lcd-kind i2c --address 0x27
python tools/nlpctl.py --uid <UID_I2C_LCD> lcd-clock
python tools/nlpctl.py --uid <UID_PARALLEL_LCD> lcd-config --lcd-kind parallel
python tools/nlpctl.py --uid <UID_PARALLEL_LCD> lcd-clock
```

Η `lcd-clock` ενεργοποιεί τη νέα λειτουργία τοπικού χρόνου και θερμοκρασίας. Ενδεικτικά, ακριβώς 16 χαρακτήρες ανά γραμμή:

```text
25/12/2026 EET  
16:42:57  21.5C 
```

Στην πρώτη γραμμή ο τελευταίος χαρακτήρας είναι `R` για reacquiring, `H` για holdover ή `!` για invalid. Σε ληγμένη αναφορά χρόνου εμφανίζεται `--/--/---- LT  !` / `--:--:--  --.-C ` αντί για ανεπιβεβαίωτη ώρα/θερμοκρασία. Η χειροκίνητη `lcd-text` διατηρείται και δεν αντικαθίσταται από τον RTC έως νέα `lcd-clock`. Το `rtc-buffer` επιστρέφει τον πραγματικό εσωτερικό buffer των 32 χαρακτήρων, όχι φωτογραφία ή οπτική μέτρηση της οθόνης· το `lcd-status` ελέγχει ετοιμότητα και κατάσταση οδηγού.

Η υφιστάμενη υπηρεσία AI `nlp_call` μπορεί να κάνει ανάγνωση:

```powershell
python tools/nlp_agent.py call --json '{"resource":"rtc.time","action":"status"}'
```

Αν υπάρχει ακριβώς μία ανιχνευμένη φυσική πηγή, επιλέγεται από την περιγραφή δυνατοτήτων. Σε αμφισημία ζητείται UID αντί να γίνεται αυθαίρετη επιλογή. Δεν εκτίθεται εγγραφή ώρας ως agent action.

## Διαγνωστική χρονοσήμανση NLP-BUS και καταγραφή

Η προτεινόμενη `tools/rtc_monitor.py` αντικαθιστά προσωρινά τον κανονικό controller (δεν ανοίγουμε δύο controllers στην ίδια COM). Η πολιτική επικοινωνίας παραμένει ίδια. Παράγει τρία JSONL αρχεία με ανώνυμα session aliases: clocks (περίπου ανά 15 s), events/stack/LCD (περίπου ανά 60 s), packets (κάθε πραγματική απόπειρα echo, αποτέλεσμα/latency/προϋπάρχοντα χαρακτηριστικά RTC). Η ηλικία cached χαρακτηριστικών καταγράφεται, τα δείγματα qualification φέρουν χωριστή σήμανση, και τα δεδομένα δεν ενεργοποιούν αυτόματα νέα ML πολιτική. Η ονομαστική 150λεπτη δοκιμή χρησιμοποιεί τέτοια χωριστή παρακολούθηση σε συνδυασμό με τον κανονικό health probe. Οι μετρητές RTC είναι 16-bit, άρα αναλύονται modular ανά διαδοχικές μετρήσεις.

```powershell
python tools/rtc_monitor.py --port COM8 --start-bus 48000 --output-prefix build/rtc_session
```

Για προαιρετική ψηφιακή καταγραφή παλμών (μόνο ένας remote κόμβος με trace-enabled app), χρησιμοποιείται το `tools/nlp_trace.py`. Απαιτείται ελεγχόμενη ησυχία του bus: οι αυτόνομες εργασίες παύουν προσωρινά, οι ανακοινώσεις RTC στο τοπικό USB gateway καταστέλλονται και επαναφέρονται μετά. Δεν αλλάζει η ημερομηνία του RTC. Η καταγραφή δίνει πραγματικές ακμές στο τοπικό Timer1 του παρατηρητή, με ονομαστικό βήμα 62,5 ns στα 16 MHz. Ο source καταγράφει το UTC timestamp **ολοκλήρωσης μετάδοσης** του γνωστού broadcast frame, με συσχέτιση μέσω CRC16 και ακριβώς ανακατασκευασμένων bytes. Δεν αποδίδεται UTC σε κάθε ακμή με ακρίβεια 62,5 ns· η χρονική ακρίβεια UTC είναι η χωριστή software μέτρηση. Δεν μετράται αναλογική τάση ή χρόνος ανόδου. Δεν εκτελείται trace ταυτόχρονα με soak/άλλο controller.

```powershell
python tools/nlp_trace.py --port COM8 --output build/rtc_trace.json
```

## Δομή του πρωτοκόλλου RTC

Όλα τα πολυ-byte αριθμητικά πεδία είναι little-endian. UTC δευτερόλεπτα από 2000-01-01T00:00:00Z (2000–2099), κλάσμα σε ms. UID 11 bytes ακολουθεί την υφιστάμενη δομή frame. Broadcast destination μηδενικό UID.

| Opcode | Περιεχόμενο / απάντηση |
|---|---|
| `0x61` | Τοπική USB διάγνωση/αρχικοποίηση. Action 0 τελευταίο snapshot, 1 ανάγνωση+token u16, 2 εγγραφή ημερολογίου UTC+token u16+7 BCD (μόνο ρητή), 3 mode 0 stop source, 1 enable, 2 suppress broadcast, 3 resume. Απάντηση `0xE1` 30 bytes (command status, state/reason, token, start/end local u16 ms, count, stage, 19 register bytes). |
| `0x62` | SYNC broadcast: source UID + sequence u16. |
| `0x63` | FOLLOW-UP broadcast: source UID + sequence u16 + UTC sec u32 + ms u16 + temp quarter-degree i16 + valid u8. |
| `0x65` | RTC state request, reply `0xE5` 44 bytes. |
| `0x66` | Αίτημα ενός κοινού test event σε συγκεκριμένο κόμβο, token u16. Μία αποστολή χωρίς υποχρεωτικό ACK, η απουσία event καταγράφεται χωριστά. |
| `0x67` | Test event broadcast: sender UID + token u16. |
| `0x68` | Event status, reply `0xE8` 15 bytes: valid, quality, kind 1 TX completion / 2 RX processing / 3 trace TX completion, token u16, local ms u32, UTC sec u32, ms u16. Για trace, token=CRC16 του γνωστού frame. |
| `0x69` | Stack diagnostics, reply `0xE9` 6 bytes: static RAM u16, στιγμιαίο gap u16, περίπου ανέπαφο watermark u16. |
| `0x6A` | LCD RTC buffer, reply `0xEA` 38 bytes: rtc_screen, quality, temperature_valid, temperature_q4 i16, dst u8, 32 χαρακτήρες ASCII. |

`0xE5` πεδία κατά σειρά: quality/source/broadcast/source_valid (u8), local_ms u32, epoch2000_s u32, ms u16, sync_age_ms u32, seq u16, have_sample/io_result (u8), rtc_seconds u32, rtc_read_ok/rtc_read_fail u16, rtc_detected/auto_probe_done/confidence u8, source_phase_error_ms i16, receiver_residual_ms i16, temperature_q4 i16, temperature_valid u8, temperature_report_age_ms u32. Οι μετρητές read_ok/fail είναι modular u16. `sync_age_ms` για την πηγή είναι ηλικία του τελευταίου έγκυρου παρατηρηθέντος rollover· για δέκτη ηλικία τελευταίου αποδεκτού FOLLOW-UP. Το `source_phase_error_ms` είναι υπόλοιπο εκτίμησης πριν από τη διόρθωση, όχι ανεξάρτητη μέτρηση απόλυτου σφάλματος. Το `receiver_residual_ms` είναι υπόλοιπο τελευταίου αποδεκτού ζεύγους, όχι μέτρηση κάθε παλμού.

Περιγραφή δυνατοτήτων: `rtc.time` resource ID=5, kind=5, opcode=0x65, actions bitmask=1 (`status`). `available` δηλώνει υπηρεσία firmware, `ready/active` δηλώνουν διαθέσιμη εκτίμηση (`quality!=0`), όχι απαραίτητα lock. `parameter0=quality`, `parameter1=1` αν ανιχνεύθηκε φυσικός RTC κατά την εκκίνηση/ρητή επιτυχή αρχικοποίηση. Η ίδια υπηρεσία υπάρχει σε όλους τους κόμβους, όχι πρόσθετος υποχρεωτικός κεντρικός controller.

### Βιβλιογραφική βάση

- Analog Devices, DS3231 Datasheet, Rev. 10 (2015), [datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf).
- Maróti et al., *The Flooding Time Synchronization Protocol*, SenSys 2004.
- Elson et al., *Fine-Grained Network Time Synchronization using Reference Broadcasts*, OSDI 2002.
- Gergeleit & Streich, *Implementing a Distributed High-Resolution Real-Time Clock using the CAN-Bus*, 1994.
- AUTOSAR, *Time Synchronization over CAN*, R21-11.
- Οι παραπάνω εργασίες τεκμηριώνουν μεθόδους εκπομπής/συσχέτισης χρόνου, όχι ισχυρισμό ότι ο NLP-BUS έχει την ίδια ακρίβεια ή παγκόσμια πρωτοτυπία.

---

Κατά τη συντήρηση OTA, η πηγή συνεχίζει ανάγνωση DS3231, αλλά η αυτόνομη εκπομπή συγχρονισμού παύει προσωρινά. Οι δέκτες χρησιμοποιούν holdover και επανασυγχρονίζονται μετά τη λήξη ή την απελευθέρωση του lease. Δεν γίνεται εγγραφή ημερολογίου για μία συνήθη αναβάθμιση. [Συντήρηση](MAINTENANCE_GR.md).

## Αυτόνομη απελευθέρωση I²C (26/12/2026)

Η υλοποίηση στο `src/app/twi_bus_clear.h` και `src/app/rtc_sync.c` χρησιμοποιεί ανοικτή εκροή, έως 9 παλμούς SCL, STOP μόνο όταν το επιτρέπουν οι γραμμές, επαναρχικοποίηση και backoff. Δεν επαναλαμβάνεται αμφίβολη εγγραφή. Ο έλεγχος δεν αφορά το bootloader και δεν απαιτεί πρόσθετα IC.

```powershell
python tools/nlpctl.py --uid <UID> rtc-recovery
```

Opcode 0x6D, reply 0xED: attempts, bus_idle, failed (u16 καθένα), result, before lines, after lines, pulses (u8). Η ποιότητα RTC και οι μετρητές ανάγνωσης παρέχονται από rtc-status.

Στην πραγματική εκκίνηση μετά από OTA Node1, ο driver κατέγραψε SDA LOW / SCL HIGH πριν, δύο παλμούς SCL και SDA/SCL HIGH μετά, μία επιτυχή αποδέσμευση, καμία αποτυχία και έγκυρη πηγή RTC q1. Πρόκειται για αυτόματη αποδέσμευση στην εκκίνηση, όχι ισχυρισμό ότι το OTA δεν περιείχε reset. Χωριστά, στην παλαιότερη πραγματική βλάβη της 2.1.0, η υπάρχουσα ρουτίνα LCD αποδέσμευσε I²C χωρίς reset και επανήλθαν q1/2/2 σε 3,760 s. Βλ. αναφορά και δεδομένα.
