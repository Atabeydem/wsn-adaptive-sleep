# Queue- and Delay-Aware Adaptive Sleep Scheduling in Wireless Sensor Networks

CE605 course project | Python (TDMA) and TinyOS/nesC (TOSSIM)

## Project overview

Wireless sensor nodes must balance radio energy consumption against packet delivery and latency. This project investigates adaptive sleep scheduling that considers both queue occupancy and the waiting time of the oldest queued packet. We evaluate the research idea using two complementary models: an abstract slot-based Python simulator and an event-driven TinyOS/TOSSIM implementation with a shared radio channel.

**990 Python experiment records · 1,020 distinct TOSSIM runs · 20 sensor nodes · 3 traffic scenarios**

The two models implement different scheduling rules and operate under different assumptions. Their numerical results are reported separately, not pooled or treated as a matched cross-simulator benchmark.

## Research objectives

- Reduce estimated radio energy relative to always-on operation.
- Evaluate whether adding a delay signal improves queue-only scheduling.
- Quantify packet delivery, mean/P95 latency, deadline misses and queue overflow.
- Investigate fixed sleep intervals, deadline settings and buffer capacities.

## System and scheduling models

Both models use a single-hop network of 20 sensors and an always-available sink. Each sensor maintains a finite FIFO queue. In Python, nodes use dedicated TDMA slots; in TOSSIM, sensors share a simulated wireless medium. The TOSSIM sink is excluded from the sensor-radio energy calculation.

| Setting | Python | TinyOS/TOSSIM |
|---|---|---|
| Main-run duration | 1,800 s (60 s warm-up) | 60 s |
| Default deadline | 2 s | 1 s |
| Queue capacity | 30 packets | 4 packets |
| Low / high arrival rate (per sensor) | 0.2 / 4 packets/s | 0.5 / 2 packets/s |
| Bursty arrivals | Stochastic ON/OFF | Periodic ON/OFF-like pattern |
| Access | TDMA, 200 ms frames | TinyOS shared radio/MAC |
| Service opportunity | Up to 3 packets per slot | One send attempt per cycle |
| Main policies | 9 | 8 (including fixed-sleep sweep) |
| Energy metric | Mean per-node radio power | Aggregate sensor-radio energy |

See [detailed model comparison](tossim/MODEL_COMPARISON.md) for differences in metric definitions and scheduling behavior.

### Proposed scheduling

**Python:** The `joint` policy extends `queue_only`, which increases or decreases a node's wake interval in TDMA frames. Joint additionally caps the next wake opportunity based on the oldest queued arrival and `alpha * deadline` (default alpha = 0.75). Arrivals can advance the scheduled wake opportunity.

**TOSSIM:** The queue-based rule chooses 2 s for 0–1 queued packets, 0.5 s for 2, and 0.125 s for at least 3. If the queue is nonempty, the proposed policy also constrains the selected interval by the remaining deadline budget:

```text
budget = deadline - oldest_packet_age - active_time - guard_time
next_sleep = max(min_sleep, min(queue_based_sleep, budget))
```

Active time is 125 ms, guard time 62.5 ms and minimum sleep 125 ms. Decisions occur after radio shutdown; an arrival during sleep does not reschedule the timer. This is a deadline-aware heuristic, not a hard real-time guarantee.

## Experimental results

### Python: algorithm-level evaluation

The primary sweep contains 540 records (9 policies × 3 scenarios × 20 seeds). The deadline/alpha sweep contains 450 additional records (5 policy configurations × 3 deadlines × 3 scenarios × 10 seeds). Baselines include always-on, five fixed intervals, queue-only and a deadline-tuned queue-only variant.

Mean results across 20 seeds for the default 2 s deadline:

| Traffic | Queue-only miss (%) | Fair queue-only miss (%) | Joint miss (%) | Queue-only power (mW) | Joint power (mW) |
|---|---:|---:|---:|---:|---:|
| Low | 37.9026 | 0.0022 | 0.0000 | 0.12119 | 0.12455 |
| High | 0.0022 | 0.0019 | 0.0000 | 0.83182 | 0.83177 |
| Bursty | 4.1672 | 0.0707 | 0.0000 | 0.28443 | 0.28608 |

The Python miss metric is `(late delivered + overflow drops) / generated`; pending packets at the horizon are not included in the numerator. Zero observed misses under this definition is not proof of guaranteed deadlines.

![Python power versus deadline miss trade-off](figures/tradeoff.png)

[Delay CDF (PNG)](figures/delay_cdf.png) · [Primary results CSV](results.csv) · [Sensitivity CSV](sensitivity.csv)

### TOSSIM: implementation-level evaluation

The TOSSIM evaluation includes 240 primary simulations, 240 additional fixed-sleep simulations and 540 additional parameter simulations. The parameter dataset has 840 rows, including 300 reanalyses of existing runs. Pilot runs and reanalyses are not counted as new simulations. Main experiments use seeds 42–61 and deterministic arrivals; seeds vary simulator randomness.

The following values are means across 20 seeds for high traffic, D = 1 s and Q = 4.

| Metric | Always-on | Queue-aware | Proposed |
|---|---:|---:|---:|
| Packet delivery rate (%) | 98.85 | 96.27 | 98.29 |
| Mean latency (s) | 0.0675 | 1.4437 | 0.9585 |
| Eligible-packet deadline miss (%) | 1.05 | 100.00 | 3.42 |
| Estimated radio energy (J) | 71.654 | 18.690 | 18.857 |

Under these conditions, the proposed scheduler reduces mean latency by approximately **33.60%** and deadline misses by **96.58 percentage points** relative to queue-aware, with approximately **0.89%** additional estimated radio energy. Relative to always-on, it reduces estimated radio energy by **73.68%**, at the cost of higher latency and deadline misses.

![TOSSIM deadline miss rate across all eight scheduling policies](tossim/figures/deadline_miss_rate.png)

![TOSSIM radio energy across all eight policies](tossim/figures/radio_energy.png)

![High traffic energy versus deadline miss trade-off](tossim/figures/energy_deadline_high.png)

The deadline miss metric counts packets not received by their deadline among packets whose deadline has elapsed before the simulation horizon, including lost packets. This differs from the Python metric. Energy is a modeled sensor-radio estimate, not a physical measurement. Error bars on applicable TOSSIM plots denote seed-level 95% Student-t confidence intervals; intervals are not adjusted for multiple comparisons.

### Sensitivity analysis

In TOSSIM, fixed sleep intervals of 125, 250, 500, 1,000 and 2,000 ms are evaluated alongside adaptive policies. Deadline sweeps use 0.5, 1, 2 and 3 s at Q = 4; queue sweeps use 2, 4, 8 and 16 packets at D = 1 s. Queue thresholds are held constant.

Under bursty traffic, increasing the proposed policy's queue capacity from 4 to 16 raises mean PDR from 59.09% to 94.17% and eliminates observed overflow, but raises eligible-packet deadline misses from 62.12% to 86.00%. Higher delivery reliability alone therefore does not imply better real-time performance.

![Bursty traffic queue capacity versus delivery rate](tossim/figures/queue_bursty_pdr.png)

![Bursty traffic queue capacity versus deadline miss rate](tossim/figures/queue_bursty_deadline.png)

More figures: [PDR](tossim/figures/packet_delivery_rate.png) · [Mean latency](tossim/figures/mean_latency.png) · [Bursty energy/deadline trade-off](tossim/figures/energy_deadline_bursty.png) · [High-traffic deadline sensitivity](tossim/figures/deadline_high_sensitivity.png) · [Bursty queue overflow](tossim/figures/queue_bursty_overflow.png).

All published TOSSIM tables: [combined 480 main/fixed-sleep runs](tossim/published_results/combined_480_with_deadline.csv) · [parameter sweep](tossim/published_results/parameters.csv) · [group statistics](tossim/published_results/extended_statistics.csv) · [deadline paired comparisons](tossim/published_results/deadline_paired_comparisons.csv) · [parameter statistics](tossim/published_results/parameter_statistics.csv).

## Installation and usage

### Python 3 simulator

From the repository root, use a Python 3 environment (Python 3.10 or newer recommended):

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python sanity_checks.py
python summarize.py results.csv
```

To run a small test without overwriting the published CSV:

```sh
python run_experiments.py --seeds 1 --sim-time 120 --workers 1 --out smoke_results.csv
```

To reproduce the experiment sweeps, write new CSVs:

```sh
python run_experiments.py --seeds 20 --sim-time 1800 --out reproduced_results.csv
python sensitivity.py --seeds 10 --sim-time 1800 --out reproduced_sensitivity.csv
python summarize.py reproduced_results.csv
```

`python plots.py results.csv` regenerates the existing Python figures in `figures/` (overwriting those figure files). The root Python implementation is preserved from the original project.

### TinyOS/TOSSIM

The historical environment uses Docker image `ucmercedandeslab/tinyos:tossim`, nesC 1.3.6 and Python 2.7.9. Run TinyOS scripts in that separate legacy environment, not in the Python 3 virtual environment above. See [TOSSIM setup and reproduction instructions](tossim/README.md), including the batch order, reference log requirements and historical recovery procedure. Published CSVs are included; raw radio logs and generated binaries are not.

## Repository structure

```text
sim/                         Python simulator, policies, traffic and settings
figures/                     Python figures
run_experiments.py            Python primary sweep
sensitivity.py                Python deadline/alpha sweep
sanity_checks.py              Python validation
summarize.py                  Python summary statistics
plots.py                      Python plots
results.csv                   Published Python primary results
sensitivity.csv               Published Python sensitivity results
tossim/
  AdaptiveSleep_Experiments/  Primary nesC application and batch scripts
  AdaptiveSleep_Sensitivity/  Fixed-sleep sweep
  AdaptiveSleep_Parameters/   Deadline/queue sweeps and deadline analysis
  published_results/         TOSSIM result CSVs and statistics
  figures/                   Selected TOSSIM experimental figures
  README.md                  TOSSIM reproduction guide
  MODEL_COMPARISON.md        Model and metric differences
  SOURCE_SHA256.txt          Original source manifest
```

## Limitations and future work

- The models are not identical ports. Traffic, MAC assumptions, energy definitions, service capacity and deadline metrics differ.
- TOSSIM uses a fixed topology and deterministic arrivals. Radio energy is estimated; no physical mote measurements are claimed.
- A deadline-aware policy cannot guarantee every packet's deadline. For example, the TOSSIM proposed policy has a 72.47% miss rate in the default low-traffic scenario and 62.12% under bursty traffic. Shorter fixed intervals can achieve better deadline performance at higher energy cost.
- Python's original miss metric omits pending packets from the numerator; its original summary script uses a normal-approximation confidence interval rather than Student-t.
- Raw logs are needed to independently recompute TOSSIM metrics. The original batch used a documented post-hoc 20 ns traffic-validation margin; see the TOSSIM guide.
- Future work could investigate arrival-triggered wake rescheduling, randomized traffic in TOSSIM, matched model configurations and real hardware measurements.

## Contributors

- Recep Atabey Demir
- Sherzod Esanov
- Bartu Nurgün

CE605 — Wireless Sensor Networks course project.
