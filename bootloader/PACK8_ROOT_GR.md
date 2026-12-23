# PACK8 root v0.49 — 12 kbit/s

Ο `pack8_verify_fix_fixed12.c` είναι η διορθωμένη εργαστηριακά επαληθευμένη έκδοση σταθερού ρυθμού 12 kbit/s. Ο `pack8_verify_fix.c` είναι η έκδοση 8 kbit/s που έχει επαληθευτεί offline. Ο νέος comparator κάνει ξεχωριστή πραγματική ανάγνωση Flash με volatile LPM πριν και μετά την εγγραφή SPM. Ο bootloader προστατεύεται με BLB11. Η OTA αντικαθιστά μόνο την εφαρμογή (0x0000–0x6FFF), όχι τον bootloader.

Ο root απαιτεί εξατομικευμένο 16-byte κλειδί, ήδη ασφαλώς συσχετισμένο με την EEPROM και το UID της συσκευής. Το κλειδί δεν πρέπει να εισαχθεί στο GitHub ή σε δημόσια αρχεία. Η μεταγλώττιση πρέπει να γίνει σε ιδιωτικό μη συγχρονιζόμενο φάκελο με `key.h` (ορισμός NLP_KEY_BYTES), αντίγραφα των τεσσάρων αρχείων source και το εργαλείο AVR 7.3.0. Η εντολή χρησιμοποιεί `-mmcu=atmega328p` ή `-mmcu=atmega328pb`, και τις ακριβείς επιλογές:

```
-Os -flto -mcall-prologues -mrelax -fno-ipa-cp -fno-tree-scev-cprop -fno-tree-ter -fno-tree-fre -fno-tree-coalesce-vars -DNLP_PHY_DIV=8 -DF_CPU=16000000UL -ffunction-sections -fdata-sections -nostartfiles -Wl,--gc-sections,--section-start=.text=0x7000,-u,__do_copy_data,-u,__do_clear_bss,-e,__vectors
```

Το `NLP_PHY_DIV=8` διατηρείται ακριβώς όπως στη δοκιμασμένη μεταγλώττιση, ενώ η συνάρτηση χρονισμού του συγκεκριμένου fixed12 C χρησιμοποιεί 12. Αρχεία εισόδου: `pack8_verify_fix_fixed12.c polling_start.S`. Απαιτείται έλεγχος `.text` + `.data` = 3.982 B, origin 0x7000, διακριτές δύο κλήσεις `pageEqual` και LPM στην αποσυναρμολόγηση. Πριν από ISP απαιτείται διπλή ανεξάρτητη ανάγνωση Flash/EEPROM, επαλήθευση ταυτότητας και fuses, αρχικό και τελικό byte-for-byte readback και επαλήθευση lock. Η αλλαγή bootloader δεν γίνεται μέσω OTA.

Ο host `packed8_host.py` υλοποιεί τις αυθεντικοποιημένες σελίδες, `packed_uart_exchange.py` τη UART μεταφορά και `local_entry.py` την αυθεντικοποιημένη τοπική είσοδο. Ο πλήρης οδηγός πρωτοκόλλου v0.45 παραμένει ιστορικό τεκμήριο. Η έκδοση 12 kbit/s δεν έχει δυναμική εναλλαγή με 8 kbit/s.
