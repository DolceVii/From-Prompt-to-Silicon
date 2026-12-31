# NLP-BUS: αυτοπεριγραφή και διεπαφή AI agent

[English](AGENT_EN.md) | Ελληνικά

Η υποδομή επιτρέπει σε έναν host ή εξωτερικό AI agent να ζητήσει από κάθε μικροελεγκτή τι **πραγματικά υποστηρίζει** και τι είναι **ενεργό τώρα**, πριν αναθέσει μια λειτουργία. Δεν απαιτείται χειροκίνητος πίνακας ανά Node. Ο host μπορεί να ξεκινήσει μόνο με τη θύρα COM, αναγνωρίζει αυτόματα τον φυσικό USB gateway και τα υπόλοιπα UID, ρωτά όλα τα chips και λαμβάνει τυποποιημένες περιγραφές. Η αντιστοίχιση του Node σε UID γίνεται με το discovery· η φυσική ύπαρξη περιφερειακού δεν θεωρείται δεδομένη επειδή υπάρχει driver.

## Δοκιμή σε υπάρχοντα κόμβο

Εκκίνηση: `python tools/adaptive_link.py --port COM8` (χωρίς χειροκίνητα UID). Η συνεδρία βρίσκει τον φυσικό gateway με έγκυρο USB-only ACK στον ασφαλή ρυθμό, επιστρέφει σε baseline και μετά εκτελεί qualification. Με ενεργή συνεδρία:

```powershell
python tools/nlpctl.py --uid UID_NODE2 describe
python tools/nlp_agent.py inventory
python tools/nlp_agent.py schema
```

Το inventory επιστρέφει JSON, κατάλληλο για AI tool calling ή οποιοδήποτε πρόγραμμα. Περιέχει πραγματικό τύπο MCU, UID, έκδοση πρωτοκόλλου/σχήματος, διαθέσιμη περιοχή application Flash, συνολική SRAM, στατική RAM, στιγμιαία απόσταση στο stack, τρέχοντα ρυθμό D8 και λίστα resources. Η στιγμιαία απόσταση stack δεν είναι εγγυημένο μέγιστο διαθέσιμο stack.

## Ενεργές και διαθέσιμες δυνατότητες

| Resource | Περιγραφή | Actions |
|---|---|---|
| `gpio.d4` | D4 έξοδος, πραγματική στάθμη και αυτόνομο blink | status, set, blink, stop |
| `lcd.16x2` | HD44780 παράλληλη (kind=1) ή I²C (kind=2). Ready μόνο μετά την επιτυχή διαμόρφωση | status, configure, text, clock |
| `ml.link` | Εκτέλεση του μοντέλου TinyML 1 στον κόμβο | predict |
| `peer.task` | Τοπική περιοδική ανάθεση TinyML προς άλλο UID | status, start, stop |

Κάθε resource δηλώνει `available` (driver υπάρχει), `ready` (έτοιμο), `active` (τρέχουσα εργασία/λειτουργία). Η παράλληλη LCD δεν έχει ηλεκτρική ανάγνωση της οθόνης, άρα το ready σημαίνει αρχικοποιημένο driver, όχι εγγύηση οπτικής παρουσίας. Στο I²C ready σημαίνει επιτυχή εγγραφή στον expander. Για άγνωστο hardware ζητείται ρητή επιλογή πριν γίνει config.

## Κλήση με αυτόματη επιλογή συσκευής

Παράδειγμα: ένας AI agent θέλει να μετρήσει πιθανότητα επιτυχίας στα 56 kbit/s ή να γράψει στην I²C LCD, χωρίς να ξέρει εκ των προτέρων ποιος Node έχει ποια οθόνη. Το JSON περνά ως ένα argument (στο PowerShell περικλείεται σε μονά εξωτερικά εισαγωγικά):

```powershell
python tools/nlp_agent.py call --json '{"uid":"UID_NODE2","resource":"ml.link","action":"predict","rate_kbit":56}'
python tools/nlp_agent.py call --json '{"resource":"lcd.16x2","parameter0":2,"action":"text","line1":"AI AGENT","line2":"I2C DISPLAY"}'
python tools/nlp_agent.py call --json '{"resource":"lcd.16x2","parameter0":1,"action":"clock"}'
```

Το `parameter0=2` επιλέγει μόνο την έτοιμη I²C LCD, ενώ `1` την έτοιμη παράλληλη LCD. Αν υπάρχουν περισσότεροι αντίστοιχοι κόμβοι, το εργαλείο επιστρέφει τους κατάλληλους κόμβους και ζητά συγκεκριμένο UID. Για έλεγχο LED ή εργασίας peer, χρησιμοποίησε `uid`, `resource`, `action` και τις αντίστοιχες τυποποιημένες παραμέτρους. Το `schema` δίνει περιγραφές function calls για ενσωμάτωση σε εξωτερικό AI agent. Το νέο εργαλείο είναι deterministic adapter, όχι ενσωματωμένο LLM· δεν απαιτεί cloud ή API key.

## Δυαδικό πρωτόκολλο

`0x50 CAPS` χωρίς payload, απάντηση `0xD0` 18 bytes: status, schema, MCU, count, protocol major/minor, flags, reserved, Flash limit uint16, SRAM total uint16, static RAM uint16, stack gap uint16, D8 bit ticks uint16 (little-endian). `0x51 RESOURCE` payload index (1 byte), απάντηση `0xD1` με status/index/id/kind/flags/opcode/action-mask, param0/param1 uint16, name length και ASCII όνομα. Το UID/CRC διατηρείται στο κοινό πλαίσιο. Το σχήμα έχει version για συμβατότητα με μελλοντικές επεκτάσεις.

## Αρχές ασφάλειας λειτουργίας

Ο host ελέγχει την περιγραφή πριν καλέσει operation, μόνο υποστηριζόμενα opcodes/action-mask και συμβατό resource. Η τοπική firmware επικύρωση εξακολουθεί να είναι απαραίτητη. Τα application commands δεν είναι γενική γλώσσα αυθαίρετου κώδικα. Η αυθεντικοποίηση firmware είναι ξεχωριστή και ο προστατευμένος Stage 0 δεν τροποποιείται.

Δημιουργός: Georgios Kourtidis – From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.

## Πραγματικές δοκιμές

Αναγνώριση 3/3 MCU και 12/12 resources μέσω πραγματικής επικοινωνίας. I²C LCD 0x27 επιλέχθηκε χωρίς UID, η παράλληλη LCD αναγνωρίστηκε ξεχωριστά, ο Node1 δήλωσε μη διαμορφωμένη LCD. Ο agent απέρριψε αμφίσημη ή μη έτοιμη επιλογή και εκτέλεσε semantic TinyML 56 kbit/s με αποτέλεσμα 385‰. Η συσκευή παρέμεινε σε λειτουργία και το ρολόι επανήλθε.

## Υπηρεσία RTC στην 2.1.0

Ο κόμβος ανακοινώνει επιπλέον το resource `rtc.time`, kind 5. `parameter0` είναι η ποιότητα UTC, `parameter1=1` αν ανιχνεύθηκε φυσικό RTC. Η ανάγνωση status δεν αλλάζει το ημερολόγιο και επιλέγεται χωρίς UID αν υπάρχει μοναδικός κατάλληλος κόμβος. Η πραγματική αρχικοποίηση RTC είναι ρητή εντολή μόνο από τοπικό USB του φυσικού RTC, όχι αυτόματη ενέργεια του agent. Βλ. [RTC](RTC_GR.md).
