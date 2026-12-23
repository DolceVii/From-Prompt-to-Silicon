# NLP-BUS v0.45 | Συμπαγής δυαδική σύνδεση USB

**Υποστηριζόμενη κληρονομημένη διαδρομή.** Η ενιαία v0.45 προσθέτει τοπικές υπηρεσίες OP13, metadata και νέα dual-root βαθμίδα. Βλ. [νέες υπηρεσίες](PERIODIC_SERVICES_GR.md). Η v0.46 αφορά μόνο offline host proof. Η αρχική εγκατάσταση φυσικού root απαιτεί εξωτερικό ISP.


Η v0.27 διατηρεί τον φυσικό δίαυλο NLP-BUS v2 στα 8 kbit/s, χωρίς νέο wire format. Η γλώσσα του chip είναι αριθμητική. Το μοντέλο AI, η σημασιολογία υψηλού επιπέδου και το rendering κειμένου εκτελούνται στον host. Δεν εκτελείται LLM στον ATmega. Το compact profile διαθέτει generic IO, δεν δέχεται την ονομαστική ASCII διαμόρφωση capabilities. Οι γενικοί οδηγοί GPIO, ADC, PWM, SPI, I²C, 1-Wire, SoftwareSerial UART παραμένουν.

## USB envelope

19 bytes: A5 5A sync + 17 bytes frame, ίδιο CRC16/CCITT-FALSE πάνω στα πρώτα 15 frame bytes. Ο parser έχει όριο ημιτελούς εισόδου 100 ms και αποκαθιστά sync. Τα 224 έως 229 είναι αποκλειστικά USB, ποτέ στον φυσικό δίαυλο.

| Kind | Όνομα | Περιεχόμενο |
| --- | --- | --- |
| 224 | USB_HELLO | src/dst 0, payload 0, seq |
| 225 | USB_IDENTITY | joined ID, dst 0, ίδιο seq, UID64 |
| 226 | USB_INFO | ίδιο ID/seq, feature32 0xFFFFF, API16 0x0900, MCU byte, PHY byte |
| 227 | USB_ACK | local bridge, dst 0, ίδιο seq, kind/status/target16/CRC16/reserved0 |
| 228 | USB_CONTROL | directed local, op/reserved |
| 229 | USB_CONTROL_RESULT | αποτέλεσμα αντίστοιχου ελέγχου |

ACK status: 0 πραγματική επιτυχής μετάδοση, 1 queued, 2 invalid, 3 busy, 4 no confirmation. Το QUEUED δεν πιστοποιεί αποστολή ή εκτέλεση. Η συσχέτιση χρησιμοποιεί kind, seq, target και CRC. USB_CONTROL op1 bootloader info, op2 local set ID, op3 local regenerate UID, op4 identify local. ID/UID αλλαγές μόνο με ρητή άδεια, ποτέ αυτόματη επανάληψη.

## Host v0.28 και δικαιώματα

Ο host επιλέγει ρητά `--transport compact` ή `--transport legacy`. Δεν μαντεύει transport. Το HELLO δεν αποτελεί κρυπτογραφική ταυτοποίηση. Το GuardedSession διακόπτει σε drift ταυτότητας ή αβεβαιότητα, επιτρέπει αρχικά inventory/metadata, όχι ενεργά pin claims. Απαιτούνται συγκεκριμένοι node IDs, επιβεβαιωμένη πύλη, ρητή άδεια, καλωδίωση. Τα MCP scopes είναι επιπρόσθετοι περιορισμοί για pin/address. Δεν είναι sandbox έναντι κακόβουλου Python κώδικα.

Ενδεικτικά, με επιβεβαιωμένη θύρα/ταυτότητα και σωστό host:

```powershell
python nlp_compact_cli.py --port COMx --transport compact --gateway 2 --gateway-uid <ΕΠΑΛΗΘΕΥΜΕΝΟ_UID> --node 1 inventory
```

Σε παλαιό gateway v0.17 χρησιμοποιείται `--transport legacy`. Οι επιλογές ενεργών GPIO/I²C απαιτούν `--allow-write --verified-wiring` και σωστό pin/address. Η peer υπηρεσία ξεκινά DISARMED, απαιτεί χωριστή αρμόδια έγκριση, δεν είναι απαραίτητη για LCD, GPIO ή OTA. Η κανονική εφαρμογή δεν διαθέτει helper υπηρεσία. Δεν προτείνεται αυθαίρετη ενεργοποίηση peer ή helper.

## OTA και ανάκτηση

Η κρυπτογραφική OTA χρησιμοποιεί τον υπάρχοντα PB0-only bootloader χωρίς αλλαγή. Το compact USB δεν είναι USB bootloader και δεν επιτρέπει μόνο του αυτοεγγραφή της USB πύλης από UART. Η διαδρομή relay μέσω δύο βοηθητικών κόμβων παραμένει χωριστή διαδικασία με ιδιωτικά υπογεγραμμένες σελίδες, έγκριση plan, preflight και journal. Δεν διανέμονται κλειδιά, πραγματικά UID ή υπογεγραμμένες εικόνες. Τα 48 offline guarded relay builds και 7 host tests δεν είναι φυσική απόδειξη rollback. Διατηρήστε διαθέσιμο ανεξάρτητο ISP.

## Κατάσταση επαλήθευσης

Node2 OTA 206/206 σελίδες, 280 αιτήματα και 2/2 γραμμές DDRAM. Node3 OTA 209/209 σελίδες, 200 GPIO checks. Node1 209/209 σελίδες μέσω της ίδιας USB χωρίς ISP, βοηθητικά στάδια 202/202 και 207/207, αποκατάσταση Node2/3 σε 206/206 και 209/209 (2 αμετάβλητες στον Node3). Τελικός compact validator v0.28: 3/3 ταυτότητες/MCU/API/features/PHY, χάρτες διαθέσιμων πόρων, peer DISARMED και helper απών. 67 ελεγμένα USB TX frames, 0 σφάλματα. Δεν εκτελέστηκαν ηλεκτρικές αναγνώσεις GPIO ή ενεργές πράξεις pin. Η USB δεν μετακινήθηκε στους άλλους κόμβους. Η emergency εφεδρική εικόνα δεν ενεργοποιήθηκε φυσικά. Η v0.28 host έχει 217/217 αρχικά offline Python tests. Δημόσιος κώδικας: 226/226 Python, 18/18 Studio, 9/9 native tests. Η v0.30 host είναι ξεχωριστή έρευνα: φυσική ABBA 4/4, 8/8 γραμμές DDRAM, 620 επιβεβαιωμένες εναλλαγές, χωρίς τεκμηριωμένο κέρδος έναντι v0.20. Δεν συμπεριλαμβάνεται στο firmware v0.27.

Βλ. [πραγματικές μετρήσεις](BENCH_GR.md), [τεχνική προδιαγραφή](PROTOCOL_GR.md) και [πηγές](REFERENCES_GR.md).
