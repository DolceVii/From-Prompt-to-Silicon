# RTC I²C bus recovery tests

English | [Ελληνικά](RTC_RECOVERY_TESTS.md)


Compile both tests with MSVC C11 from the repository directory.

```
cl /std:c11 /W4 /WX /TC tests\test_twi_bus_clear.c
cl /std:c11 /W4 /WX /wd4244 /wd4267 /wd4146 /wd4310 /wd4459 /TC /Itests\fake_avr tests\test_rtc_recovery_integration.c
```

The first test uses the same bus-clear routine as the firmware, with a model of open-drain lines. The second includes the actual RTC driver source and simulates AVR registers. Neither test is an electrical measurement. The Python suite verifies decoding of the new diagnostic message without changing the existing messages.
