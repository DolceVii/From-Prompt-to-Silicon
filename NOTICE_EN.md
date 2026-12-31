# Attribution and original work

English | [Ελληνικά](NOTICE.md)


Author and copyright holder: **Georgios Kourtidis (Γεώργιος Κουρτίδης)**.

For use, presentation, reuse, redistribution or derivative work, include the author and project URL:

**Georgios Kourtidis, From Prompt to Silicon / NLP-BUS**  
https://github.com/DolceVii/From-Prompt-to-Silicon

For publications, see CITATION.cff. The MIT license remains unchanged. The copyright notice and complete license text must be retained as specified in LICENSE. Visible attribution of the author and project URL is requested to acknowledge and cite the original work.

## Third-party dependencies and tools

The MIT license applies to the NLP-BUS code. External libraries and tools have their own licensing terms. The ZIP does not contain installers or copies of Python, pySerial, AVR-GCC, AVRDUDE, Arduino IDE, MPLAB X or USB-UART drivers. The HEX images include linked AVR-LibC and compiler runtime routines.

- [AVR-LibC 2.0.0, Modified BSD license](https://github.com/avrdudes/avr-libc/blob/avr-libc-2_0_0-release/LICENSE), reproduced below for the resulting firmware HEX files.
- [GNU GCC Runtime Library Exception 3.1](https://gcc.gnu.org/onlinedocs/libstdc++/manual/license.html), for the corresponding runtime routines.
- [pySerial 3.5, BSD-3-Clause](https://github.com/pyserial/pyserial/blob/v3.5/LICENSE.txt), external Python dependency.
- [Python, PSF license](https://docs.python.org/3/license.html), external runtime.
- [AVRDUDE, GPL license](https://github.com/avrdudes/avrdude/blob/main/COPYING), external programming tool.
- [MPLAB X](https://www.microchip.com/en-us/tools-resources/microcontroller-microprocessor-tools/integrated-development-environments/mplab-x-ide), simulation and verification tool, not redistributed.
- FTDI, WCH, Microchip, Arduino and other commercial names are used solely for technical identification. No partnership or endorsement is implied.

### AVR-LibC 2.0.0 license text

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

Other tools used for the experimental report include Matplotlib (plots), ReportLab and PyMuPDF (PDF), the Python standard library (analysis and maintenance), and Microsoft C/C++ Build Tools (C test suites). Third-party executables are not included in the package. They are used under their respective licenses. See the bibliography and project README.
