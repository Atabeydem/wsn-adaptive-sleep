"""Compare a reproduced Python CSV with the published one, value by value.

    python reproduction/compare_python_csv.py results.csv reproduction/python/reproduced_results.csv

Rows are matched by (scenario, deadline, policy, seed); deadline only
when the CSV has that column (sensitivity.csv). Every value must be identical
or differ by floating-point rounding only (relative tolerance, default
1e-9, which is far below a change of one in any count column). Line endings are ignored.
Exit code 0 when everything matches.
"""
import argparse
import csv
import math
import sys

KEY = ("scenario", "deadline", "policy", "seed")


def load(path):
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    key = [k for k in KEY if rows and k in rows[0]]
    out = {tuple(r[k] for k in key): r for r in rows}
    if len(out) != len(rows):
        raise SystemExit(f"{path}: rows are not unique by {key}")
    return out


def compare(published, reproduced, rel_tol=1e-9):
    a, b = load(published), load(reproduced)
    report = {"rows_published": len(a), "rows_reproduced": len(b),
              "missing": sorted(set(a) - set(b)), "extra": sorted(set(b) - set(a)),
              "exact_cells": 0, "rounding_cells": 0, "max_rel_diff": 0.0,
              "mismatches": []}
    for key in sorted(set(a) & set(b)):
        ra, rb = a[key], b[key]
        if list(ra) != list(rb):
            report["mismatches"].append((key, "columns", list(ra), list(rb)))
            continue
        for col, x in ra.items():
            y = rb[col]
            if x == y:
                report["exact_cells"] += 1
                continue
            try:
                fx, fy = float(x), float(y)
            except ValueError:
                report["mismatches"].append((key, col, x, y))
                continue
            if math.isnan(fx) and math.isnan(fy):
                report["exact_cells"] += 1
                continue
            rel = abs(fx - fy) / max(abs(fx), abs(fy), 1e-300)
            report["max_rel_diff"] = max(report["max_rel_diff"], rel)
            if rel <= rel_tol:
                report["rounding_cells"] += 1
            else:
                report["mismatches"].append((key, col, x, y))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("published")
    ap.add_argument("reproduced")
    ap.add_argument("--rel-tol", type=float, default=1e-9)
    a = ap.parse_args(argv)
    r = compare(a.published, a.reproduced, a.rel_tol)
    print(f"rows: published {r['rows_published']}, reproduced {r['rows_reproduced']}")
    print(f"missing rows: {len(r['missing'])}, extra rows: {len(r['extra'])}")
    print(f"identical cells: {r['exact_cells']}")
    print(f"cells differing only by rounding (<= {a.rel_tol:g} relative): {r['rounding_cells']}")
    print(f"largest relative difference: {r['max_rel_diff']:.3g}")
    print(f"real mismatches: {len(r['mismatches'])}")
    for m in r["mismatches"][:20]:
        print("  ", m)
    ok = not (r["missing"] or r["extra"] or r["mismatches"])
    print("RESULT:", "MATCH" if ok else "DIFFERENT")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
