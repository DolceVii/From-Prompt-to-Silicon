# NLP-BUS v0.9 | Γρήγορη εκκίνηση

1. Χρησιμοποιήστε ATmega328P ή ATmega328PB με την αντίστοιχη εφαρμογή Agent IO v0.9 και τον συμβατό, τοπικά προγραμματισμένο bootloader στα 8 kbit/s. Ο πλήρης [οδηγός εγκατάστασης](BUILD_GR.md) εξηγεί το κλειδί, το ISP και το OTA. Ο πειραματικός bootloader οκτώ bytes δεν είναι μέρος αυτής της εγκατάστασης.
2. Συνδέστε το γνωστό, κατάλληλα τροφοδοτούμενο hardware στον κοινό δίαυλο D8/GND με συμβατές ηλεκτρικές στάθμες και κατάλληλο pull-up. Ένας κόμβος λειτουργεί ως USB gateway στα 115200 baud.
3. Εγκαταστήστε τις εξαρτήσεις Python και ανακαλύψτε τους κόμβους:

```powershell
py -m pip install -r requirements.txt
py nlp_agent.py --port COMx discover
py nlp_io.py --port COMx --node 2 resources
```

Αντικαταστήστε τα ενδεικτικά ID και την COM. Ελέγξτε την πραγματική API και τις αναφερόμενες δυνατότητες· ο χάρτης ελεύθερων ακροδεκτών δεν πιστοποιεί τη φυσική καλωδίωση. Απαιτείται v0.9 στον gateway και στόχο για τις νέες batch συναλλαγές, αλλιώς παρέχεται η συμβατή παλαιά διαδρομή.

## Πραγματικές δοκιμές

Για γνωστή ασφαλή I²C σύνδεση A4/A5:

```powershell
py examples/i2c_discovery.py --port COMx --nodes 1 2 3 --allow-write
py examples/batch_benchmark.py --port COMx --bridge 3 --node 2 --i2c-node 2 --mode both --allow-write
```

Το ACK δεν αναγνωρίζει από μόνο του μοντέλο περιφερειακού. Για επιβεβαιωμένες LCD 16×2 όπως στον [οδηγό Agent IO](AGENT_IO_v09.md):

```powershell
py examples/batch_lcd_clock.py --port COMx --bridge 3 --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

Η επιλογή άδειας εγγραφής ισχύει μόνο σε ελεγμένη καλωδίωση. Μην οδηγείτε τυχαίους ακροδέκτες. Μόνο ένας client χρησιμοποιεί τη σειριακή σύνδεση κάθε φορά.

## AI agent / MCP

Ο [οδηγός MCP](INVENTORY_MCP.md) περιγράφει το τοπικό εργαλείο και την εκκίνηση για συμβατό AI host. Χωρίς ρητή άδεια, η προεπιλογή είναι απογραφή πόρων. Ο πραγματικός AI agent διαλέγει από τα διαθέσιμα εργαλεία, όχι από αυθαίρετες εντολές προς pins.

Για Windows ανοίξτε το `studio/INSTALL.cmd` και ακολουθήστε το [εγχειρίδιο Agent Studio](../studio/README_STUDIO_GR.md). Δεν διανέμεται τοπικό μοντέλο ή API key. Ένας υπάρχων βοηθός με πρόσβαση στον υπολογιστή μπορεί να χρησιμοποιήσει το MCP χωρίς ξεχωριστή λήψη μοντέλου, όπως έγινε με το Dot στον πάγκο. Η αυτόνομη εφαρμογή Studio απαιτεί ρυθμισμένη συμβατή υπηρεσία μοντέλου.

## Δοκιμές χωρίς hardware

```powershell
py -m unittest discover -s tests
py -m unittest discover -s studio/tests
```

Δείτε [πραγματικές μετρήσεις](BENCH_V09_GR.md), [εγχειρίδιο PDF](NLP_BUS_v09_Manual_GR.pdf) και [τεχνική προδιαγραφή PDF](NLP_BUS_v09_Protocol_Reference_GR.pdf).
