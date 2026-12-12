# Python and TOSSIM: two experimental models

| Feature | Python TDMA simulator | TOSSIM |
|---|---|---|
| Sensors / sink | 20 / single sink abstraction | 20 / always-on node 0 |
| Nominal duration / warm-up | 1800 s / 60 s | 60 s / no separate warm-up |
| Baseline deadline / queue | 2 s / 30 packets | 1 s / 4 packets |
| Access | Dedicated 10 ms slots, 200 ms frames | Shared TinyOS radio/MAC |
| Packets per service opportunity | Up to 3 | V1: one packet; V2: up to three local send completions |
| Low / high arrivals per sensor | Poisson 0.2 / 4 pkt/s | Periodic 0.5 / 2 pkt/s |
| Bursty | Random ON/OFF, 10 / 0.1 pkt/s, mean 2 / 18 s | Periodic 5 s cycle, 8 pkt/s during 2 s burst, otherwise 1 pkt/s |
| Queue-only rule | Halve/double interval in frames; arrival threshold can advance wake | Fixed thresholds: 0–1: 2 s; 2: 0.5 s; >=3: 0.125 s |
| Joint rule | Alpha * deadline (alpha=0.75), arrival and wake callbacks | Remaining deadline budget less active and guard time; evaluated after radio stop; V2 also advances armed wake timer on enqueue |
| Energy | TX/RX/listening/sleep/wake model | ON/OFF/startup estimate |
| Delivery | Idealized successful dequeues | Unique sink RX events |
| Deadline metric | (Late delivered + overflow) / generated; pending excluded from numerator | Eligible missed / eligible; legacy delivered-only violation also reported |

These are complementary evaluations of the same research question, not identical algorithms or matched numerical experiments. Compare within-model baselines and trends; do not pool the results or claim direct cross-simulator superiority. Python percentile interpolation also differs from TOSSIM nearest-rank P95. Python's frame loop uses floating-point floor division; nominal and actual measured duration can differ by a frame. The root Python implementation has not been changed by this integration.

## V2
The V2 service cap is shared by all eight main policies. Only QDA uses arrival deadline rescheduling. The Python `joint` display label is QDA (Joint); only `plots.py` display text and regenerated figures changed. V1 results and source remain unchanged. TOSSIM V2 still differs in traffic, channel access, queue adaptation, energy model and deadline metric. No ACK confirmation or end-to-end retransmission.
