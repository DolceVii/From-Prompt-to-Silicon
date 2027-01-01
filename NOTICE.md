# Αναφορά δημιουργού και πρωτότυπου έργου

[English](NOTICE_EN.md) | Ελληνικά

Δημιουργός και κάτοχος copyright: **Georgios Kourtidis (Γεώργιος Κουρτίδης)**.

Για αναφορά στο πρωτότυπο έργο χρησιμοποιούνται το όνομα του δημιουργού και ο σύνδεσμος:

**Georgios Kourtidis: From Prompt to Silicon / NLP-BUS**  
https://github.com/DolceVii/From-Prompt-to-Silicon

Τα στοιχεία αναφοράς του έργου περιλαμβάνονται στο CITATION.cff. Η άδεια MIT παραμένει αμετάβλητη, υποχρεωτική είναι η διατήρηση της σημείωσης copyright και του πλήρους κειμένου της άδειας σύμφωνα με το LICENSE. Η εμφανής αναφορά στο όνομα και το URL ζητείται για την αναγνώριση και την παραπομπή στο πρωτότυπο έργο.
## Πεδίο άδειας και παραπομπές

Η άδεια MIT καλύπτει το πρωτότυπο λογισμικό και τη συνοδευτική τεκμηρίωση του έργου, σύμφωνα με το αρχικό κείμενο LICENSE. Τα πρωτότυπα δημόσια ερευνητικά δεδομένα, διαγράμματα, σχήματα, φωτογραφίες, βίντεο και στιγμιότυπα του Γεωργίου Κουρτίδη διατίθενται με [Creative Commons Αναφορά Δημιουργού 4.0 Διεθνές (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Περιλαμβάνεται το [πλήρες κείμενο της άδειας](licenses/CC-BY-4.0.txt). Η άδεια καλύπτει τα πρωτότυπα πειραματικά τεκμήρια των αρχείων μετρήσεων CSV και JSON στο docs/, τις μετρήσεις εκπαίδευσης στο ml/, τα πρωτότυπα σχήματα στο docs/, το υλικό στο docs/media/ και στα experiments/flipper-analyzer/data/ και media/, καθώς και τα πρωτότυπα σχήματα και δεδομένα του δημιουργού στα δημόσια PDF. Δεν καλύπτει λογισμικό, γραφικά, γραμματοσειρές, εμπορικά σήματα, διεπαφές ή άλλο υλικό τρίτων για το οποίο ο δημιουργός δεν κατέχει δικαιώματα. Οι υφιστάμενες άδειες MIT παραμένουν σε ισχύ. Η επαναχρησιμοποίηση με CC BY 4.0 απαιτεί αναφορά στον δημιουργό, σύνδεσμο προς την άδεια και επισήμανση τυχόν αλλαγών. Η αναφορά περιλαμβάνει τον Γεώργιο Κουρτίδη, το From Prompt to Silicon / NLP-BUS, το σχετικό αρχείο ή πείραμα και την αναθεώρηση Git. Για επιστημονική αναφορά υπάρχουν τα [στοιχεία CITATION.cff](CITATION.cff), το [ευρετήριο τεκμηρίων](docs/EVIDENCE_INDEX_GR.md) και η [βιβλιογραφία](docs/BIBLIOGRAPHY_GR.md). Η παραπομπή σε αποτέλεσμα προσδιορίζει την ακριβή αναθεώρηση Git και το πείραμα ή αρχείο.

## Εξαρτήσεις και εργαλεία τρίτων

Η άδεια MIT αφορά τον κώδικα του NLP-BUS. Οι εξωτερικές βιβλιοθήκες και τα εργαλεία υπόκεινται στις δικές τους άδειες. Το ZIP δεν περιέχει εγκαταστάτες ή αντίγραφα Python, pySerial, AVR-GCC, AVRDUDE, Arduino IDE, MPLAB X ή drivers USB-UART. Τα HEX περιλαμβάνουν συνδεδεμένες ρουτίνες του AVR-LibC και του runtime του μεταγλωττιστή.

- [AVR-LibC 2.0.0, Modified BSD license](https://github.com/avrdudes/avr-libc/blob/avr-libc-2_0_0-release/LICENSE), το κείμενο αναπαράγεται παρακάτω για τα παραγόμενα firmware HEX.
- [GNU GCC Runtime Library Exception 3.1](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html), για τις αντίστοιχες ρουτίνες του runtime.
- [pySerial 3.5, BSD-3-Clause](https://github.com/pyserial/pyserial/blob/v3.5/LICENSE.txt), εξωτερική εξάρτηση Python.
- [Python, PSF license](https://docs.python.org/3/license.html), εξωτερικό περιβάλλον εκτέλεσης.
- [AVRDUDE, GPL license](https://github.com/avrdudes/avrdude/blob/main/COPYING), εξωτερικό εργαλείο προγραμματισμού.
- [MPLAB X](https://www.microchip.com/en-us/tools-resources/microcontroller-microprocessor-tools/integrated-development-environments/mplab-x-ide), εργαλείο εξομοίωσης και ελέγχου, δεν αναδιανέμεται.
- FTDI, WCH, Microchip, Arduino και λοιπές εμπορικές επωνυμίες αναφέρονται αποκλειστικά για τεχνική ταυτοποίηση, δεν υποδηλώνουν συνεργασία ή έγκριση του έργου.

### AVR-LibC 2.0.0: κείμενο άδειας

```text
The contents of avr-libc are licensed with a Modified BSD License.

All of this is supposed to be Free Software, Open Source, DFSG-free,
GPL-compatible, and OK to use in both free and proprietary applications.

See the license information in the individual source files for details.

Additions and corrections to this file are welcome.

*******************************************************************************
Portions of avr-libc are Copyright (c) 1999-2010
Keith Gudger,
Bjoern Haase,
Steinar Haugen,
Peter Jansen,
Reinhard Jessich,
Magnus Johansson,
Artur Lipowski,
Marek Michalkiewicz,
Colin O'Flynn,
Bob Paddock,
Reiner Patommel,
Michael Rickman,
Theodore A. Roth,
Juergen Schilling,
Philip Soeberg,
Anatoly Sokolov,
Nils Kristian Strom,
Michael Stumpf,
Stefan Swanepoel,
Eric B. Weddington,
Joerg Wunsch,
Dmitry Xmelkov,
The Regents of the University of California.
All rights reserved.

   Redistribution and use in source and binary forms, with or without
   modification, are permitted provided that the following conditions are met:

   * Redistributions of source code must retain the above copyright
     notice, this list of conditions and the following disclaimer.

   * Redistributions in binary form must reproduce the above copyright
     notice, this list of conditions and the following disclaimer in
     the documentation and/or other materials provided with the
     distribution.

   * Neither the name of the copyright holders nor the names of
     contributors may be used to endorse or promote products derived
     from this software without specific prior written permission.

   THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
   AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
   IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
   ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE
   LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
   CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
   SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
   INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
   CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
   ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
   POSSIBILITY OF SUCH DAMAGE.

*******************************************************************************
```

Πρόσθετα εργαλεία της πειραματικής αναφοράς: Matplotlib (διαγράμματα), ReportLab και PyMuPDF (PDF), Python standard library (συντήρηση και ανάλυση), Microsoft C/C++ Build Tools (μονάδες ελέγχου C). Δεν περιλαμβάνονται τρίτα εκτελέσιμα εργαλεία στο πακέτο, χρησιμοποιούνται σύμφωνα με τις αντίστοιχες άδειες. Βιβλιογραφία και σύνδεσμοι στο README.

## Παρατηρητής Flipper και παραγωγή αναφορών

- Το [Flipper Zero firmware 1.5.1](https://github.com/flipperdevices/flipperzero-firmware/tree/1.5.1), με [άδεια GPL-3.0](https://github.com/flipperdevices/flipperzero-firmware/blob/1.5.1/LICENSE), και το [uFBT](https://github.com/flipperdevices/flipperzero-ufbt) (GPL-3.0) παρέχουν το SDK και το περιβάλλον μεταγλώττισης. Ο πρωτότυπος πηγαίος κώδικας NLP-BUS Analyzer διατηρεί την άδεια MIT. Το FAP χρησιμοποιεί τις διεπαφές της συσκευής και τα headers χαμηλού επιπέδου STM32. Δεν διανέμεται πλήρες αντίγραφο του firmware ή του SDK του Flipper.
- STMicroelectronics STM32WB HAL/LL, BSD-3-Clause, [πηγαίος κώδικας](https://github.com/STMicroelectronics/stm32wbxx-hal-driver) και [πλήρες κείμενο άδειας](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/licenses/STM32WB-LICENSE.txt). Η άδεια ισχύει και για τμήματα των headers που ενσωματώνονται κατά τη μεταγλώττιση.
- Η [άδεια Matplotlib](https://matplotlib.org/stable/project/license.html), η [άδεια BSD του ReportLab](https://docs.reportlab.com/developerfaqs/) και οι [όροι PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html) (AGPL ή εμπορική άδεια) αφορούν τα αντίστοιχα εξωτερικά εργαλεία, όχι τις πρωτότυπες πειραματικές μετρήσεις.
- Οι αναφορές περιέχουν ενσωματωμένες γραμματοσειρές Liberation Serif, Sans και Mono 2.1.5 (SIL OFL 1.1, [πλήρης άδεια](https://github.com/DolceVii/From-Prompt-to-Silicon/blob/main/licenses/Liberation-OFL.txt)). Οι ιστορικές σελίδες PDF περιέχουν επίσης Times New Roman 7.13 (Microsoft/Monotype, σημαία ενσωμάτωσης 8 για επεξεργασία εγγράφου). Ισχύουν οι [όροι ενσωμάτωσης σε έγγραφα της Microsoft](https://learn.microsoft.com/en-us/typography/fonts/font-faq). Δεν παρέχονται οι γραμματοσειρές ως αυτοτελή αρχεία λήψης.

Οι επιστημονικές εργασίες, τα πρότυπα και τα datasheets της βιβλιογραφίας αποτελούν πηγές αναφοράς, όχι συστατικά λογισμικού ή υλικό που αδειοδοτείται από το NLP-BUS.
