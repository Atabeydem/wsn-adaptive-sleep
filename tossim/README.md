# TinyOS / TOSSIM evaluation

This directory preserves the nesC applications and Python 2 experiment drivers used for the TOSSIM evaluation of queue- and delay-aware adaptive sleep scheduling. The root-level Python TDMA simulator is a separate implementation, not an identical port. See [model comparison](MODEL_COMPARISON.md).

## Environment

Historical environment: Docker image `ucmercedandeslab/tinyos:tossim` (observed digest `sha256:47d522e3f57d12942badefd1a5f33d0aa149e5fe766a43bb79d9c0eb651a851b`), TinyOS at `/opt/tinyos-main`, nesC 1.3.6, Python 2.7.9, `make micaz sim`. Generated `TOSSIM.py` and native bindings are intentionally not versioned; the build regenerates them. The root-level Python 3 simulator is not run in this legacy Python 2 environment.

## Layout

- `AdaptiveSleep_Experiments/`: four primary policies, batch driver, historical recovery and statistics.
- `AdaptiveSleep_Sensitivity/`: fixed sleep durations of 125, 250, 500 and 1000 ms; the original 2000 ms baseline is in the primary experiments.
- `AdaptiveSleep_Parameters/`: deadline and queue capacity sweeps, plus eligible-packet deadline analysis.
- `published_results/`: original CSV exports and derived summary tables. These are published data, not the raw simulation logs.

Folder names are intentional: the sensitivity scripts reference sibling folders by these names. Source files are unchanged from the supplied archive except that generated SWIG bindings are omitted. `PolicyConfig.h` files reflect the last run's configuration and are overwritten by the batch drivers. Do not interpret them as the defaults for all experiments.

## Running the evaluation

Run inside the legacy Docker environment with this directory copied or mounted into a writable location. For historical reproducibility, keep sibling directories together. From this directory (Linux shell):

```sh
cd AdaptiveSleep_Experiments
python run_batch.py 2 15 results_smoke
python run_batch.py 20 60 results_batch
```

The full primary batch originally completed simulation but stopped at the traffic validation stage because two comparisons exceeded the original 976563 ns tolerance by 8 ns. The separately supplied `recover_batch.py` checks all 240 logs and packet identities, uses a documented 20 ns additional margin (976583 ns total), and exports the CSV without rerunning simulation. If this exact validation condition recurs, inspect the logs and run `python recover_batch.py` only when all simulation logs exist and `results_batch/experiments.csv` does not exist. Do not use recovery for unrelated build or simulation failures. The cause of the nanosecond timing difference was not independently established. Never delete existing output directories to bypass the overwrite guard.

After a successful full primary batch or recovery, continue from `AdaptiveSleep_Experiments/`:

```sh
python summarize_batch.py
cd ../AdaptiveSleep_Sensitivity
python run_sensitivity.py 1 results_sensitivity_smoke
python run_sensitivity.py 20 results_sensitivity_batch
cd ../AdaptiveSleep_Parameters
python run_parameters.py 1 results_parameters_smoke
python run_parameters.py 20 results_parameters_batch
python analyze_all_deadlines.py
```

These scripts require the raw/filtered reference logs in the original output directories. Published CSVs alone are not sufficient to rerun log analyses. The parameter script produces 840 rows: 540 new simulations and 300 reanalyses, including 120 original baseline rows and 180 deadline evaluations of unchanged queue-aware runs. There are 1020 unique TOSSIM runs excluding pilots and reused traces: 240 primary + 240 additional fixed sleep + 540 parameter simulations.

## Measurement and limitations

20 sensors, one always-on sink, 60 s main runs, seeds 42–61. Single-hop shared radio medium, fixed link gains and repeated noise trace. Arrivals are deterministic and the seeds vary simulator randomness. Energy is a sensor-radio estimate: `60 mW * ON_seconds + 0.06 mW * OFF_seconds + 0.1 mJ * radio_starts` summed across sensors, excluding the sink. Startup energy includes initial radio starts; reported wakeups exclude them. No physical mote measurements, CPU energy accounting, or per-state TX/RX power separation. PDR counts unique sink receptions divided by generated packets. Mean and P95 latency are conditional on reception; P95 uses nearest rank. Legacy deadline violation is conditional on delivered packets; eligible-packet deadline miss includes packets not received by the deadline and excludes those whose deadline has not elapsed by the horizon. Statistics use seed-level means and unadjusted Student-t 95% intervals.

The scheduler cannot change an already scheduled sleep on arrival, and the minimum sleep/active/guard times do not guarantee deadlines. The queue thresholds remain fixed when capacity changes. Deadline sweeps change both the proposed scheduler and the evaluation threshold. These are simulation-specific results, not evidence of equivalent performance on physical hardware or all network configurations.

## Provenance

`SOURCE_SHA256.txt` records the hashes of the 33 supplied non-generated source/build files. No raw logs or generated binaries are included here; retain the original Docker container and a separate backup of the experiment outputs. The integration archive has been checked for matching source bytes, but has not been compiled or rerun in a fresh TinyOS container.

## V2 extension
V1 instructions above remain historical. V2 is in [AdaptiveSleep_V2](AdaptiveSleep_V2/README_TR.md); 600 final CSV records and reproducible statistics are in [v2_analysis](v2_analysis/README.md). Run V1 reference experiments first when regenerating V2 60 s runs.
