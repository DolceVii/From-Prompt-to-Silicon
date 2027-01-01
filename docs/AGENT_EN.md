# NLP-BUS: self-description and AI agent interface

English | [Ελληνικά](AGENT_GR.md)

The infrastructure allows a host or external AI agent to ask each microcontroller what it **actually supports** and what is **currently active** before assigning a function. No manually maintained table is required for each node. The host can start with only the COM port, automatically locate the physical USB gateway and other UIDs, query all chips and receive standardised descriptions. Discovery maps each node to its UID. The presence of a driver does not establish that the peripheral is physically present.

## Testing an existing node

Start with `python tools/adaptive_link.py --port COM8` (without manual UIDs). The session identifies the physical gateway through a valid USB-only ACK at the safe rate, returns to baseline and then performs qualification. With the session active:

```powershell
python tools/nlpctl.py --uid UID_NODE2 describe
python tools/nlp_agent.py inventory
python tools/nlp_agent.py schema
```

The inventory returns JSON suitable for AI tool calling or any other program. It contains the actual MCU type, UID, protocol/schema version, available application Flash region, total SRAM, static RAM, current stack gap, current D8 rate and resource list. The instantaneous stack gap is not a guaranteed maximum available stack size.

## Local command lifecycle

The host revision 2.1.0-h2 binds each CLI mailbox request to the active controller session and a monotonic expiry. Expired requests and requests for a previous session are rejected before dispatch. During resource discovery, responses must also carry the requested resource index. Legacy local requests are accepted only while fresh (at most 30 s, not older than the session). A timeout after claim leaves an unknown outcome, so a state-changing command must not be repeated without checking state. The firmware and command handling of the pinned 2.1.0 deployment remain unchanged. Source comments are in English.

Use the matching controller and CLI from the same Git checkout. This local freshness check is not authentication.

## Active and available capabilities

| Resource | Description | Actions |
|---|---|---|
| `gpio.d4` | D4 output, actual level and autonomous blinking | status, set, blink, stop |
| `lcd.16x2` | HD44780 parallel (kind=1) or I²C (kind=2). Ready only after successful configuration | status, configure, text, clock |
| `ml.link` | Execution of TinyML model 1 on the node | predict |
| `peer.task` | Local periodic TinyML assignment to another UID | status, start, stop |

Each resource declares `available` (driver exists), `ready` (ready) and `active` (current task/function). The parallel LCD has no electrical readback of the visible display, so ready indicates an initialised driver, not a guarantee of visual presence. For I²C, ready indicates a successful write to the expander. Unknown hardware requires explicit selection before configuration.

## Calling with automatic device selection

Example: an AI agent wants to estimate the success probability at 56 kbit/s or write to the I²C LCD without knowing beforehand which node has which display. Pass the JSON as a single argument (use single outer quotes in PowerShell):

```powershell
python tools/nlp_agent.py call --json '{"uid":"UID_NODE2","resource":"ml.link","action":"predict","rate_kbit":56}'
python tools/nlp_agent.py call --json '{"resource":"lcd.16x2","parameter0":2,"action":"text","line1":"AI AGENT","line2":"I2C DISPLAY"}'
python tools/nlp_agent.py call --json '{"resource":"lcd.16x2","parameter0":1,"action":"clock"}'
```

`parameter0=2` selects only the ready I²C LCD, while `1` selects the ready parallel LCD. If several nodes match, the tool returns the suitable nodes and requests a specific UID. To control an LED or peer task, use `uid`, `resource`, `action` and the corresponding standardised parameters. The `schema` command supplies function-call descriptions for integration with an external AI agent. The new tool is a deterministic adapter, not an embedded LLM. It does not require the cloud or an API key.

## Binary protocol

`0x50 CAPS` without payload, reply `0xD0`, 18 bytes: status, schema, MCU, count, protocol major/minor, flags, reserved, Flash limit uint16, SRAM total uint16, static RAM uint16, stack gap uint16, D8 bit ticks uint16 (little-endian). `0x51 RESOURCE`, payload index (1 byte), reply `0xD1` with status/index/id/kind/flags/opcode/action-mask, param0/param1 uint16, name length and ASCII name. UID/CRC is retained in the common frame. The schema has a version for compatibility with future extensions.

## Operational safety principles

The host checks the description before calling an operation, using only supported opcodes/action-mask and compatible resources. Local firmware validation is still necessary. Application commands are not a general language for arbitrary code. Firmware authentication is separate, and the protected Stage 0 is not modified.

Author: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.

## Physical tests

Discovery of 3/3 MCUs and 12/12 resources through actual communication. The I²C LCD at 0x27 was selected without a UID, the parallel LCD was identified separately, and Node1 reported an unconfigured LCD. The agent rejected ambiguous or unready selections and performed a semantic TinyML call at 56 kbit/s with a result of 385‰. The device remained operational and clock display was restored.

## RTC service in 2.1.0

The node additionally advertises the resource `rtc.time`, kind 5. `parameter0` is UTC quality, and `parameter1=1` if a physical RTC was detected. Reading status does not change the calendar and can be selected without a UID if only one suitable node exists. Actual RTC initialisation is an explicit command through the physical RTC node's local USB only, not an automatic agent action. See [RTC](RTC_EN.md).
