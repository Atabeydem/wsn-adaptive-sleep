# Tasks: Esanov Sherzod

**Role:** Simulation infrastructure, energy and reproducibility
**Tasks:** S1 (Python simulator) and S2 (TOSSIM V1 in Docker)
**Branch:** `team/simulator-energy`
**Reviewers:** Bartu and Atabey
**Final submission:** 21 December 2026
**Pull request:** [#3](https://github.com/Atabeydem/wsn-adaptive-sleep/pull/3), **merged** into `main` by Atabey on 20 Dec (review points fixed in `46bf252`)

Source: *WSN_Adaptive_Sleep_Reproduction_and_Team_Plan_EN.pdf*, pages 11–13.

---

## Timeline

| Date | Planned work | Status |
|---|---|---|
| 12–13 Dec | Environment setup | ✅ |
| 14–15 Dec | Python + V1 core runs | ✅ (done 17 Dec) |
| 16–17 Dec | Log and energy validation | ✅ |
| 18 Dec | Write the infrastructure/energy report section | ✅ (draft 20 Dec; Sections 4 and 7 in Overleaf 21 Dec) |
| 19–20 Dec | Methods presentation (2–4 min) | ☐ |
| 21 Dec | Review, defense, submission | ⏳ report review done; defense and submission open |

> **S2 blocks others:** Atabey's V2 runs need my V1 Always-on reference logs. Start the Docker batch first.
> If time runs short, do these first: Python smoke run → V1 core → share logs with Atabey.

---

## 0. Setup

- [x] Make a separate working clone, so the published CSVs and figures are never overwritten:
  *Done differently: worked on branch `team/simulator-energy` in the main folder and wrote all outputs to `reproduction/`; published CSVs and figures unchanged (checked in the PR diff).*
  ```sh
  git clone https://github.com/Atabeydem/wsn-adaptive-sleep.git ~/wsn-team
  cd ~/wsn-team
  git switch -c team/simulator-energy
  git rev-parse HEAD          # record this SHA in the manifest
  ```
- [x] Create a Python 3 environment (macOS):
  ```sh
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt pytest
  pip freeze > env_python.txt   # record package versions
  ```

---

## S1: Python simulator

### S1.1 Reproduce the experiments
- [x] `python sanity_checks.py` passes
- [x] Smoke run produces **27 records** (9 policies × 3 scenarios × 1 seed):
  ```sh
  python run_experiments.py --seeds 1 --sim-time 120 --workers 1 --out smoke_results.csv
  ```
- [x] Main sweep produces **540 records** (9 × 3 × 20):
  ```sh
  python run_experiments.py --seeds 20 --sim-time 1800 --out reproduced_results.csv
  ```
- [x] Sensitivity sweep produces **450 records** (5 × 3 deadlines × 3 scenarios × 10):
  ```sh
  python sensitivity.py --seeds 10 --sim-time 1800 --out reproduced_sensitivity.csv
  ```
- [x] `python summarize.py reproduced_results.csv`
- [x] Compare `reproduced_results.csv` with `results.csv`, and `reproduced_sensitivity.csv` with `sensitivity.csv`. Traffic is set by the seed, so they should match exactly. Record any difference.
  *Match: all counts identical; delay columns differ by float rounding only (max 3.3e-14). `summarize.py` output identical. Files differ byte-wise only in line endings (`\r\n` vs `\n`).*
- [x] Do **not** run `plots.py` in the original folder (it overwrites `figures/`).

### S1.2 My contribution: `tests/` (pytest)
There is no `tests/` folder yet, only `sanity_checks.py`. Policy-rule tests belong to Bartu (B1); mine cover simulation, traffic and energy.

- [x] **Energy calculated by hand.** Tiny setup (1 node, a few frames, known arrival times). Work out `V × I × t` per radio state (wake, guard, TX, ACK listen, sleep) on paper and check the simulator gives the same energy.
  - Inputs: V = 3 V, I_TX = 17.4 mA, I_RX = 18.8 mA, I_sleep = 20 µA, packet = 60 B at 250 kbit/s = 1.92 ms, ACK 0.5 ms, guard 1 ms, wake 1 ms.
- [x] **Slot capacity:** `cfg.batch == 3` = floor((10 − 1) / (1.92 + 0.5)). Also check the formula when slot length or packet size changes.
- [x] **Packet accounting:** generated = delivered + dropped + pending at the end, for every policy and scenario.
- [x] **Traffic is reproducible:** the same seed gives identical arrivals, and arrivals don't depend on the policy.
- [x] **Traffic rate:** the average arrival rate is close to the configured one (0.2 and 4 pkt/s Poisson).
- [x] **Overflow:** with a small `q_max` and high traffic, packets are dropped and counted in `dropped`.
- [x] **Always-on vs fixed k=1:** same delay, and always-on uses more energy.
- [x] `pytest tests/` passes
  *1,295 passed; a mutation check catches 21/21 planted errors.*

---

## S2: TOSSIM V1 in Docker

### S2.1 Clean container (Apple Silicon Mac)
The image is built only for x86, so use `--platform linux/amd64`. It runs under emulation and is slower.
- [x] Docker Desktop is running
- [x] Create the container:
  ```sh
  docker image inspect ucmercedandeslab/tinyos:tossim --format "{{.Id}}"   # record the image ID
  docker run --platform linux/amd64 -dit --name wsn-repro ucmercedandeslab/tinyos:tossim /bin/bash
  docker exec wsn-repro mkdir -p /workspace/wsn
  docker cp ./tossim/. wsn-repro:/workspace/wsn/
  docker exec -it wsn-repro bash
  ```
- [x] Inside the container, record the versions (expect Python 2.7.9 and nesC 1.3.6):
  ```sh
  cd /workspace/wsn/AdaptiveSleep_Experiments
  python --version
  nescc --version
  make micaz sim
  ```

### S2.2 Run V1
- [x] Smoke run: **24 runs**
  ```sh
  python run_batch.py 2 15 results_smoke
  ```
- [x] Core run: **240 runs** (4 policies × 3 traffic scenarios × 20 seeds, seeds 42–61)
  ```sh
  python run_batch.py 20 60 results_batch
  python summarize_batch.py
  ```
- [x] Note whether the **8 ns timestamp mismatch** appears again. Do not widen the tolerance. Use `recover_batch.py` only if the same failure occurs, all 240 logs exist and the CSV is missing.
  *It did: same 2 comparisons (seed 44 and 46, bursty, Queue-aware, 976,571 ns). Conditions checked, then recovered.*
- [x] Compare the new `experiments.csv` with `tossim/published_results/experiments.csv`
  *Identical, as are `summary_statistics.csv` and `paired_comparison.csv`.*

### S2.3 Archive and share the logs
- [x] Copy the raw logs and CSVs out of the container:
  ```sh
  mkdir -p ~/wsn-repro-results
  docker cp wsn-repro:/workspace/wsn/AdaptiveSleep_Experiments/results_smoke ~/wsn-repro-results/
  docker cp wsn-repro:/workspace/wsn/AdaptiveSleep_Experiments/results_batch ~/wsn-repro-results/
  ```
- [x] Share the V1 core raw logs with **Atabey** (needed for V2) and **Bartu** (needed for sweeps). Use a shared drive, **not GitHub**.
  *Done: 68 MB archive + README in Google Drive (anyone with the link can view); link and setup steps in the PR #3 description.*
  *Logs are in `reproduction/tossim/results_batch/` (~590 MB); checksums in `reproduction/tossim_v1_raw_logs.sha256`.*
- [x] Write a **manifest** (`REPRODUCTION_MANIFEST.md`) containing:
  - commit SHA, Docker image ID, nesC and Python versions, host machine (arm64 with amd64 emulation)
  - seeds, run counts (24 smoke and 240 core), timings
  - whether the 8 ns mismatch happened again
  - checksums of the result CSVs

### S2.4 My contribution: independent log parser
- [x] Write a new **Python 3** script from scratch (do not copy `analyze_energy.py`) that reads the raw logs and computes:
  - **PDR** = unique packets received by the sink / generated packets
  - **Energy (mJ)** = `60 × ON_s + 0.06 × OFF_s + 0.1 × start_count`, summed over sensors 1–20; **exclude the sink (node 0)**
  - Initial radio start-up counts toward energy, but not toward the wake-up count
- [x] Compare its output with the existing CSV for all 240 runs and record the differences
  *0 mismatches against `experiments.csv` and `combined_480_with_deadline.csv`; missing logs now fail the check (PR review fix).*
- [x] Add a test that runs the parser on a small **hand-written log with known answers**
- [x] Optional: check that the deadline-miss rate counts lost packets and leaves out packets whose deadline is after the end of the simulation

---

## Pull request

Branch `team/simulator-energy` → `main`, reviewed by Bartu and Atabey.

**Include:**
- [x] `tests/` (pytest)
- [x] the independent log parser and its test
- [x] reproduced CSVs, or a comparison summary (matches and differences)
- [x] `REPRODUCTION_MANIFEST.md`
- [x] `REPRODUCTION_NOTES.md`: commands run, what matched, what didn't
- [x] a PR description listing the files, test commands, outputs and findings

**Do not include:**
- raw radio logs or compiled binaries
- unchanged reference code committed again as new work
- changes to the original published CSVs or figures
- the team plan PDF (unless the team agrees)

---

## Report, presentation and review

- [x] **Report section (18 Dec):** simulation infrastructure, traffic, energy model, reproducibility results. Label reproduced and historical results separately.
  *Draft in `reproduction/report_section_S1_S2.tex` (merged with PR #3). Still to add: AI-tool disclosure in the contribution paragraph.*
- [x] **Team report in Overleaf: Section 4 (Experimental Methodology) and Section 7 (Reproducibility and Verification)**
  *Written 20 Dec. Revised 21 Dec after Atabey's two reviews: MICAz setup, run breakdowns, eligible-DMR definitions, traffic-check wording, test counts, passive voice. All cross-references resolve and the compile has no errors. Copies in `reproduction/report/` on this branch.*
- [ ] **Methods presentation (19–20 Dec):** 2–4 minutes
- [ ] **Review** at least one PR from Bartu or Atabey
  - Bartu's `feature/python-policy-analysis` was merged as PR #4 on 20 Dec without my review; review the next open PR instead
- [ ] Prepare to answer at least one **defense question outside my area** (e.g. how V2 arrival rescheduling works, or why batch-only makes deadline misses worse)

---

## Rules to remember

- Keep the original `main` branch and the published CSVs unchanged; use a separate clone, container and output folders.
- Record only work I actually did; reproduction does not count as having developed the original code.
- Python and TOSSIM results are separate models; never pool or compare them as one experiment.
- Energy is modelled, not measured. No deadline guarantee is claimed.
