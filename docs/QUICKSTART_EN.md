# NLP-BUS v0.8 Agent IO – Quick start

## Requirements

- ATmega328P or ATmega328PB board with the matching **Agent IO v0.8** application and compatible, locally provisioned 8 kbit/s NLP-BUS bootloader.
- USB serial gateway (115200 baud), shared D8 signal line with a suitable external pull-up, common GND, correct power and voltage levels for your hardware.
- Python 3 and `pyserial` (see `requirements.txt`). Run commands from the repository root.

For a new board, follow [Build and local key provisioning (Greek)](BUILD_GR.md) and the [v0.8 user manual](NLP_BUS_v08_Manual_GR.pdf). The bootloader is not distributed as an executable with a key. The application-only HEX for each MCU is in `firmware/agent_8k` and `firmware/pb_agent_8k`. Do not flash the wrong MCU or change fuse values without checking the hardware.

## Discover and inspect

```powershell
py -m pip install -r requirements.txt
py nlp_agent.py --port COMx discover
py nlp_io.py --port COMx --node 2 resources
```

Replace the example port and node IDs with your own. Resources reports pin ownership, feature mask and API version 0x0800. It reports what the firmware controls, not what is physically wired.

## Try known peripherals

For a compatible, powered I²C device on the standard A4/A5 bus:

```powershell
py examples/i2c_discovery.py --port COMx --nodes 1 2 3 --allow-write
```

This checks address ACKs across the chosen nodes, then releases the I²C resource. An ACK identifies an address, **not** a model.

For a verified PCF8574-compatible LCD and a parallel LCD wired as described in [Agent IO reference](AGENT_IO_v08.md):

```powershell
py examples/dual_lcd_clock.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
py examples/pc_stats_lcd.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

The first displays the PC clock (default 60 seconds; see `--help` for duration). The second displays Windows CPU and RAM usage, disk capacity used and uptime. Never write to unknown or incompatible hardware. Only one host process may own the serial connection; stop it before starting another one.

```powershell
py nlp_agent_io.py
py -m unittest discover -s tests
```

The first prints machine-readable tool schemas; the second runs offline tests.

## OTA

An existing installation must use its existing local key. A distinct functioning node serves as gateway during the target's authenticated application update. Review MCU, UID, PHY and counter before deployment; keep ISP recovery available. The [build guide](BUILD_GR.md) describes the procedure.

The [v0.6 archive](https://github.com/DolceVii/From-Prompt-to-Silicon/releases/tag/v0.6.0) preserves the older LED demo and standalone sketches. They are not required for the v0.8 Agent IO workflow.
