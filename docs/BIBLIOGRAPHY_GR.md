# Βιβλιογραφία NLP-BUS

[English](BIBLIOGRAPHY_EN.md) | Ελληνικά


1. Microchip/Atmel, [ATmega328P Datasheet, Boot Loader Support](https://ww1.microchip.com/downloads/en/DeviceDoc/Atmel-7810-Automotive-Microcontrollers-ATmega328P_Datasheet.pdf#page=229).
2. Microchip, [ATmega328PB Datasheet](https://ww1.microchip.com/downloads/aemDocuments/documents/MCU08/ProductDocuments/DataSheets/40001906C.pdf), και [Unique device serial number](https://onlinedocs.microchip.com/oxy/GUID-CBDC1838-0100-4F26-A45A-134958193C3B-en-US-4/GUID-6D4BB10B-985D-4E72-B3CE-B759DD89B4FA.html).
3. Microchip, [AVR109: Self Programming](https://ww1.microchip.com/downloads/en/Appnotes/doc1644.pdf).
4. ISO/IEC, [29192-6:2019 Lightweight cryptography: Message authentication codes](https://www.iso.org/standard/71116.html).
5. MCUboot, [Design documentation](https://docs.mcuboot.com/design) και [serial recovery](https://docs.mcuboot.com/serial_recovery.html), ως σχεδιαστική αναφορά, όχι ως εξάρτηση.
6. Microchip, [CAN fundamentals](https://developerhelp.microchip.com/xwiki/bin/view/applications/can/overview/fundamentals/) και [LIN responder overview](https://onlinedocs.microchip.com/oxy/GUID-B7666D4F-36FA-49F5-A6B9-6E459341A91F-en-US-2/index.html?contextId=LIN-RESPONDER-GETTING-STARTED), ως αναφορές για κοινό μέσο και ανάκτηση επικοινωνίας.
7. WCH, [CH340 USB-UART](https://www.wch.cn/products/CH340.html).
8. FTDI, [FT232R USB-UART Datasheet](https://www.ftdichip.com/Support/Documents/DataSheets/ICs/DS_FT232R_V212.pdf), [Virtual COM Port (VCP) drivers](https://ftdichip.com/drivers/vcp-drivers/).


9. Hitachi, [HD44780U (LCD-II) datasheet](https://cdn.sparkfun.com/assets/9/5/f/7/b/HD44780.pdf), τεκμηρίωση του κατασκευαστή.
10. Texas Instruments, [PCF8574 I²C I/O expander datasheet](https://www.ti.com/lit/ds/symlink/pcf8574.pdf).
11. NXP, [UM10204 I²C-bus specification and user manual](https://www.nxp.com/docs/en/user-guide/UM10204.pdf).
12. N. Mouha et al., [Chaskey: An Efficient MAC Algorithm for 32-bit Microcontrollers](https://lirias.kuleuven.be/71599), 2014, N. Mouha, [Chaskey-12, status update](https://eprint.iacr.org/2015/1182.pdf), 2015.
13. NIST, [FIPS 197 AES](https://csrc.nist.gov/pubs/fips/197/final), [SP 800-38B CMAC](https://csrc.nist.gov/pubs/sp/800/38/b/upd1/final), για τη σύγκριση και τις δοκιμές AES-CMAC.
14. CRC RevEng, [Catalogue of CRC algorithms: CRC-16/IBM-3740 (CCITT-FALSE)](https://reveng.sourceforge.io/crc-catalogue/16.htm), παράμετροι CRC-16.
15. D. R. Cox, [The Regression Analysis of Binary Sequences](https://doi.org/10.1111/j.2517-6161.1958.tb00292.x), 1958, στατιστική αναφορά για το μοντέλο πρόβλεψης.

### Εξαρτήσεις και εργαλεία

16. [GNU AVR-GCC](https://gcc.gnu.org/) και [AVR-LibC 2.0.0](https://github.com/avrdudes/avr-libc/tree/avr-libc-2_0_0-release), μεταγλώττιση και runtime AVR.
17. [AVRDUDE](https://github.com/avrdudes/avrdude) και [Arduino as ISP](https://docs.arduino.cc/built-in-examples/arduino-isp/ArduinoISP), αρχική εγκατάσταση.
18. [Python](https://docs.python.org/3/) και C. Liechti, [pySerial](https://github.com/pyserial/pyserial), επικοινωνία και εργαλεία host.
19. Microchip, [MPLAB X Simulator](https://developerhelp.microchip.com/xwiki/bin/view/software-tools/ides/x/debugging/simulator/), εξομοίωση AVR.

Οι άδειες των βιβλιοθηκών και των εργαλείων διατηρούνται. Βλέπε [NOTICE.md](../NOTICE.md).

### Συναφείς εργασίες (αναφορές σύγκρισης, όχι εξαρτήσεις)

20. T. Ball et al., [Jacdac: Service-Based Prototyping of Embedded Systems](https://www.microsoft.com/en-us/research/publication/jacdac-pldi2024/), PLDI 2024.
21. [PJON](https://github.com/gioblu/PJON), λογισμικό multi-master single-wire δικτύων.
22. [Firmata protocol](https://github.com/firmata/protocol), επικοινωνία host-MCU και αναγνώριση δυνατοτήτων.
23. W3C, [Web of Things Thing Description 1.1](https://www.w3.org/TR/wot-thing-description/), περιγραφή συσκευών.
24. H. Ren, D. Anicic, T. A. Runkler, [TinyOL: TinyML with Online-Learning on Microcontrollers](https://arxiv.org/abs/2103.08295), 2021.
25. [TDMiL: Tiny Distributed Machine Learning for Microcontroller-Based Interconnected Devices](https://ieeexplore.ieee.org/document/10745482/), και [Decentralized Distributed Sequential Neural Networks Inference on Low-Power Microcontrollers](https://www.mdpi.com/1424-8220/25/15/4595).
26. L. Harms, C. Richter, O. Landsiedel. [Grace: Low-cost time-synchronized GPIO tracing for IoT testbeds](https://doi.org/10.1016/j.comnet.2023.109746), Computer Networks 228 (2023), 109746. [DCOSS 2022, 9-16](https://doi.org/10.1109/DCOSS54816.2022.00013).

Περισσότερα: [Έρευνα bootloader και πρωτοκόλλων](BOOTLOADER_RESEARCH_GR.md).

27. Microchip, [Timer1 Input Capture Interrupt](https://onlinedocs.microchip.com/oxy/GUID-93DE33AC-A8E1-4DD9-BDA3-C76C7CB80969-en-US-2/GUID-02F9F4F0-0467-4D39-8374-F896EB1E6C87.html), [ATmega328PB Using the Input Capture Unit](https://onlinedocs.microchip.com/oxy/GUID-0EC909F9-8FB7-46B2-BF4B-05290662B5C3-en-US-12.1.1/GUID-A55E12E2-5F05-4C0F-A588-BF0347326DEE.html).
28. [sigrok-pico](https://github.com/pico-coder/sigrok-pico), συναφές έργο λογικής καταγραφής.
29. [ReportLab](https://www.reportlab.com/docs/reportlab-userguide.pdf), [PyMuPDF](https://pymupdf.readthedocs.io/), εργαλεία παραγωγής και ελέγχου PDF.

30. Analog Devices, [DS3231 Datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/ds3231.pdf).
31. M. Maróti et al., [The Flooding Time Synchronization Protocol](https://graphics.stanford.edu/courses/cs321/Private/Readings/Maroti_M_11_3_2004_The_Floodi.pdf), SenSys 2004.
32. J. Elson et al., [Fine-Grained Network Time Synchronization using Reference Broadcasts](https://www.usenix.org/conference/osdi-02/fine-grained-network-time-synchronization-using-reference-broadcasts), OSDI 2002.
33. AUTOSAR, [Time Synchronization over CAN](https://www.autosar.org/fileadmin/standards/R21-11/CP/AUTOSAR_SWS_TimeSyncOverCAN.pdf), R21-11.
34. M. Gergeleit, H. Streich, [Distributed High-Resolution Real-Time Clock using CAN](https://can-cia.org/fileadmin/cia/documents/proceedings/1994_gergeleit.pdf), 1994.
35. K. Srinivasan et al., [The β-factor](https://sing.stanford.edu/site/assets/publications/sensys08srinivasan.pdf), SenSys 2008.
36. J. Wen et al., [Link Quality Estimation Model](https://www.rn.inf.tu-dresden.de/uploads/Publikationen/ICC2014final.pdf), ICC 2014.
37. [P²IT: Predicting Packet Interarrival Time](https://tns.thss.tsinghua.edu.cn/sun/publications/2013.15.pdf), IEEE MASS 2013.
38. J. Gama et al., [On evaluating stream learning algorithms](https://doi.org/10.1007/s10994-012-5320-9), 2013.
39. [Matplotlib](https://matplotlib.org/stable/), διαγράμματα, και [Microsoft C/C++ Build Tools](https://learn.microsoft.com/en-us/cpp/build/building-on-the-command-line?view=msvc-170), τοπικοί έλεγχοι C.

## Συμπληρωματικές πρωτογενείς πηγές ελέγχου πρωτοτυπίας

- [Jacdac PADAUK](https://github.com/microsoft/jacdac-padauk)
- [Bosse, PLX (2026)](https://doi.org/10.3390/a19060445)
- [Bolat et al., DDSNN (2025)](https://doi.org/10.3390/s25154595)
- [PuneCon 2024](https://doi.org/10.1109/PuneCon63413.2024.10895526)
- [TDMiL (IEEE)](https://ieeexplore.ieee.org/document/10745482/)
- [SOS (MobiSys 2005)](https://static.usenix.org/events/mobisys05/tech/full_papers/han/han_html/index.html)
- [US20010052056A1](https://patents.google.com/patent/US20010052056A1/en)
- [US10031790B1](https://patents.google.com/patent/US10031790B1/en)
- [US20150067119A1](https://patents.google.com/patent/US20150067119A1/en)
- [US5579299A](https://patents.google.com/patent/US5579299A/en)
- [US20080256526A1](https://patents.google.com/patent/US20080256526A1/en)
- [US5517015A](https://patents.google.com/patent/US5517015A/en)

## Ψηφιακή παρατήρηση Flipper και προέλευση λογισμικού

40. Flipper Devices, [μορφή εξωτερικής εφαρμογής FAP](https://developer.flipper.net/flipperzero/doxygen/apps_on_sd_card.html), [firmware 1.5.1](https://github.com/flipperdevices/flipperzero-firmware/tree/1.5.1) και [uFBT](https://github.com/flipperdevices/flipperzero-ufbt).
41. STMicroelectronics, [RM0434, εγχειρίδιο αναφοράς STM32WB](https://www.st.com/resource/en/reference_manual/rm0434-stm32wb-series-advanced-armbased-32bit-mcus-stmicroelectronics.pdf), καταγραφή ακμών μέσω χρονιστή και DMA, και [UM2442, οδηγοί STM32WB HAL και χαμηλού επιπέδου](https://www.st.com/resource/en/user_manual/um2442-description-of-stm32wb-hal-and-lowlayer-drivers-stmicroelectronics.pdf).
42. [NLP-BUS Analyzer](../experiments/flipper-analyzer/README.md), υλοποίηση, παρατηρήσεις πλαισίων και πρωτότυπα πειραματικά τεκμήρια.
43. [Άδειες και προέλευση](../NOTICE.md), [στοιχεία αναφοράς](../CITATION.cff) και [ευρετήριο πειραμάτων](EVIDENCE_INDEX_GR.md).
