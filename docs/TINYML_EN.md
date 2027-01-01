# TinyML on NLP-BUS app-v30

English | [Ελληνικά](TINYML_GR.md)

The current app-v30 retains the fixed-point model described below. Training and validation data remain the original physical measurements; the separate E14 and E20 experiments were performed on v28.

## What it does

The first model runs **local inference on the ATmega328P/328PB**, without Internet or model computation on the host. It predicts the probability of a successful D8 packet for a particular rate, based on measurements from the tested physical network. It is a small binomial logistic regression model, not an LLM or general-purpose artificial intelligence. The host trains the model on actual data and exports its parameters. The chips perform inference without floating point.

## Data

`ml/link_measurements.csv` contains aggregate measurements of the actual experiment on 24/12/2026, with 568 training packets at different rates and 600 additional validation packets at 48 kbit/s from the combined USB/D8 test. The second group is not used for training. No synthetic data were used. This is one wiring configuration and a small dataset. The model is not guaranteed to work in other networks or conditions.

| D8 rate (kbit/s) | Successes / training packets | Model prediction |
|---:|---:|---:|
| 12 | 24/24 | 100.0% |
| 24 | 24/24 | 100.0% |
| 36 | 24/24 | 100.0% |
| 48 | 224/224 | 99.9% |
| 50 | 40/40 | 99.6% |
| 52 | 39/40 | 97.0% |
| 54 | 33/40 | 81.7% |
| 56 | 14/40 | 38.5% |
| 60 | 1/40 | 1.2% |
| 64 | 0/24 | 0.0% |
| 80 | 0/24 | 0.0% |
| 100 | 0/24 | 0.0% |

The extreme values 0% and 100% arise from quantisation and **are not a guarantee**. At 48 kbit/s the separate 600 packets gave 600/600. This checks one rate on the same hardware, not generalisation to a different bus.

## Training and inference

```powershell
python tools/train_link_model.py
python -m unittest discover -s tests -v
powershell -NoProfile -ExecutionPolicy Bypass -File build_boot.ps1
```

Training estimates two parameters by maximum likelihood, with a small regularisation penalty on the slope. In Q8 fixed-point form:

`z_Q8 = 383 - 252 × (rate_kbit - 54)`

The sigmoid function uses a 65-entry table (130 B) in program Flash (PROGMEM) and integer interpolation. The prediction is returned in thousandths (0 to 1000). The inference implementation has no separate permanent SRAM allocation for the table. The current normal applications, whose binaries are unchanged from v29, occupy 23,650 B Flash on 328P and 23,704 B on 328PB, both with 1,546 B static SRAM. The archived trace-only applications occupy 21,126 B and 21,180 B Flash respectively, both with 1,637 B static SRAM. The current combined PB profile occupies 25,168 B Flash and 1,778 B static SRAM. The trace-only 328P profile was compiled but not tested in the physical installation. These figures are for the complete application, not the model alone. See the [release manifest](NLP_BUS_Release_Manifest.json).

## Usage

With the adaptive controller active:

```powershell
python tools/nlpctl.py --uid UID_NODE1 predict --rate-kbit 48
python tools/nlpctl.py --uid UID_NODE2 predict --rate-kbit 56
python tools/nlpctl.py --uid UID_NODE3 predict --rate-kbit 60
```

Application opcode `0x40` accepts one rate byte, 12 to 100 kbit/s. Reply `0xC0` includes status, rate, probability_permille uint16 LE, recommended_kbit, model ID and elapsed cycle count uint16 LE. At startup, if valid recommendations are available and the requested D8 rate is at most 48 kbit/s, the host uses the lowest recommendation as an upper limit. It then verifies the rate through actual communication. The policy limits recommendations to previously verified values of 48/36/24/12, with a prediction threshold of 99.5%. The controller continues actual qualification and measures losses, so it can reduce the rate even if the prediction is wrong. Stage 0 code and recovery constants are unchanged.

## Limitations

The model has just one input and is not trained online. TinyML does not replace measured verification or electrical safety rules. Initial literature reference: D. R. Cox (1958), [The Regression Analysis of Binary Sequences](https://doi.org/10.1111/j.2517-6161.1958.tb00292.x).

Author: Georgios Kourtidis, From Prompt to Silicon / NLP-BUS, https://github.com/DolceVii/From-Prompt-to-Silicon.

## Historical evaluation in 2.1.0

### Historical verified comparison of TinyML and the rule in E14 (26/12/2026)

Same v28 firmware and trained model. 32/32 matched blocks, 768 real requests. First-attempt failures: TinyML 3/384, rule 0/384, final losses 0. Identical decision in 16/16 comparisons. General superiority of TinyML is not established. The host trains a separate shadow challenger only on the initial pairs, with a frozen held-out evaluation and without deployment. Stress at 48 kbit/s: 8/8 complete pairs, 384 requests, 0 final losses. This is not merged with the main test. Recheck: 255 host, 189 peer, 0 final losses, minimum watermark 286 B. [E14 analysis](NLP_BUS_E14_Analysis_EN.md) | [Data](NLP_BUS_E14_Validation_20261226.json) | [Protocol comparison](PROTOCOL_COMPARISON_EN.md) | [Fault matrix](FAULT_MATRIX_EN.md).


The existing MCU model remains the verified model. An online-learning algorithm on the host was evaluated by offline chronological replay of recorded data outside the operational control loop, using 9,323 initial requests and 13,985 predictions before each update. Log loss: time-ordered logistic regression 0.05496, simple Beta 0.05090, target-only logistic regression 0.05531. The new model is not used for control without demonstrated superiority in controlled physical tests. The reduction of losses in 2.1.0 is not attributed to online training. The change was in the communication infrastructure.

## Supplementary evaluation E20

960 real requests across arms, 20 matched pairs, 0 final losses. Decisions were identical in 17/20 pairs. In the 3/20 pairs with different decisions at 52 kbit/s, frozen ML had 15/72 first-attempt failures versus 4/72 for the rule, p=0.25. The model was unchanged. This result proves neither ML superiority nor generalised superiority of the rule.
