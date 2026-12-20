# Reproduction manifest: TOSSIM V1 core (S2)

Clean re-run of the V1 primary experiments by Sherzod Esanov, 17 December 2026.
Results and discussion: [`REPRODUCTION_NOTES.md`](REPRODUCTION_NOTES.md).

## Source

| Item | Value |
|---|---|
| Repository | github.com/Atabeydem/wsn-adaptive-sleep |
| Commit used for `tossim/` | `3a58ab98e0626a4e8a1e69d749dbb03b00f778ff` (`main`) |
| How copied into the container | `git archive HEAD tossim` (committed files only) |
| `SOURCE_SHA256.txt` check | 33 / 33 files OK |
| Application folder | `AdaptiveSleep_Experiments/` |

## Environment

| Item | Value |
|---|---|
| Host | macOS, Apple Silicon (arm64), 12 cores, Docker 29.7.2 |
| Image | `ucmercedandeslab/tinyos:tossim` |
| Image digest | `sha256:47d522e3f57d12942badefd1a5f33d0aa149e5fe766a43bb79d9c0eb651a851b` (same as `tossim/README.md`) |
| Image ID | `sha256:f88bdcfe87f21a4aad9072957003c236b5de02c783613cb34ec94f57fb186f75` |
| Platform | `linux/amd64` under emulation |
| Container | `wsn-repro` (new; the reference container was not touched) |
| OS in container | Debian GNU/Linux 8 (jessie) |
| Python / nesC / gcc | 2.7.9 / 1.3.6 / 4.9.2 |
| Build target | `make micaz sim` (12 builds: 3 traffic × 4 policies) |

## Runs

| Batch | Command | Runs | Seeds | Duration | Start (UTC) | End (UTC) | Outcome |
|---|---|---:|---|---:|---|---|---|
| Smoke | `python run_batch.py 2 15 results_smoke` | 24 | 42–43 | 15 s | 17:32:02 | 17:33:00 | all PASS |
| Core | `python run_batch.py 20 60 results_batch` | 240 | 42–61 | 60 s | 17:33:11 | 17:37:11 | all simulated; validation stopped at seed 44 bursty (8 ns) |
| Recovery | `python recover_batch.py` | — | — | — | — | — | 180 / 180 PASS; 2 strict violations (seed 44 and 46, bursty, Queue-aware, 976,571 ns) |
| Summary | `python summarize_batch.py` | — | — | — | — | — | OK |

Traffic: low 0.5 pkt/s, high 2 pkt/s, bursty 8 pkt/s for 2 s then 1 pkt/s for 3 s.
20 sensors (IDs 1–20), sink ID 0. Policies 0 Always-on, 1 Fixed Sleep (2 s),
2 Queue-aware, 3 Queue + Delay-aware.

## Outputs

SHA-256 of the result CSVs as the scripts write them (`\r\n` line endings;
git stores the committed copies with `\n`, so those hash differently):

```text
451cd423ffd5666efc7cc9d68ccfe741a967c058f12d4b9c6ff1ec2a220a7844  results_batch/experiments.csv
948ff1b1c600e7f5d71f338f581253899367e40066369bf4eed349c3de8c0949  results_batch/summary_statistics.csv
5a747b9ccd72603773345b0c2fc7a3606a8a46e39c8441682e197f7405ede175  results_batch/paired_comparison.csv
990b859d886f1e4945f3dc6a352cf9c7094aa7d5abbd88bb35fb450843cf02fe  results_smoke/experiments.csv
```

Copies are committed in `reproduction/tossim_v1_results/` (the smoke CSV as
`smoke_experiments.csv`). The three `results_batch` CSVs are identical to the files of the same name in
`tossim/published_results/` (compared with line endings ignored).

Raw logs: 240 × `seed_<s>/<traffic>/raw_<policy>.log` plus the filtered
`policy_<policy>.log` files, about 590 MB in total. Their SHA-256 hashes are
in [`tossim_v1_raw_logs.sha256`](tossim_v1_raw_logs.sha256). The logs are kept
locally in `reproduction/tossim/` (ignored by git) and in the `wsn-repro`
container, and are shared with the team outside GitHub.

To check a copy, run inside the `results_batch` folder:

```sh
shasum -a 256 -c path/to/reproduction/tossim_v1_raw_logs.sha256
```
