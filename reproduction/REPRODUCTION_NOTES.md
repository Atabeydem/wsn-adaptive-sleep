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
| S2: clean Docker V1 run (24 smoke + 240 core) | Done, **identical** to published CSVs |
| S2: compare parser with V1 raw logs | Done, 240/240 runs match, 0 mismatches |
| S2: share raw logs with Atabey and Bartu | **To do** (outside GitHub) |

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

Each sweep takes about 7 s on 12 cores. The reproduced CSVs are committed
in `reproduction/python/` as evidence. SHA-256 hashes of the files as the
scripts write them (with `\r\n` line endings; git stores them with `\n`,
so a checked-out copy hashes differently):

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

Run with `python -m pytest tests -q`. Current result: **1,295 passed**.

| File | What it checks |
|---|---|
| `test_energy_hand_calc.py` | Energy and delay worked out by hand from the radio constants (idle wake-up, two-packet wake-up, always-on idle and with TX, warm-up exclusion). Expected values are written out, not computed with the simulator's formulas. |
| `test_config.py` | Slot capacity is 3; packet airtime 1.92 ms; capacity formula for other slot lengths and packet sizes; capacity never below 1. |
| `test_traffic.py` | Same seed gives the same arrivals; every node gets its own trace; arrivals do not depend on the policy; arrival times pinned to the generator that reproduced `results.csv`; Poisson rates within 2% of 0.2 and 4 pkt/s; bursty long-run rate; bursty traffic is burstier than Poisson. |
| `test_accounting.py` | generated = delivered + dropped + pending for every policy; ratio columns match counts; overflow with a small queue; packets beyond slot capacity wait; warm-up packets not counted; always-on equals fixed k=1 delay; frame-count quirk. |
| `test_tossim_log_check.py` | The TOSSIM log parser on a hand-written log with known answers, plus the deadline boundaries (eligible only when the deadline is strictly before the horizon, as in the original; on time at exactly the deadline), nearest-rank P95 and exact time parsing. |
| `test_tossim_batch_check.py` | `--batch` mode: a missing log, a whole missing seed folder or a log without a reference row fails the check; scope by seed and traffic; policy-name aliases and sweep rows; absolute tolerances (99.996 % does not pass for a published 100 %). |
| `test_published_tossim_csv.py` | Published TOSSIM CSVs: energy follows `60·ON + 0.06·OFF + 0.1·starts` in all 240 rows; ON + OFF covers each sensor from boot to 60 s; delivery, duty-cycle and deadline-miss columns agree with their counts in all 480 rows. |

Policy-rule tests (queue thresholds, deadline cap, timer behaviour) are
Bartu's task B1 and are not duplicated here.

### How strong are the tests? (mutation check)

To check that the tests would actually catch mistakes, I planted 21
small errors one at a time in a throwaway copy (wrong currents, ACK not
charged, overflow not counted, slot capacity +1, warm-up ignored, traffic
seeding changed, and parser errors such as counting duplicate RX, including
the sink's radio, off-by-one P95, the wrong deadline boundaries, ignoring
missing or unexpected logs, and a value-scaled or too loose tolerance).
The suite fails for **21 of 21**. Earlier rounds found gaps (traffic
seeding, P95 and boundaries, then the three PR #3 review points); the
tests above were added to close them.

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

### Check on the real V1 logs

On the 240 raw logs from my clean run (section 4), the parser agrees with
the published data in every run and every checked column:

| Reference | Runs | Columns | Mismatches |
|---|---:|---|---:|
| `results_smoke/experiments.csv` (my smoke run) | 24 | generated, delivered, overflow, PDR, mean/P95 latency, violation, on-time, radio ON/OFF time, duty cycle, wake-ups, energy | 0 |
| `published_results/experiments.csv` | 240 | same as above | 0 |
| `published_results/combined_480_with_deadline.csv` | 240 | eligible packets, eligible on time, eligible missed, deadline miss rate, plus the shared packet, latency, wake-up and energy columns | 0 |

So the published PDR, latency, energy and eligible-packet deadline miss
rate can be recomputed from the raw logs by an independent implementation.
Each check also confirms that no expected log is missing.

### Changes after review (PR #3)

| Review point | Change | Effect on the results |
|---|---|---|
| Missing logs were not detected | `--batch` now builds the expected runs from the reference CSV (four primary policies, optional `--seeds` / `--traffic` scope) and fails on a missing log, a log without a reference row, or an empty folder | none: 240/240 and 24/24 present |
| Eligibility boundary | now `generation + deadline < horizon`, as in `analyze_all_deadlines.py` (I had used `<=`); on time stays inclusive (`latency <= D`), as in the original | none: no packet has its deadline exactly at the horizon |
| Tolerance scaled with the value | absolute tolerances: 5e-5 (half a unit in the 4th decimal) for the five rounded columns; 1e-9 for ON/OFF time, duty cycle and deadline miss rate; 1e-6 mJ for energy | none: still 0 mismatches |

With the old version, a deleted log and a 99.996 % PDR against a published
100.0000 % both passed with exit code 0; both now fail (exit code 1). The
regression tests are in `test_tossim_batch_check.py` and
`test_tossim_log_check.py`. The TOSSIM simulations were not re-run.

---

## 4. TOSSIM V1 re-run in a clean container (S2)

Full details and checksums: [`REPRODUCTION_MANIFEST.md`](REPRODUCTION_MANIFEST.md).

### Commands

```sh
docker pull --platform linux/amd64 ucmercedandeslab/tinyos:tossim
docker run --platform linux/amd64 -dit --name wsn-repro ucmercedandeslab/tinyos:tossim /bin/bash
docker exec wsn-repro mkdir -p /workspace/wsn
git archive HEAD tossim | docker exec -i wsn-repro tar -x -C /workspace/wsn --strip-components=1
docker exec wsn-repro bash -c 'cd /workspace/wsn && sha256sum -c SOURCE_SHA256.txt'
# inside the container, in /workspace/wsn/AdaptiveSleep_Experiments:
python run_batch.py 2 15 results_smoke
python run_batch.py 20 60 results_batch     # stops at traffic validation, see below
python recover_batch.py                     # documented recovery, conditions checked first
python summarize_batch.py
```

`git archive` copies the committed `tossim/` folder, so no local edits can
slip into the container.

### Results

| Check | Expected | Got |
|---|---|---|
| Image digest | `sha256:47d522e3…a851b` (tossim/README.md) | same |
| Source files vs `SOURCE_SHA256.txt` | 33 match | 33 match |
| Python / nesC | 2.7.9 / 1.3.6 | 2.7.9 / 1.3.6 |
| Smoke run | 24 runs, validation passes | 24 runs, all PASS (58 s) |
| Core run | 240 runs | 240 runs, all logs complete (4 min) |
| Traffic validation | historical: 2 comparisons 8 ns over | **same**: 2 comparisons 8 ns over (see below) |
| `experiments.csv` (240 rows) | published | **identical** |
| `summary_statistics.csv` | published | **identical** |
| `paired_comparison.csv` | published | **identical** |

The V1 core results are reproducible exactly, not just within rounding.

### The 8 ns timestamp mismatch

The batch stopped at traffic validation, as in the original run:
`seed_44/bursty`, policy 2 (Queue-aware), largest generation-time
difference 976,571 ns against a tolerance of 976,563 ns. After recovery, the
only two comparisons over the strict tolerance are seed 44 and seed 46,
both bursty, both Queue-aware, both 976,571 ns. That is the same count and
size as the historical batch, so the effect is deterministic, not a fault
of one machine.

I checked the recovery conditions before running `recover_batch.py`: the
same failure, all 240 raw logs present, every log ending with "Radio
simulation finished", and no `experiments.csv`. No packets were missing or
extra in any comparison.

What the logs show (seed 44, bursty):

- Node 14, packet 213 was generated at 57.735000010 s under Always-on and at
  57.735976581 s under Queue-aware: one 1/1024 s timer tick
  (976,562.5 ns) later, plus 9 ns.
- Of the 4,540 packets in that comparison, 4,353 have identical
  generation times, 117 differ by 20 ns or less, 67 by about one tick
  (976,561–976,563 ns, which is why the tolerance is 976,563 ns), 2 by
  less than a tick, and 1 by 976,571 ns. Generation times carry small
  offsets of 7–20 ns (e.g. `...000009`, `...000010`, `...976572`).
- Across all 180 comparisons the packet sets (node, sequence) are
  identical, and only these two comparisons exceed 976,563 ns.
- The failing comparison is a normal one-tick shift where the two
  offsets differ by 9 ns.

So the mismatch looks like a nanosecond-scale offset in event times added
to an ordinary one-tick timer shift, not lost or reordered traffic. Where
the small offsets come from inside TOSSIM is still not established.

---

## 5. Still to do

- [ ] Share the raw logs (`reproduction/tossim/results_batch/`, about 590 MB)
      with Atabey (V2 needs the Always-on reference logs) and Bartu (sweeps);
      not on GitHub. They can check their copy with
      `shasum -a 256 -c reproduction/tossim_v1_raw_logs.sha256`
      run inside `results_batch/`.
- [ ] Write the infrastructure/energy section of the report (18 Dec)
- [ ] Methods presentation, 2–4 minutes (19–20 Dec)
- [ ] Open the PR when ready; review one PR from Bartu or Atabey
