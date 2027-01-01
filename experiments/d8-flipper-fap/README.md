# D8 file-transfer example

[Ελληνικά](README_GR.md)

## What was demonstrated

A Flipper Zero running the standalone NLP D8 File RX 0.1 receiver accepted an existing NLP-BUS Analyzer V1.7 application through the shared D8 data line. The hardware receiver was a passive PA7 input (TIM17/DMA), with a common ground and the existing 3.3 V bus. The example uses the legitimate, user-owned application on an isolated test system. It did not change firmware, bootloader, or the installed Analyzer. During this recorded session, Node 1 was the gateway running V29, Node 2 was also running V29, and remote Node 3 was running V30. A subsequent all-V30 deployment is outside this result.

| Physical run | Result |
|---|---:|
| Original and recovered file | 15,768 bytes |
| D8 rate / gateway USB rate | 48 kbit/s / 500 kbaud |
| Sent frames | 600 (3 × 200) |
| Sender window | 74.39 s |
| Accepted data chunks | 198 |
| Receiver VERIFIED rejection / queue drop | 0 / 0 |
| Reverse D8 acknowledgement | Not implemented |

SHA-256 of original and recovered FAP:

`ada0d0fd346cb019642fc7dee25ef3184ddf9b23cffbdb4549fed6c97d3009f5`

The file was independently read back over USB and compared byte for byte with the original. A separate, deliberate USB loader command then opened that exact received path without uploading the application again. The Analyzer displayed RTC information, three detected node IDs, a CRC-valid counter of 128 and automatic screen rotation. It was not launched by the receiver. USB was used for receiver installation, private pairing, observation, readback and this separate loading command. The transferred application bytes travelled via the gateway and D8, not a direct USB file upload.

![Genuine qFlipper screenshot of the received Analyzer running after transfer](evidence/received_app_execution_qflipper.png)

Actual post-transfer qFlipper screenshot, not the original VERIFIED receiver screen. The separately launched D8-received application shows RTC 20:06:41 EET, SYNC, 25.00 °C, RX48K, ID3 and PG:AUTO. Screenshot licensed CC BY 4.0, Georgios Kourtidis.

The sender count describes queued/transmitted test frames, not confirmed individual reception. Three rounds repeat the same manifest, 198 data chunks and finish frame. The receiver verifies full length and SHA-256 before committing. The example's measured sender window includes the repetition and pacing and is not the physical maximum throughput. The cumulative receiver stop-bit counter includes intentional incorrect-rate transitions during acquisition and is not a count of lost data chunks. See selected original fields and separate operator observations in `evidence/`. The public evidence excludes session secrets and unrelated measurements.

## Scope and reproducibility

This standalone experimental receiver never drives D8. Its fixed destination is `/ext/apps_data/nlp_bus_d8_receiver/received_test.fap`; a create-new partial file is verified by length, SHA-256 and ELF magic before rename. Existing files are never overwritten, and no automatic execution API is invoked. The local user explicitly arms the receiver with OK; Back cancels queued transfer (a final rename already in progress may complete). Timeouts are two minutes waiting for a manifest, five minutes without progress after accepting one and twenty minutes total. A failed transfer removes only its own partial file on normal exit; power loss may leave a partial to inspect manually. The receiver uses HMAC-SHA-256 and a private single-session key/nonce for authenticated integrity, not confidentiality. The small experimental cryptographic implementation has not received a production security audit. ELF validation is not proof of application safety.

The exact project fixture is included as `evidence/nlp_bus_analyzer_v17_readback.fap` and matches the original V1.7 application maintained by Georgios Kourtidis in [NLP-BUS Analyzer V1.7](https://github.com/DolceVii/NLP-BUS-Flipper-Analyzer/blob/ef9a5342589a94077f0821c0e1e7f767c6813883/dist/nlp_bus_analyzer.fap). The reproduction sender accepts only that exact SHA-256. It needs the matching project's existing host tools, including `tools/updater.py` and `tools/adaptive_link.py`, from the [recorded host revision](https://github.com/DolceVii/From-Prompt-to-Silicon/tree/48b1a03754069e74aa259ce5a783b06723cb30fa). Do not run it alongside a controller or on a shared production bus. Start at the normal stopped 12 kbit/s and 250 kbaud baseline with all three owned nodes available. The private preparation below does not transmit anything. Keep the output outside any repository, and do not publish its contents.

```sh
python host/prepare.py evidence/nlp_bus_analyzer_v17_readback.fap /private/test_session --rounds 3
python host/send_48k_example.py /private/test_session evidence/nlp_bus_analyzer_v17_readback.fap
```

For an authorized physical test, install the standalone receiver on the owned Flipper via the normal USB application procedure, provision the session's private pair file to `/ext/apps_data/nlp_bus_d8_receiver/pair.bin`, open the receiver, select 48 kbit/s or auto detection and press OK. Use the existing host's controller stop workflow before this test. The confirmed mode of `host/send_48k_example.py` requires explicit `--confirm-d8`, `--project`, `--port`, `--gateway` and two `--remote` UID arguments. The sender qualifies the selected nodes, sets the 48/500 rates through the existing host helpers, paces each frame at least 120 ms, renews the lease while sending and runs the baseline restore routine in a finally block. The published reproduction wrapper was validated offline; the recorded hardware run used the same frame and rate procedure with a session-specific sender. Inspect the result, independently compare the complete digest and remove the private pair file after the experiment. No automatic launch is part of the transfer.

An optional conservative baseline sender `host/send.py` is also included. Its 12/250 path is offline-tested only and is not the 48/500 physical evidence.

## Wire format

The normal NLP-BUS frame carries the dedicated experimental opcode 0x78 and the public test destination token `FAPTEST-RX1`, followed by payload and CRC-16/CCITT-FALSE. The receiver worker checks the matching session nonce and HMAC-SHA-256 (domain `D8FAP1`) before processing. Type 1 contains the manifest, type 2 contains an ordered offset and up to 80 data bytes, and type 3 marks completion. The payload sizes including the 32-byte authentication tag are 85, up to 134 and 49 bytes respectively. Repeated manifests do not reset progress. Previously accepted chunks are ignored and gaps do not advance the write offset. Complete repeated rounds can supply missing chunks. A fixed bound of 262,144 bytes is enforced by the receiver. This recorded example uses only the exact existing Analyzer fixture; the receiver is not a loader.

## Build and verification

Official uFBT 0.2.6, SDK release 1.5.1, hardware f7, API 88.2. The receiver build passed APPCHK. Native receiver tests passed 11/11 using GCC 13.1 (authentication, integrity, exact file, loss/repetition, duplicates and storage failure). Original baseline sender tests passed 7/7; sanitized 48 kbit/s reproduction wrapper mock tests passed 2/2. Native harness storage is simulated and those checks are not a physical transmission result. Use `CC` to select a native C compiler and run `python -m unittest discover -s tests`. Build with official `ufbt` from this folder using the documented matching SDK. The supplied receiver has SHA-256 `bf0b059c6dedacb2d089704db75bd5f3ea0ed5d0a54ac9dcfdb4bab97154ec44` (20,460 bytes). See `SHA256SUMS.json` for individual files and verification metadata.

References: [official uFBT](https://github.com/flipperdevices/flipperzero-ufbt), [official Flipper Build Tool documentation](https://developer.flipper.net/flipperzero/doxygen/fbt.html). Original NLP-BUS and Analyzer: Georgios Kourtidis. Code and FAP binaries are covered by the [MIT license](LICENSE). The user-authored example documentation and experimental evidence (excluding FAP binaries) are licensed under [CC BY 4.0](licenses/CC-BY-4.0.txt), with attribution to Georgios Kourtidis. The third-party CC BY 4.0 legal text is reproduced unchanged from the [Analyzer repository](https://github.com/DolceVii/NLP-BUS-Flipper-Analyzer/blob/ef9a5342589a94077f0821c0e1e7f767c6813883/licenses/CC-BY-4.0.txt). This is a separate example, not a firmware installer or universal application distribution mechanism.
