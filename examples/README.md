# NLP-BUS v0.8 Agent IO | Examples

All examples run on the **host PC** with the generic Agent IO application installed once. They do not generate or flash a device-specific firmware. Run from repository root with verified power, wiring and actual COM/node IDs. Only one serial client at a time.

| Example | What it does |
| --- | --- |
| [i2c_discovery.py](i2c_discovery.py) | Scans known A4/A5 I²C interfaces on selected nodes for address ACKs; releases resources afterward. Address ACK is not device-model identification. |
| [dual_lcd_clock.py](dual_lcd_clock.py) | Checks a PCF8574-compatible LCD address-counter mapping, then displays time/date on the parallel and I²C LCD via the same bus. |
| [pc_stats_lcd.py](pc_stats_lcd.py) | Windows CPU/physical RAM load on I²C; disk capacity used and uptime on parallel LCD. No unsupported temperature value. |

```powershell
py examples/i2c_discovery.py --port COMx --nodes 1 2 3 --allow-write
py examples/dual_lcd_clock.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
py examples/pc_stats_lcd.py --port COMx --i2c-node 2 --parallel-node 3 --address 0x27 --allow-write
```

These example IDs are illustrative. Obtain your actual node and address using discovery, inspect the pin/resource map, and follow the [Agent IO reference](../docs/AGENT_IO_v08.md). The `--allow-write` switch explicitly enables physical operations. See each script's `--help` for time limit, interval and wiring options. Keep connected hardware voltage-compatible. The old v0.6 firmware sketches are in the [historical release](https://github.com/DolceVii/From-Prompt-to-Silicon/releases/tag/v0.6.0).
