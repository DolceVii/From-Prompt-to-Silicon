# NLP-BUS 2.1.0 — Όρια συγκριτικής αξιολόγησης

Δημιουργός: Georgios Kourtidis | From Prompt to Silicon

Η ίδια ηλεκτρική διάταξη χρησιμοποιήθηκε για τα πειράματα NLP-BUS. Οι παρακάτω τιμές των άλλων συστημάτων προέρχονται από τις δικές τους πηγές ή από προηγούμενα compile-only builds, όχι από εκτέλεση στην τρέχουσα διάταξη.

| Σύστημα | Πραγματικό πεδίο αντιστοίχισης | Όριο σύγκρισης |
|---|---|---|
| NLP-BUS v28 | Τρεις 16 MHz ATmega328P/PB, D8, 3,3 V pull-up, open drain, RTC, peer, SRAM, TinyML, OTA | Πραγματικά ελεγχόμενα αποτελέσματα ανά firmware, rate και workload. Δεν συνιστούν αναλογική πιστοποίηση ή καθολική υπεροχή. |
| PJON/PJDL SoftwareBitBang | Πολυκόμβια ημιαμφίδρομη επικοινωνία και software PHY· δημοσιευμένες ταχύτητες περίπου 1,97–3,34 kB/s διαφορετικών modes, όχι ίδιο application goodput | Το README της δεσμευμένης έκδοσης 2db76ac προτείνει pull-down και αναφέρει D10 για ATmega328PB. Το ίδιο reference source θέτει output mode και δημιουργεί ενεργό HIGH. Η υπάρχουσα διάταξη D8 με 3,3 V pull-up και 5 V AVR δεν είναι επιβεβαιωμένη για το reference PHY. Δεν εγκαταστάθηκε PJON ούτε μετρήθηκε φυσική ταχύτητα στο ίδιο hardware. |
| Firmata | Typed host↔microcontroller control, digital/analog I/O και capability queries | Η αντίστοιχη περίπτωση είναι host GPIO/serial, όχι multi-master autonomous peer/OTA ίδιου PHY. Δεν εκτελέστηκε Firmata στη συγκεκριμένη διάταξη. |
| Jacdac | Αυτοαναγνώριση και διαχείριση υπηρεσιών σε single-wire PHY | Διαφορετική αρχιτεκτονική, ηλεκτρική υλοποίηση και hardware. Δεν χρησιμοποιήθηκε ξένη ταχύτητα ως δική μας μέτρηση ή ισχυρισμός πρωτοτυπίας στην αναγνώριση. |

Οι προηγούμενες compile-only μετρήσεις περιέχονται στα δεδομένα NLP-BUS_Research_Results_20261226.json: StandardFirmata 13.156 B Flash/1.097 B static SRAM· PJON BlinkWithResponse receiver/transmitter 6.362/6.316 B Flash, 600 B static SRAM, NetworkAnalysis receiver/transmitter 3.486/7.242 B Flash, 415/922 B SRAM. Είναι επιμέρους παραδείγματα, όχι ισοδύναμα firmware χαρακτηριστικών. Δεν συγκρίνονται ευθέως με τα 23.562/23.616 B Flash και 1.540 B SRAM των v28 memory owners ή 21.092 B/1.631 B του trace Node3 σαν να έτρεχαν το ίδιο workload.

Ο ψηφιακός καταγραφέας διαθέτει ονομαστικό tick 62,5 ns στα 16 MHz και παρατηρεί ψηφιακές διελεύσεις κατωφλίου. Δεν μετρά τάση, αναλογικό rise time/overshoot, θόρυβο ή περιθώρια ΗΜΣ. Στην εξετασμένη διάταξη δεν υπήρχε συνδεδεμένο αναλογικό όργανο. Δεν γίνεται αλλαγή καλωδίωσης για να μετατραπεί η σύγκριση σε μη ισοδύναμη δοκιμή.

## Πηγές (αρχικές)

1. [PJON SoftwareBitBang, wiring, compatibility, performance](https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/README.md)
2. [PJON SoftwareBitBang reference implementation](https://github.com/gioblu/PJON/blob/2db76ac20be37072920ee2c533292465e07f60cf/src/strategies/SoftwareBitBang/SoftwareBitBang.h), συναρτήσεις send_frame, pulse και receive_response.
3. [Firmata core protocol](https://github.com/firmata/protocol/blob/master/protocol.md).
4. [Jacdac: Service-Based Prototyping of Embedded Systems, PLDI 2024](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/).
