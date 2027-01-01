# Αυτόνομη συνεργασία κόμβων NLP-BUS

[English](PEER_EN.md) | Ελληνικά

Στην app-v29, ένας ATmega (requester) αναθέτει σε άλλον ATmega (worker) μία εργασία TinyML. Ο worker εκτελεί το εκπαιδευμένο μοντέλο για τον ζητούμενο ρυθμό D8 και επιστρέφει το αποτέλεσμα **απευθείας μέσω D8**, όχι μέσω υπολογιστή. Ο requester αποθηκεύει την πιθανότητα, τον χρόνο inference στον worker και τον χρόνο επικοινωνίας. Ο host χρησιμοποιείται μόνο για την αρχική ανάθεση και για ανάγνωση των μετρητών.

## Χρήση

Με ενεργό adaptive session και πραγματικά UID:

```powershell
python tools/nlpctl.py --uid UID_NODE2 peer-start --worker UID_NODE3 --rate-kbit 56 --interval-ms 1100
python tools/nlpctl.py --uid UID_NODE3 peer-start --worker UID_NODE2 --rate-kbit 54 --interval-ms 1700
python tools/nlpctl.py --uid UID_NODE2 peer-status
python tools/nlpctl.py --uid UID_NODE3 peer-status
```

Οι δύο κόμβοι μπορούν να είναι ταυτόχρονα requester και worker. Κάθε κόμβος διατηρεί μία περιοδική εργασία, χωρίς μπλοκάρισμα των LCD/LED. Το διάστημα είναι 500-10000 ms. Για διακοπή:

```powershell
python tools/nlpctl.py --uid UID_NODE2 peer-stop
python tools/nlpctl.py --uid UID_NODE3 peer-stop
```

## Πρωτόκολλο

| Opcode | Κατεύθυνση | Payload |
|---|---|---|
| `0x41` | requester προς worker, D8 | requester UID 11 B, ticket uint16 LE, rate uint8 |
| `0x42` | worker προς requester, D8 | worker UID 11 B, ticket uint16 LE, status, rate, probability uint16 LE, inference cycles uint16 LE |
| `0x43` | host προς requester | action 0=status ή 2=stop, 1=start + worker UID 11 B + rate + interval uint16 LE |
| `0xC3` | requester προς host | status, active, waiting, rate, interval, sent, completed, failed, probability, cycles, RTT, served, worker UID |

Ο requester αποδέχεται μόνο αποτέλεσμα που ταιριάζει στο UID του worker, ticket και rate της ενεργής εργασίας. Η αναμονή ανά προσπάθεια είναι περιορισμένη σε 500 ms. Αν δεν φτάσει έγκαιρα απάντηση, ο requester μπορεί να επαναλάβει την ίδια εργασία με το ίδιο ticket, έως δύο φορές επιπλέον, με ψευδοτυχαία μικρή καθυστέρηση. Ο worker διατηρεί το τελευταίο αποτέλεσμα και επαναστέλνει την πρόβλεψη χωρίς να εκτελεί ξανά το μοντέλο για το ίδιο UID/ticket/rate. Μόνο όταν εξαντληθούν οι τρεις προσπάθειες αυξάνεται ο μετρητής failed. Η απάντηση περιέχει επιπλέον counters retries και worker_executions. Δεν υπάρχει αναμονή με blocking. Η νέα έκδοση χρησιμοποιεί ring buffer UART 256 bytes ώστε η σειριακή λήψη να συνεχίζεται κατά την επεξεργασία άλλων πλαισίων. Οι μετρητές είναι uint16 και κάνουν wrap μετά από 65535. Τα CRC-16, UID και έλεγχος σύγκρουσης του PHY παραμένουν ενεργά. Οι εφαρμοστικές εντολές δεν είναι κρυπτογραφημένες, το bus πρέπει να είναι ελεγχόμενο.

Η λειτουργία επιτρέπει σε έναν κόμβο να αναθέτει την εκτέλεση του μοντέλου TinyML σε άλλον. Δεν πρόκειται για γενικό χρονοπρογραμματιστή εργασιών ή αυτόνομο γλωσσικό μοντέλο. Η αναθεώρηση της 26/12 προσθέτει επίσης καθορισμένες περιοχές κοινόχρηστης SRAM στους κόμβους. Το Stage 0 και η ανάκτηση παραμένουν αμετάβλητα.

Δημιουργός: Georgios Kourtidis: From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.

## Κατανεμημένη κοινόχρηστη SRAM

Το [συνδυασμένο προφίλ app-v30](COMBINED_V30_GR.md) παρέχει την ίδια οριοθετημένη υπηρεσία μνήμης και στον Node3, μαζί με τη χωριστή περιοχή καταγραφής. Με τρεις κόμβους μνήμης η λογική χωρητικότητα είναι 192 B (έξι blocks των 32 B), όχι ενιαία φυσική μνήμη με συνοχή. Η λήψη ακατέργαστων ακμών και η ενεργή τοπική εργασία αντιγραφής αποκλείουν η μία την άλλη. Τα αποτελέσματα v29 παρακάτω διατηρούν την αρχική διάταξη των δύο κόμβων αποθήκευσης.

Οι δύο κόμβοι αποθήκευσης διαθέτουν από 2 blocks των 32 B. Κάθε περιοχή προσδιορίζεται από το UID του κόμβου, τον αριθμό της περιοχής και τη μετατόπιση μέσα σε αυτή. Συνολικά διατίθενται 128 B κατανεμημένα στους δύο κόμβους, δεν υπάρχει μία ενιαία φυσική μνήμη ούτε αυτόματος συγχρονισμός κρυφής μνήμης (cache coherence). Στην εγκατάσταση v29 των μετρήσεων, ο Node3 παρέμενε καταγραφικό χωρίς δική του περιοχή κοινής SRAM. Η υπηρεσία φαίνεται στο `describe` ως `mem.shared`, με παραμέτρους 2 και 32.

- OPEN επιστρέφει το epoch του ιδιοκτήτη. Η μνήμη είναι volatile, μετά από reset χρειάζεται νέο epoch.
- READ επιστρέφει bytes και έκδοση. CAS γράφει μόνο εφόσον συμφωνούν epoch, όρια και αναμενόμενη έκδοση, και αυξάνει την έκδοση κατά ένα.
- COPY-IN εκτελεί απευθείας peer READ και τοπικό CAS 32 B μέσα στον requester, χωρίς να περνά το payload από τον host. Στην απώλεια ACK, ο client ελέγχει το ticket και το operation ID πριν αποφασίσει αν μπορεί να επαναλάβει την εργασία.

Με ενεργό controller χρησιμοποιούνται τα πραγματικά UID και οι τιμές που επιστρέφονται από τα READ/OPEN. Οι παρακάτω τιμές είναι ενδεικτικές:

```powershell
python tools/nlpctl.py --uid <UID_A> sm-info
python tools/nlpctl.py --uid <UID_A> sm-open
python tools/nlpctl.py --uid <UID_A> sm-read --epoch <EPOCH_A> --block 0
python tools/nlpctl.py --uid <UID_A> sm-cas --epoch <EPOCH_A> --block 0 --version <VERSION> --data-hex 01020304
python tools/nlpctl.py --uid <UID_A> sm-copy --worker <UID_B> --remote-epoch <EPOCH_B> --remote-block 0 --epoch <EPOCH_A> --block 1 --version <VERSION_BLOCK1>
python tools/nlpctl.py --uid <UID_A> sm-job-status
```

Ο ιδιοκτήτης Β πρέπει επίσης να έχει κάνει OPEN. Οι CAS με παρωχημένη έκδοση απορρίπτονται, ο χρήστης διαβάζει εκ νέου πριν αποφασίσει νέα εγγραφή. Το `sm-copy` είναι ασύγχρονο, κατάσταση 2=ολοκλήρωση, 3=αστοχία, έλεγξε ticket/έκδοση και bytes. Η απώλεια σύνδεσης ή reset δεν παρέχει εγγύηση διατήρησης των δεδομένων.

Προηγούμενη βιβλιογραφική προσέγγιση κοινών δεδομένων σε αισθητήρες: TeenyLIME (2006), https://www.microsoft.com/en-us/research/publication/teenylime-transiently-shared-tuple-space-middleware-wireless-sensor-networks/ . Δεν αποτελεί ισχυρισμό παγκόσμιας πρωτοτυπίας για την ιδέα shared memory.


## Τρέχουσα ταυτότητα εργασίας αντιγραφής (ενσωματώθηκε στη v25)
Η νέα εντολή SM_JOB_CTL START (30 B payload) μεταφέρει πρόσθετο u32 operation_id. Η επέκταση status (action 0, byte 1) επιστρέφει 18 B με το ίδιο operation_id. Ο host αποδέχεται επανεξέταση χαμένου ACK μόνο εάν ταιριάζουν ticket και operation_id. Η ίδια τελευταία εργασία δεν επανεκτελείται από τον owner. Τα legacy αιτήματα 26 B και status ενός byte διατηρούν την παλαιά μορφή απάντησης. Η νέα CLI χρησιμοποιεί την εκτεταμένη μορφή.

CAS: εάν λείπει ACK αλλά τα bytes και η έκδοση επιβεβαιώνουν την τελική κατάσταση χωρίς να αποδεικνύουν ποιος writer έγραψε, η CLI επιστρέφει status=8 (OUTCOME_UNKNOWN), state_verified=true, operation_verified=false. Δεν αναφέρει ψευδώς επιτυχία συγκεκριμένης πράξης. Το `nlp_agent` διαθέτει typed info/open/read/cas για `mem.shared` όπου το firmware το διαφημίζει. Το copy/status παραμένει στο CLI.

## Τρέχουσα ταυτότητα και αντιστοιχισμένη συνεργασία (ενσωματώθηκαν στη v28)
Extended SM_REQ με operation ID, ακριβές replay της τελευταίας CAS, έλεγχος ίδιου σώματος peer job και query nonce. Η cache έχει πεπερασμένο ιστορικό, αφού εκτοπιστεί, read-back σημαίνει μόνο κατάσταση, όχι writer. Για αναμονή της ίδιας αποδεκτής εργασίας, `tools/nlp_shared_mem.py wait_copy` (100 ms πρώτη σιωπή, 100 ms polling) και `python tools/nlpctl.py --uid <UID> sm-copy ... --wait-copy` μέσω mailbox. Δεν επαναλαμβάνεται mutation όταν αλλάξει ταυτότητα. [E11/E13 δεδομένα](NLP_BUS_E11_E13_Validation_20261226.json) και [όρια ασφάλειας](SECURITY_MODEL_GR.md).

## Προγενέστερη πραγματική δοκιμή

Το πρώτο πείραμα αμφίδρομης επικοινωνίας έδωσε 19/19 αρχικές επιτυχίες, και τουλάχιστον 29 εργασίες τεκμηριώθηκαν ότι ολοκληρώθηκαν σε 30 s χωρίς host (συντηρητικό κατώτερο όριο). Με τις επαναλήψεις και την UART ring, οι τρεις κόμβοι εκτέλεσαν ταυτόχρονα 91/91 εργασίες εφαρμογής σε 45 s, με 3 retries και μηδέν τελικές αποτυχίες. USB 500 kbaud, D8 48 kbit/s, χωρίς τελικές απώλειες στους ελέγχους host.

Προγενέστερη πραγματική επαλήθευση: πρώτη μερική δοκιμή 20 peer αντιγραφές και διακοπή λόγω χαμένου ACK, η εκ των υστέρων ανάγνωση επιβεβαίωσε την 11η εργασία του Node1. Επανάληψη 27/27 ελέγχων, 24/24 άμεσες peer αντιγραφές, 5/5 συγκρούσεις CAS με έναν νικητή και ανεξάρτητη καταγραφή αιτήματος μνήμης 37 B με CRC στον Node3. Οι δοκιμές και τα όρια καταγράφονται στο τεχνικό PDF.

## Όριο πτητικής epoch και ενεργός έλεγχος E19

Ο native C έλεγχος του shared_mem.h επιβεβαίωσε ότι μετά από μηδενισμό της πτητικής RAM μια φρέσκια epoch απορρίπτει stale CAS, αλλά επαναχρησιμοποίηση προηγούμενου OPEN nonce επιτρέπει παλιό CAS. Πρόκειται για έμπιστο runtime, όχι διαχρονική αντι-επανάληψη. E19: 32/32 matched μεταφορές, 24/24 CAS με έναν νικητή, 32/32 διπλές εργασίες στην επανάληψη. Επαναφορά 4/4 blocks ανά σειρά, καμία αλλαγή firmware.
