# First build report

English | [Ελληνικά](BUILD_TEST_GR.md)

- 12 kbit/s, 16 MHz, without reuse of previous code.
- Node1 PB: 2,526 bytes Flash, 191 bytes static SRAM.
- Node2 P: 2,448 bytes Flash, 191 bytes static SRAM.
- Node3 PB: 2,524 bytes Flash, 191 bytes static SRAM.
- All builds with -Wall -Wextra -Werror succeeded.
- Python unit tests, six directions and PING/PONG correlation: 2/2 passed with synthetic data.
- The system has not yet been verified on a physical bus. No Flash, EEPROM, fuse or lock bit programming was performed.
