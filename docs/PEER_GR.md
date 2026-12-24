# Αυτόνομη συνεργασία κόμβων NLP-BUS

Πρώτο πείραμα κατανεμημένης επεξεργασίας: ένας ATmega (requester) αναθέτει σε άλλον ATmega (worker) μία εργασία TinyML. Ο worker εκτελεί το εκπαιδευμένο μοντέλο για τον ζητούμενο ρυθμό D8 και επιστρέφει το αποτέλεσμα **απευθείας μέσω D8**, όχι μέσω υπολογιστή. Ο requester αποθηκεύει την πιθανότητα, τον χρόνο inference στον worker και τον χρόνο επικοινωνίας. Ο host χρησιμοποιείται μόνο για την αρχική ανάθεση και για ανάγνωση των μετρητών.

## Χρήση

Με ενεργό adaptive session και πραγματικά UID:

```powershell
python tools/nlpctl.py --uid UID_NODE2 peer-start --worker UID_NODE3 --rate-kbit 56 --interval-ms 1100
python tools/nlpctl.py --uid UID_NODE3 peer-start --worker UID_NODE2 --rate-kbit 54 --interval-ms 1700
python tools/nlpctl.py --uid UID_NODE2 peer-status
python tools/nlpctl.py --uid UID_NODE3 peer-status
```

Οι δύο κόμβοι μπορούν να είναι ταυτόχρονα requester και worker. Κάθε κόμβος διατηρεί μία περιοδική εργασία, χωρίς μπλοκάρισμα των LCD/LED. Το διάστημα είναι 500–10000 ms. Για διακοπή:

```powershell
python tools/nlpctl.py --uid UID_NODE2 peer-stop
python tools/nlpctl.py --uid UID_NODE3 peer-stop
```

## Πρωτόκολλο

| Opcode | Κατεύθυνση | Payload |
|---|---|---|
| `0x41` | requester → worker, D8 | requester UID 11 B, ticket uint16 LE, rate uint8 |
| `0x42` | worker → requester, D8 | worker UID 11 B, ticket uint16 LE, status, rate, probability uint16 LE, inference cycles uint16 LE |
| `0x43` | host → requester | action 0=status ή 2=stop, 1=start + worker UID 11 B + rate + interval uint16 LE |
| `0xC3` | requester → host | status, active, waiting, rate, interval, sent, completed, failed, probability, cycles, RTT, served, worker UID |

Ο requester αποδέχεται μόνο αποτέλεσμα που ταιριάζει στο UID του worker, ticket και rate της ενεργής εργασίας. Η αναμονή ανά προσπάθεια είναι περιορισμένη σε 500 ms. Αν δεν φτάσει έγκαιρα απάντηση, ο requester μπορεί να επαναλάβει την ίδια εργασία με το ίδιο ticket, έως δύο φορές επιπλέον, με ψευδοτυχαία μικρή καθυστέρηση. Ο worker διατηρεί το τελευταίο αποτέλεσμα και επαναστέλνει την πρόβλεψη χωρίς να εκτελεί ξανά το μοντέλο για το ίδιο UID/ticket/rate. Μόνο όταν εξαντληθούν οι τρεις προσπάθειες αυξάνεται ο μετρητής failed. Η απάντηση περιέχει επιπλέον counters retries και worker_executions. Δεν υπάρχει αναμονή με blocking. Η νέα έκδοση χρησιμοποιεί ring buffer UART 256 bytes ώστε η σειριακή λήψη να συνεχίζεται κατά την επεξεργασία άλλων πλαισίων. Οι μετρητές είναι uint16 και κάνουν wrap μετά από 65535. Τα CRC-16, UID και έλεγχος σύγκρουσης του PHY παραμένουν ενεργά. Οι εφαρμοστικές εντολές δεν είναι κρυπτογραφημένες· το bus πρέπει να είναι ελεγχόμενο.

Η εργασία είναι μία συγκεκριμένη TinyML offload λειτουργία. Δεν πρόκειται για πλήρη γενική κατανεμημένη μνήμη, δυναμικό scheduler πολλών εργασιών ή αυτόνομο LLM. Αυτά είναι επόμενα βήματα. Το Stage 0 και η ανάκτηση παραμένουν αμετάβλητα.

Δημιουργός: Georgios Kourtidis – From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.

## Πραγματική δοκιμή

Το πρώτο διπλής κατεύθυνσης πείραμα έδωσε 19/19 αρχικές επιτυχίες, και τουλάχιστον 29 εργασίες τεκμηριώθηκαν ότι ολοκληρώθηκαν σε 30 s χωρίς host (συντηρητικό κατώτερο όριο). Με τις επαναλήψεις και την UART ring, οι τρεις κόμβοι εκτέλεσαν ταυτόχρονα 91/91 λογικές εργασίες σε 45 s, με 3 retries και μηδέν τελικές αποτυχίες. USB 500 kbaud, D8 48 kbit/s, χωρίς τελικές απώλειες στους ελέγχους host.
