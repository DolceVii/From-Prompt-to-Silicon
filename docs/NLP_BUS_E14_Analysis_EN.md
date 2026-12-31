# NLP-BUS 2.1.0: E14, v28 (26 December 2026)

English | [Ελληνικά](NLP_BUS_E14_Analysis_GR.md)

Georgios Kourtidis | From Prompt to Silicon

## E14: Matched physical comparison of TinyML and a rule

The installed v28 firmware and frozen Q8 model 1 remained unchanged throughout all tests. The logistic regression model was trained on 568 earlier physical packets, with 600 validation samples at 48 kbit/s only. It does not take load, queue state, payload or node identity as input features. The earlier E3 was incomplete (20/32 full blocks and one partial block of 100 requests). It is not combined with the new E14.

**Preregistration and design.** Two passes at 12/24/36/48 kbit/s in reverse order, with two pairs at each rate on each pass and balanced AB/BA ordering. Sixteen pairs = 32 blocks, 24 requests of 48 B per block (768 in total), alternating between Node2 and Node3, with identical payload hashes and nominal 200 ms slots. Each pair shared the same eight preceding warmup requests. The frozen TinyML policy proposes a 22 ms hold only when P(success)<0.98. The simple rule proposes a 22 ms hold when at least one initial failure occurs during the shared warmup. The hold is applied after the scheduled slot. Actual RTT is distinguished from slot latency, first-attempt failures from final losses, and actual offered rate from goodput. Future outcomes were not used for prediction. RTC, peer jobs, LEDs and LCDs were active. The rates were confirmed through physical qualification and stack/RTC checks at the beginning and end of each session.

**Incomplete first run.** 16/32 full blocks, 384 requests, 4 initial failures and 0 final losses. The diagnostic assertion after the last adaptation pair failed without recording the exact field. The controller recovered and operation of all three nodes was independently confirmed. The first run is retained as incomplete. A new complete run was performed with every diagnostic sample logged, renewal before each node and up to three RTC checks separated by a diagnostic pause. The new run recorded 0 diagnostic sample rechecks. No arbitrary cause is assigned to the earlier assertion failure.

**Results of the complete main comparison.** 32/32 blocks, 384 requests per policy. Both policies made the same hold decision in 16/16 pairs, with different decisions in 0/16. All numerical comparisons use physical matched pairs, even where the policies made the same decision.

| Metric | Frozen TinyML | Rule |
|---|---:|---:|
| First-attempt failures / requests | 3/384 | 0/384 |
| Final losses | 0 | 0 |
| Median RTT (ms) | 60.365 | 60.445 |
| P95 RTT (ms) | 142.536 | 147.434 |
| Median slot latency (ms) | 61.488 | 60.947 |
| Useful goodput (B/s) | 239.772 | 239.982 |
| Actual offered rate (req/s) | 4.995 | 5.0 |

Fig. 18. First-attempt failures and useful goodput by rate, from the complete physical blocks of the main run. Goodput is not the theoretical PHY bit rate.

**Shadow online training and held-out evaluation.** The host updated a Beta-binomial challenger by rate/node using the first eight pairs (warmup and both arms), with a prior of eight effective observations derived from the initial training counts and Beta(1,1). It was frozen after the eighth pair, before the eight held-out pairs. The parameter artifact is public, with no UID and no deployment. The rule-based probability estimate uses training counts plus only the shared preceding warmup, with Laplace smoothing. The frozen model uses only the on-device prediction available in advance. Brier score was computed on the original p, and log loss with clipping at 0.001–0.999. The held-out set contained 384 outcomes with two first-attempt failures.

| Held-out | Brier | Log loss |
|---|---:|---:|
| Frozen TinyML | 0.005203 | 0.036973 |
| Rule | 0.005686 | 0.046761 |
| Frozen shadow online | 0.005287 | 0.037102 |

Mean paired Brier difference frozen−rule: -0.000483, 95% block-bootstrap [-0.000759, -0.000118], exact sign-randomization p=0.055. Frozen−online: -8.4e-05, 95% block-bootstrap [-0.000315, 0.000178]. With only n=8 held-out pairs, a single physical installation and potentially rare failures, this does not establish generalization to other hardware or overall model superiority.

Fig. 19. Brier/log loss for the held-out forecasts and, separately, the physical test near the workload limit. Scores from the main and stress runs are not pooled.

**Separate 48 kbit/s stress test.** Eight preregistered pairs with 40 ms slots (nominal 25 req/s, 1,200 useful B/s). The main run remained separate. The state was complete with 8/8 full pairs, 384 requests actually offered across the arms and 0 final losses. Partial runs are not counted as complete pairs. The shadow prediction remains frozen and is not trained on the stress run. In the complete pairs, TinyML/rule goodput was 1068.234/1093.598 B/s, the actual rate was 22.255/22.783 req/s, and late slots numbered 116/132. Lease expiry and restoration of 48k/500k were verified.

**Comparability with other protocols (E17/E18).** PJON SoftwareBitBang in the pinned revision 2db76ac uses active HIGH and recommends a pull-down, and specifies pin10 for ATmega328PB. In contrast, the existing NLP-BUS D8 uses a 3.3 V pull-up and open-drain 5 V AVR devices. No unsafe or non-equivalent PJON installation was attempted. The previous StandardFirmata/PJON compile-only measurements are retained as such. Firmata addresses a comparable host GPIO use case, while Jacdac uses a different PHY/architecture and already has documented self-discovery. See the primary sources in the bibliography. The recorder with a nominal 62.5 ns tick at 16 MHz observes digital threshold crossings, not analog voltage, rise time, overshoot or EMC. Six of nine earlier OTA paths were exercised, since Node2 USB access was not physically available. No wiring was moved.

Fig. 20. New physical digital D8 broadcast edges after the experiments. Incomplete attempts remain in the data, with only exact CRC-valid captures shown.

A final short check of the same v28: 98.7 s, 6/6 valid samples, 255 host requests, 189 peer jobs, 2 recoveries, 0 final losses, 0 detected resets and a minimum watermark of 286 B. Neither the production TinyML model nor the firmware was changed.

[Recorded data](NLP_BUS_E14_Validation_20261226.json) and [protocol comparison](PROTOCOL_COMPARISON_EN.md)
