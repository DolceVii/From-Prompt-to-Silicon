# Προδιαγραφή NLP-BUS v0.49

[Πλήρης τεχνική αναφορά PDF](NLP_BUS_v049_Protocol_Reference_GR.pdf) και [επεξεργάσιμη πηγή](../PDF_Source/Protocol_GR.md). Μία γραμμή ανοικτής εκροής D8 και κοινό GND, 12 kbit/s. Πλαίσια v2 17 B, CRC16-CCITT (0x1021, αρχική τιμή 0xFFFF, MSB first, χωρίς τελική XOR). API batch 0x0900, feature mask 0x2EFFFFF. Για OTA χρησιμοποιείται το PACK8 με MAC64 και μονοτονικό counter, εφαρμογή μόνο. Ο bootloader απαιτεί ISP.
