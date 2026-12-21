# English quick start

**From Prompt to Silicon** is an early prototype for controlling ATmega328P and ATmega328PB microcontrollers from an AI assistant. The assistant runs on the PC. An AVR gateway accepts serial text commands; the nodes execute the commands or their local firmware over **NLP-BUS v0.6**. No language model runs on the AVR.

## 1. Try it without hardware

On Windows, install Python 3 with Tcl/Tk, then run these commands from the repository folder:

```powershell
py -m pip install -r requirements.txt
.\studio\Start_Demo.cmd
```

You should see three simulated nodes: `GREEN`, `RED`, and `YELLOW`. Click a node to inspect its capability. Output writes start disabled. In **Demo** mode, enable writes and try an ON/OFF command; no serial device is opened.

## 2. Connect a real bench

Use one USB-connected gateway, common GND, and one shared D8/PB0 signal line. The reference bench used an external 3.3 V pull-up, short wiring, **8 kbit/s** on D8, and **115200 baud** between the gateway and the PC. Verify that all nodes and their bootloaders agree on the bus rate and that your boards' electrical levels are compatible.

Start with discovery and a read. Use the actual COM port, node ID, and capability name from your bench:

```powershell
py .\nlp_agent.py --port COM5 discover
py .\nlp_client.py --port COM5 --seconds 5 raw GET 2 RED
```

Close the GUI or serial monitor before opening the same COM port from the CLI. Keep outputs disabled while identifying devices and checking their capabilities.

For new hardware, read the [installation manual](NLP_BUS_v06_Manual_GR.pdf) and the [step-by-step build and provisioning guide](BUILD_GR.md) (Greek). The public HEX files contain the **application only**. Build the bootloader locally with your own private key and use ISP for initial installation. Firmware updates over D8 target a node other than the USB gateway; there is no A/B rollback.

## 3. What the demo shows

After the LED capabilities were configured, the user asked the assistant to blink green every **1 s**, red every **0.5 s**, and yellow every **2 s**. The user did not write code. These are intervals between state changes, not full ON/OFF cycles.

- **Live:** the PC schedules serial `SET` commands. Stopping that PC process stops the sequence of new commands.
- **Autonomous:** the assistant builds and installs the application; the AVR handles the timing afterward. The node stays autonomous as long as it remains powered.

## 4. What was verified

| On the three-node reference bench | Result |
| --- | --- |
| Remote GPIO reads at 8 kbit/s | 200/200 successful; median round trip 79.72 ms |
| Full Fast OTA, 157 pages | 3 min 14 s to ACK; 4 min 45 s from launch to verified rejoin |
| Differential OTA, one changed page | 59 s to ACK; 2 min 30 s from launch to verified rejoin |
| 16 kbit/s | No clean discovery in three scans; OTA was not attempted |

These are bench observations, not guarantees. The full transfer used an identical image; it does not establish the duration of a physical rewrite of every page. The autonomous blink intervals were observed by GPIO polling, not an oscilloscope. See [bench results](BENCH_GR.md) for the full context.

## 5. Run the offline host tests

```powershell
$env:PYTHONPATH = (Get-Location).Path
py -m unittest discover -s tests
py .\studio\test_console.py
```

These tests verify the host and simulated Control Studio path without an attached serial device. For the wire format, pulse diagrams, arbitration and command dictionary, open the [protocol reference](NLP_BUS_v06_Protocol_Reference_GR.pdf) (Greek).
