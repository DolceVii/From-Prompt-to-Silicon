# Αναφορά πρώτου build

[English](BUILD_TEST_EN.md) | Ελληνικά

- 12 kbit/s, 16 MHz, χωρίς χρήση παλιού κώδικα.
- Node1 PB: 2.526 bytes Flash, 191 bytes στατική SRAM.
- Node2 P: 2.448 bytes Flash, 191 bytes στατική SRAM.
- Node3 PB: 2.524 bytes Flash, 191 bytes στατική SRAM.
- Μεταγλώττιση όλων με -Wall -Wextra -Werror: επιτυχής.
- Python unit tests, έξι κατευθύνσεις και συσχέτιση PING/PONG: 2/2 επιτυχείς με συνθετικά δεδομένα.
- Δεν επαληθεύτηκε σε πραγματικό δίαυλο ακόμη. Δεν έγινε καμία εγγραφή Flash, EEPROM, fuse ή lock bit.
