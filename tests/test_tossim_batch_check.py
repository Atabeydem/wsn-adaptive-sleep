"""--batch mode of reproduction/tossim_log_check.py.

Regression tests for the PR #3 review:
  1. a missing log must fail the check (not just be skipped);
  2. (eligibility boundary: see test_tossim_log_check.py);
  3. values rounded to 4 decimals are compared with an absolute tolerance,
     so 99.996 % does not pass for a published 100 %.
"""
import csv
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "reproduction"))
import tossim_log_check as tlc  # noqa: E402

ROUNDED = ["delivery_rate_pct", "mean_latency_s", "p95_latency_s",
           "deadline_violation_pct", "on_time_delivery_pct"]


def make_log(n_packets=3, n_received=3):
    """A small valid log: one sensor, n packets, the first n_received delivered."""
    lines = ["0:0:0.100000000 DEBUG (1): Node 1 booted.",
             "0:0:0.100000000 DEBUG (1): RADIO_ON: node=1 queue=0"]
    for i in range(1, n_packets + 1):
        lines.append(f"0:0:1.{i:09d} DEBUG (1): ENQUEUE: node=1 seq={i} queue=1 radio=1")
    for i in range(1, n_received + 1):
        lines.append(f"0:0:2.{i:09d} DEBUG (0): RX: sink=0 source=1 seq={i}")
    return "\n".join(lines) + "\n"


def reference_row(seed, traffic, policy, log_text, overrides=None):
    """A reference CSV row as the original scripts would write it."""
    m = tlc.analyze(log_text.splitlines(), duration_s=60.0, deadline_s=1.0)
    row = {"seed": seed, "traffic": traffic, "policy": policy}
    for k, v in m.items():
        row[k] = "%.4f" % v if k in ROUNDED and v is not None else v
    row.update(overrides or {})
    return row


def build_batch(root, seeds=(42, 43), traffics=("low",), policies=(0, 1, 2, 3)):
    rows = []
    for seed in seeds:
        for traffic in traffics:
            for pid in policies:
                d = root / f"seed_{seed}" / traffic
                d.mkdir(parents=True, exist_ok=True)
                text = make_log()
                (d / f"raw_{pid}.log").write_text(text)
                rows.append(reference_row(seed, traffic, tlc.POLICIES[pid], text))
    return rows


def write_csv(path, rows):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def run(root, ref, **kw):
    out = []
    code = tlc.compare_batch(root, ref, 60.0, 1.0, out=out.append, **kw)
    return code, "\n".join(out)


# --- 1. missing and unexpected logs ------------------------------------------

def test_complete_batch_passes(tmp_path):
    rows = build_batch(tmp_path / "b")
    code, out = run(tmp_path / "b", write_csv(tmp_path / "ref.csv", rows))
    assert code == 0, out
    assert "runs checked: 8" in out and "RESULT: PASS" in out


def test_missing_log_fails(tmp_path):
    rows = build_batch(tmp_path / "b")
    (tmp_path / "b" / "seed_43" / "low" / "raw_2.log").unlink()
    code, out = run(tmp_path / "b", write_csv(tmp_path / "ref.csv", rows))
    assert code == 1
    assert "missing logs: 1" in out
    assert "missing seed_43/low/raw_2.log (Queue-aware)" in out
    assert "RESULT: FAIL" in out


def test_missing_whole_seed_folder_fails(tmp_path):
    rows = build_batch(tmp_path / "b", seeds=(42,))
    rows += build_batch(tmp_path / "other", seeds=(43,))     # in the CSV, not in the batch
    code, out = run(tmp_path / "b", write_csv(tmp_path / "ref.csv", rows))
    assert code == 1 and "missing logs: 4" in out


def test_log_without_reference_row_fails(tmp_path):
    rows = build_batch(tmp_path / "b")
    code, out = run(tmp_path / "b", write_csv(tmp_path / "ref.csv", rows[1:]))
    assert code == 1
    assert "logs without a reference row: 1" in out


def test_empty_results_folder_fails(tmp_path):
    rows = build_batch(tmp_path / "other")
    (tmp_path / "empty").mkdir()
    code, out = run(tmp_path / "empty", write_csv(tmp_path / "ref.csv", rows))
    assert code == 1 and "runs checked: 0" in out


# --- scope -------------------------------------------------------------------

def test_scope_by_seed_and_traffic(tmp_path):
    """Reference covers seeds 42-44 and two traffics; batch has 42-43 low only."""
    rows = build_batch(tmp_path / "b", seeds=(42, 43), traffics=("low",))
    rows += build_batch(tmp_path / "x", seeds=(44,), traffics=("low",))
    rows += build_batch(tmp_path / "y", seeds=(42, 43), traffics=("high",))
    ref = write_csv(tmp_path / "ref.csv", rows)
    assert run(tmp_path / "b", ref)[0] == 1                               # out of scope rows missing
    code, out = run(tmp_path / "b", ref, seeds={42, 43}, traffics={"low"})
    assert code == 0, out
    assert "runs expected: 8" in out


def test_scope_still_detects_missing_log(tmp_path):
    rows = build_batch(tmp_path / "b", seeds=(42, 43, 44))
    (tmp_path / "b" / "seed_42" / "low" / "raw_0.log").unlink()
    ref = write_csv(tmp_path / "ref.csv", rows)
    code, out = run(tmp_path / "b", ref, seeds={42, 43})
    assert code == 1 and "missing seed_42/low/raw_0.log" in out


def test_sweep_rows_and_aliases(tmp_path):
    """combined_480 style: 'Fixed 2000 ms' / 'Proposed' names, plus sweep rows
    such as 'Fixed 125 ms' that have no log in a primary batch."""
    rows = build_batch(tmp_path / "b")
    for r in rows:
        r["policy"] = {"Fixed Sleep": "Fixed 2000 ms",
                       "Queue + Delay-aware": "Proposed"}.get(r["policy"], r["policy"])
    extra = dict(rows[0], policy="Fixed 125 ms")
    code, out = run(tmp_path / "b", write_csv(tmp_path / "ref.csv", rows + [extra]))
    assert code == 0, out
    assert "runs expected: 8" in out


def test_duplicate_reference_rows_are_rejected(tmp_path):
    rows = build_batch(tmp_path / "b")
    with pytest.raises(SystemExit, match="duplicate"):
        run(tmp_path / "b", write_csv(tmp_path / "ref.csv", rows + [rows[0]]))


def test_cli_seed_and_traffic_options(tmp_path, capsys):
    rows = build_batch(tmp_path / "b", seeds=(42,))
    rows += build_batch(tmp_path / "x", seeds=(43,))
    ref = write_csv(tmp_path / "ref.csv", rows)
    args = ["--batch", str(tmp_path / "b"), "--reference", str(ref)]
    assert tlc.main(args) == 1
    assert tlc.main(args + ["--seeds", "42", "--traffic", "low"]) == 0


# --- 3. absolute tolerance -------------------------------------------------------

@pytest.mark.parametrize("col, reference, mine, ok", [
    # the reviewer's example: 99.996 % must not pass for 100 %
    ("delivery_rate_pct", "100.0", 99.996, False),
    ("delivery_rate_pct", "100.0000", 99.996, False),
    ("delivery_rate_pct", "100.0000", 99.99995, True),      # rounds to 100.0000
    ("delivery_rate_pct", "99.9960", 99.99604, True),
    ("delivery_rate_pct", "99.9960", 99.99606, False),     # would print 99.9961
    ("mean_latency_s", "1.4437", 1.44374, True),
    ("mean_latency_s", "1.4437", 1.4438, False),
    ("deadline_violation_pct", "77.9412", 77.94117647, True),
    ("on_time_delivery_pct", "20.6897", 20.69, False),
    # full-precision columns must agree to float rounding only
    ("total_energy_mj", "71653.999976084", 71653.999976084 + 1e-9, True),
    ("total_energy_mj", "71653.999976084", 71654.0, False),
    ("radio_off_time_s", "587.2636236439998", 587.263623644, True),
    ("deadline_miss_rate_pct", "3.4188034188034186", 3.418803418803419, True),
    ("deadline_miss_rate_pct", "3.4188034188034186", 3.4188, False),
    # counts are exact
    ("delivered", "580", 580, True),
    ("delivered", "580", 579, False),
])
def test_value_matches(col, reference, mine, ok):
    assert tlc.value_matches(col, reference, mine) is ok


def test_rounded_pdr_mismatch_is_caught_in_batch(tmp_path):
    """End to end: 24,999 of 25,000 delivered = 99.996 %; CSV says 100.0000."""
    text = make_log(n_packets=25_000, n_received=24_999)
    d = tmp_path / "b" / "seed_42" / "low"
    d.mkdir(parents=True)
    (d / "raw_0.log").write_text(text)
    row = reference_row(42, "low", "Always-on", text, {"delivery_rate_pct": "100.0000"})
    code, out = run(tmp_path / "b", write_csv(tmp_path / "ref.csv", [row]))
    assert code == 1
    assert "delivery_rate_pct: reference=100.0000 mine=99.996" in out
