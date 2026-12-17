# Reproduction notes: simulation infrastructure and energy (S1, S2)

Author: Sherzod Esanov. Branch `team/simulator-energy`.

This folder holds my independent checks of the reference implementation.
No reference code or published CSV was changed.

| Task | Status |
|---|---|
| S1: Python re-run (27 + 540 + 450 records) | Done, matches |
| S1: tests for simulator, traffic and energy | Done, `tests/` |
| S2: independent TOSSIM log parser + test | Done, `reproduction/tossim_log_check.py` |
| S2: consistency checks of published TOSSIM CSVs | Done, `tests/test_published_tossim_csv.py` |
| S2: clean Docker V1 run (24 smoke + 240 core) | **Not started** (Docker not running yet) |
| S2: compare parser with V1 raw logs | **Waiting for S2 run** |

---

## 1. Python re-run (S1)

### Environment

| Item | Value |
|---|---|
| Reference commit | `3a58ab98e0626a4e8a1e69d749dbb03b00f778ff` (`main`) |
| Machine | macOS, Apple Silicon (arm64), 12 cores |
| Python | 3.12.15 |
| numpy / matplotlib / pytest | 2.5.5 / 3.11.2 / 9.2.0 |

The original package versions were not recorded, so the exact numpy used
for the published CSVs is unknown.

### Commands

```sh
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -r requirements-test.txt
python sanity_checks.py
python run_experiments.py --seeds 1 --sim-time 120 --workers 1 --out reproduction/python/smoke_results.csv
python run_experiments.py --seeds 20 --sim-time 1800 --out reproduction/python/reproduced_results.csv
python sensitivity.py --seeds 10 --sim-time 1800 --out reproduction/python/reproduced_sensitivity.csv
python reproduction/compare_python_csv.py results.csv reproduction/python/reproduced_results.csv
python reproduction/compare_python_csv.py sensitivity.csv reproduction/python/reproduced_sensitivity.csv
```

Each sweep takes about 7 s on 12 cores. The reproduced CSVs are not
committed (they can be regenerated in seconds); their SHA-256 hashes are:

```text
33d0791fa152248eca02a0eee42f23cf68db05edb7cd88b45d10f691ea03069b  smoke_results.csv
845d19e21c0ec5afafc21595c28f2b8244022e34e0a5769d22a915c82bb719e1  reproduced_results.csv
13b9efb1e88b8103dc853bd2327515c4f3ceb226ebe4822043731c6fcbfbe6e0  reproduced_sensitivity.csv
```

### Results

| Check | Expected | Got |
|---|---|---|
| `sanity_checks.py` | passes | passes |
| Smoke records | 27 | 27 |
| Main sweep records | 540 | 540 |
| Sensitivity records | 450 | 450 |
| Main sweep vs `results.csv` | match | **match**: 8,461 cells identical, 179 differ by rounding only (max relative difference 5.0e-16) |
| Sensitivity vs `sensitivity.csv` | match | **match**: 7,524 cells identical, 126 differ by rounding only (max 3.3e-14) |

All counts (generated, delivered, dropped, late, pending) are identical in
every row. The only differences are in the last digits of `mean_delay_s`
and `p95_delay_s`, which is expected when numpy versions sum in a
different order. The Python results are reproducible.

### Findings

1. **Line endings.** `run_experiments.py` and `sensitivity.py` write
   `\r\n` line endings (the default of Python's `csv` module), while the
   published CSVs use `\n`. A byte-for-byte `cmp` therefore always reports
   a difference; compare values instead (`compare_python_csv.py`).
2. **The last frame is not simulated.** `int(1800 // 0.2)` is 8999, not 9000,
   because 0.2 has no exact binary form. The final 0.2 s is not simulated and
   arrivals in it are not counted. Power is still correct, because it is
   divided by the simulated time. This is already mentioned in
   `tossim/MODEL_COMPARISON.md`; a test now documents it.
3. **Package versions were not recorded** for the published run. I recorded
   mine above.

---

## 2. Tests (`tests/`, pytest)

Run with `python -m pytest tests -q`. Current result: **1,253 passed**.

| File | What it checks |
|---|---|
| `test_energy_hand_calc.py` | Energy and delay worked out by hand from the radio constants (idle wake-up, two-packet wake-up, always-on idle and with TX, warm-up exclusion). Expected values are written out, not computed with the simulator's formulas. |
| `test_config.py` | Slot capacity is 3; packet airtime 1.92 ms; capacity formula for other slot lengths and packet sizes; capacity never below 1. |
| `test_traffic.py` | Same seed gives the same arrivals; arrivals do not depend on the policy; Poisson rates within 2% of 0.2 and 4 pkt/s; bursty long-run rate; bursty traffic is burstier than Poisson. |
| `test_accounting.py` | generated = delivered + dropped + pending for every policy; ratio columns match counts; overflow with a small queue; packets beyond slot capacity wait; warm-up packets not counted; always-on equals fixed k=1 delay; frame-count quirk. |
| `test_tossim_log_check.py` | The TOSSIM log parser on a hand-written log with known answers. |
| `test_published_tossim_csv.py` | Published TOSSIM CSVs: energy follows `60·ON + 0.06·OFF + 0.1·starts` in all 240 rows; ON + OFF covers each sensor from boot to 60 s; delivery, duty-cycle and deadline-miss columns agree with their counts in all 480 rows. |

Policy-rule tests (queue thresholds, deadline cap, timer behaviour) are
Bartu's task B1 and are not duplicated here.

---

## 3. Independent TOSSIM log parser (S2)

`reproduction/tossim_log_check.py` (Python 3) recomputes the V1 metrics from
a raw TOSSIM log: generated, delivered, overflow, PDR, mean and P95 latency,
legacy deadline violation, eligible-packet deadline miss rate, radio ON/OFF
time, wake-ups and energy. It was written from the definitions in
`tossim/README.md` and the log messages in `RadioTestC.nc`, not from the
original analysis scripts.

```sh
# one run
python reproduction/tossim_log_check.py results_batch/seed_42/high/raw_3.log
# a whole batch against the published CSV
python reproduction/tossim_log_check.py --batch results_batch \
    --reference tossim/published_results/combined_480_with_deadline.csv
```

### Cross-check with the original analysers (no Docker needed)

The original `analyze_results.py` and `analyze_energy.py` also run under
Python 3, so I ran them and my parser on the same synthetic logs:

| Log | Metrics | Result |
|---|---|---|
| Hand-written test log (2 sensors, 10 s) | generated, delivered, overflow, PDR, mean/P95 latency, violation, on-time | identical |
| Generated log (20 sensors, 60 s, 596 radio starts, events past the horizon) | ON time, OFF time, energy, duty cycle, wake-ups | identical (largest difference 1e-13 s) |

The eligible-packet deadline miss rate has not been cross-checked yet: the
original version (`analyze_all_deadlines.py`) needs the full V1 output
folders. One boundary choice is mine: a packet is eligible when
`generation + deadline <= horizon`. With nanosecond timestamps a tie is
unlikely, but the real-log comparison will show it.

---

## 4. Still to do (S2)

- [ ] Start Docker Desktop and create the clean container
      (`--platform linux/amd64` on Apple Silicon)
- [ ] Record the image digest. `tossim/README.md` lists the historical one:
      `sha256:47d522e3f57d12942badefd1a5f33d0aa149e5fe766a43bb79d9c0eb651a851b`
- [ ] V1 smoke (24 runs) and core (240 runs), recording versions and timings
- [ ] Note whether the 8 ns timestamp mismatch happens again
- [ ] Copy raw logs out of the container; share with Atabey and Bartu (not on GitHub)
- [ ] Run `tossim_log_check.py --batch` against the new logs and the published CSV
- [ ] Add the TOSSIM results and manifest to this file
