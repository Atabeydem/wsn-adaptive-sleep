# Scheduling-policy analysis (Python)

Additional Python experiments for the CE605 final report (Section 6 and Section 11 of the report). Author: Bartu Nurgün.

`policy_experiments.py` adds 3,000 Python runs that separate the parts of the QDA policy. All new code is in `sim/extensions.py`; no existing file is modified. It adds two policy variants, **Age-only** (`AgeOnly`, packet-age bound only, no queue rule) and **QDA without arrival hook** (`JointNoArrival`, arrivals during sleep cannot bring the wake-up forward), a config with an optional per-slot `batch_limit` (`ExtConfig`), and a copy of the simulator's `run` that also reports `dmr_eligible`, a censoring-aware deadline miss rate with the same definition as the TOSSIM DMR. With the original policies and default settings it reproduces `results.csv` exactly.

Mean DMR (%) over 20 seeds, `D = 2 s`, `Q = 30`, `q_th = 6`, `B = 3` (power per node in mW in brackets):

| Traffic | Queue-only | Age-only | QDA without arrival hook | QDA (Joint) |
|---|---:|---:|---:|---:|
| Low | 37.96 (0.1212) | 0.00 (0.1245) | 37.51 (0.1212) | 0.00 (0.1246) |
| High | 0.00 (0.8318) | 0.00 (0.7251) | 0.01 (0.8309) | 0.00 (0.8318) |
| Bursty | 4.17 (0.2844) | 0.02 (0.2692) | 23.40 (0.2792) | 0.00 (0.2861) |

- The packet-age signal is what removes deadline misses; the queue rule mainly lowers latency under load (for example, 1.17 s to 0.34 s mean delay under high traffic) at a 6-15% power cost.
- Without arrival rescheduling the misses return, matching the TOSSIM V2 ablation.
- Serving one packet per wake-up (`B = 1`) raises QDA's bursty DMR to about 51%; `B = 2` brings it back to 0.8%.
- Queue-only's bursty DMR ranges from 2% to 39% across `q_th` in {2, 3, 6, 12, 24}; QDA stays at or below 0.0003% for every threshold.
- For QDA and both queue-only baselines, the new DMR differs from the original Python miss metric by at most 0.06 percentage points on average.

![Python queue-threshold sweep](report_additions/py_threshold.png)

![TOSSIM V2 energy versus DMR Pareto front](report_additions/tossim_pareto.png)

[Policy experiments CSV](policy_experiments.csv) · [Report tables and numbers](report_additions/)

## Reproducing

To run the scheduling-policy experiments and regenerate the report tables and figures (needs `pandas` and `scipy` in addition to `requirements.txt`):

```sh
python -m pip install -r requirements-analysis.txt
python policy_experiments.py --seeds 20 --out policy_experiments.csv
python report_additions.py
```

`report_additions.py` writes LaTeX tables, the threshold and Pareto figures, and an estimated battery lifetime (radio only, 2xAA = 27 kJ) to `report_additions/`. A full run takes about 3 minutes on two cores.

## Files

```text
sim/extensions.py            New policies (AgeOnly, JointNoArrival), ExtConfig with batch_limit, run() with dmr_eligible
policy_experiments.py         Policy ablation, batch, threshold and capacity sweeps (3,000 runs)
policy_experiments.csv        Results of the policy experiments
report_additions.py           Report tables, threshold and Pareto figures, lifetime estimate
report_additions/             Output of report_additions.py
requirements-analysis.txt     Extra packages for the two scripts
POLICY_ANALYSIS.md            This file
```

## Suggested TOSSIM follow-up

The Python results suggest further TOSSIM tests: a queue-aware V2 baseline with arrival rescheduling, thresholds scaled with queue capacity, Poisson arrivals, larger networks, sink ACKs and a T-MAC-style timeout baseline.
