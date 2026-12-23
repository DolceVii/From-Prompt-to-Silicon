# Οδηγίες v0.49 (εργαστηριακά επαληθευμένη έκδοση)

Οι έτοιμες εικόνες είναι μόνο εφαρμογή: επιλέξτε `firmware/size_compact_peer_agent_12k/application.hex` για ATmega328P και `firmware/pb_size_compact_peer_agent_12k/application.hex` για ATmega328PB. Κοινός ρυθμός 12 kbit/s σε **όλους** τους κόμβους. Η προηγούμενη εγκατάσταση στα 8 kbit/s δεν επικοινωνεί με τη νέα στο ίδιο bus. Η πρώτη εγκατάσταση του αντίστοιχου PACK8 root απαιτεί ISP. Δεν περιλαμβάνεται καθολικό κλειδί ή προγραμματισμένο bootloader.

## Αναπαραγωγή εφαρμογής
Arduino AVR core 1.8.8, AVR-GCC 7.3.0-atmel3.6.1-arduino7, 16 MHz, PowerShell:

```powershell
$env:NLP_MASTER_ONLY='1'
$env:NLP_SWEEP_FLAGS='-fipa-pta -fno-partial-inlining -fno-ipa-sra'
$avr="$HOME\AppData\Local\Arduino15\packages\arduino\tools\avr-gcc\7.3.0-atmel3.6.1-arduino7\bin"
$core="$HOME\AppData\Local\Arduino15\packages\arduino\hardware\avr\1.8.8"
python nlp_build.py size_compact_peer_agent_12k --avr $avr --core $core --peer-pin 9 --out build/p12
python nlp_build.py pb_size_compact_peer_agent_12k --avr $avr --core $core --peer-pin 9 --out build/pb12
python verify_release_images.py
```

Οι δύο επιλογές `_8k` αναπαράγουν τις εικόνες εφαρμογής v0.49 στα 8 kbit/s. Ο ρυθμός του bootloader πρέπει να συμφωνεί. Για τη δοκιμή των 12 kbit/s απαιτούνται καταγεγραμμένες ταυτότητες MCU, σωστό GND και pull-up 3,3 V. Η εγκατάσταση είναι εξατομικευμένη, με προστατευμένη EEPROM. Δεν κάνετε εγγραφή σε άγνωστο κόμβο ή αλλαγή fuses χωρίς ανεξάρτητο backup.

Το `nlp_agent.py` και το `nlp_compact_usb.py` της έκδοσης αναγνωρίζουν 12 kbit/s. Οι παλιότεροι host parsers δεν το αναγνωρίζουν.
