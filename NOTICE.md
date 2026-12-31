# Αναφορά δημιουργού και πρωτότυπου έργου

[English](NOTICE_EN.md) | Ελληνικά

Δημιουργός και κάτοχος copyright: **Georgios Kourtidis (Γεώργιος Κουρτίδης)**.

Σε κάθε χρήση, παρουσίαση, επαναχρησιμοποίηση, αναδημοσίευση ή παράγωγο, να περιλαμβάνεται το όνομα και ο σύνδεσμος του έργου:

**Georgios Kourtidis – From Prompt to Silicon / NLP-BUS**  
https://github.com/DolceVii/From-Prompt-to-Silicon

Τα στοιχεία αναφοράς του έργου περιλαμβάνονται στο CITATION.cff. Η άδεια MIT παραμένει αμετάβλητη· υποχρεωτική είναι η διατήρηση της σημείωσης copyright και του πλήρους κειμένου της άδειας σύμφωνα με το LICENSE. Η εμφανής αναφορά στο όνομα και το URL ζητείται για την αναγνώριση και την παραπομπή στο πρωτότυπο έργο.
## Εξαρτήσεις και εργαλεία τρίτων

Η άδεια MIT αφορά τον κώδικα του NLP-BUS. Οι εξωτερικές βιβλιοθήκες και τα εργαλεία υπόκεινται στις δικές τους άδειες. Το ZIP δεν περιέχει εγκαταστάτες ή αντίγραφα Python, pySerial, AVR-GCC, AVRDUDE, Arduino IDE, MPLAB X ή drivers USB-UART. Τα HEX περιλαμβάνουν συνδεδεμένες ρουτίνες του AVR-LibC και του runtime του μεταγλωττιστή.

- [AVR-LibC 2.0.0, Modified BSD license](https://github.com/avrdudes/avr-libc/blob/avr-libc-2_0_0-release/LICENSE), το κείμενο αναπαράγεται παρακάτω για τα παραγόμενα firmware HEX.
- [GNU GCC Runtime Library Exception 3.1](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html), για τις αντίστοιχες ρουτίνες του runtime.
- [pySerial 3.5, BSD-3-Clause](https://github.com/pyserial/pyserial/blob/v3.5/LICENSE.txt), εξωτερική εξάρτηση Python.
- [Python, PSF license](https://docs.python.org/3/license.html), εξωτερικό περιβάλλον εκτέλεσης.
- [AVRDUDE, GPL license](https://github.com/avrdudes/avrdude/blob/main/COPYING), εξωτερικό εργαλείο προγραμματισμού.
- [MPLAB X](https://www.microchip.com/en-us/tools-resources/microcontroller-microprocessor-tools/integrated-development-environments/mplab-x-ide), εργαλείο εξομοίωσης και ελέγχου, δεν αναδιανέμεται.
- FTDI, WCH, Microchip, Arduino και λοιπές εμπορικές επωνυμίες αναφέρονται αποκλειστικά για τεχνική ταυτοποίηση· δεν υποδηλώνουν συνεργασία ή έγκριση του έργου.

### AVR-LibC 2.0.0 — κείμενο άδειας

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

Πρόσθετα εργαλεία της πειραματικής αναφοράς: Matplotlib (διαγράμματα), ReportLab και PyMuPDF (PDF), Python standard library (συντήρηση και ανάλυση), Microsoft C/C++ Build Tools (μονάδες ελέγχου C). Δεν περιλαμβάνονται τρίτα εκτελέσιμα εργαλεία στο πακέτο· χρησιμοποιούνται σύμφωνα με τις αντίστοιχες άδειες. Βιβλιογραφία και σύνδεσμοι στο README.
