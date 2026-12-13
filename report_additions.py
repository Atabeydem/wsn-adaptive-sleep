"""Tables, figures and numbers for the sections added to the final report.

    python report_additions.py          # reads policy_experiments.csv + TOSSIM CSVs
Outputs go to report_additions/ (figures as PDF+PNG, tables as .tex, numbers.txt).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

OUT = "report_additions"
os.makedirs(OUT, exist_ok=True)
C = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]   # validated categorical order
MK = ["o", "s", "^", "D", "v"]
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6,
                     "axes.edgecolor": "#888888", "lines.linewidth": 2})
SC = ["low", "high", "bursty"]
NUM = open(os.path.join(OUT, "numbers.txt"), "w")


def note(*a):
    print(*a)
    print(*a, file=NUM)


def ci(x):
    x = np.asarray(x, float)
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return x.mean(), x.mean() - h, x.mean() + h


# ---------------------------------------------------------------- Python
d = pd.read_csv("policy_experiments.csv")
d["dmr"] = 100 * d.dmr_eligible
d["old"] = 100 * d.deadline_miss_ratio
d["pw"] = d.avg_power_mW
d["pdr"] = 100 * d.delivery_ratio

m = d[d.family == "main"]
diff = (m.dmr - m.old).abs()
note(f"[metric] max |DMR_eligible - old miss| per run = {diff.max():.4f} pp; "
     f"max over policy means = {m.groupby(['scenario','policy'])[['dmr','old']].mean().diff(axis=1).abs().max().max():.4f} pp")

NAMES = {"queue_only": "Queue-only", "age_only": "Age-only (new)", "joint": "QDA (Joint)",
         "joint_no_arrival": "QDA, no arrival hook (new)", "queue_only_fair": "Fair queue-only"}
ORDER = ["queue_only", "queue_only_fair", "age_only", "joint_no_arrival", "joint"]

# Table: policy ablation
a = d[d.family == "ablation"]
g = a.groupby(["deadline", "scenario", "policy"])[["pw", "mean_delay_s", "p95_delay_s", "dmr"]].mean()
lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
         r"Traffic & Policy & Power (mW) & Mean (s) & P95 (s) & DMR (\%) \\", r"\midrule"]
for D in (1.0, 2.0):
    lines.append(rf"\multicolumn{{6}}{{l}}{{\emph{{Deadline $D={D:g}$ s}}}} \\")
    for s in SC:
        for p in ORDER:
            r = g.loc[(D, s, p)]
            lines.append(f"{s.capitalize()} & {NAMES[p]} & {r.pw:.5f} & {r.mean_delay_s:.4f} & "
                         f"{r.p95_delay_s:.4f} & {r.dmr:.4f} \\\\")
        if s != "bursty":
            lines.append(r"\addlinespace")
    if D == 1.0:
        lines.append(r"\midrule")
lines += [r"\bottomrule", r"\end{tabular}"]
open(f"{OUT}/py_ablation.tex", "w").write("\n".join(lines))

for D in (1.0, 2.0):
    for s in SC:
        j = a[(a.deadline == D) & (a.scenario == s) & (a.policy == "joint")].set_index("seed")
        for other in ("age_only", "queue_only", "joint_no_arrival"):
            o = a[(a.deadline == D) & (a.scenario == s) & (a.policy == other)].set_index("seed")
            dp = ci(100 * (j.pw - o.pw) / o.pw)
            dd = ci(j.dmr - o.dmr)
            note(f"[paired D={D} {s}] Joint - {other}: power {dp[0]:+.2f}% [{dp[1]:+.2f},{dp[2]:+.2f}], "
                 f"DMR {dd[0]:+.4f} pp [{dd[1]:+.4f},{dd[2]:+.4f}]")

# Table: batch limit
b = d[d.family == "batch"]
gb = b.groupby(["policy", "batch", "scenario"])[["pw", "dmr"]].mean()
lines = [r"\begin{tabular}{lrrrrrrr}", r"\toprule",
         r" & & \multicolumn{2}{c}{Low} & \multicolumn{2}{c}{High} & \multicolumn{2}{c}{Bursty} \\",
         r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){7-8}",
         r"Policy & $B$ & mW & DMR (\%) & mW & DMR (\%) & mW & DMR (\%) \\", r"\midrule"]
for p in ("queue_only", "joint_no_arrival", "joint"):
    for B in (1, 2, 3):
        cells = " & ".join(f"{gb.loc[(p, B, s)].pw:.4f} & {gb.loc[(p, B, s)].dmr:.3f}" for s in SC)
        lines.append(f"{NAMES[p].replace(' (new)', '')} & {B} & {cells} \\\\")
    if p != "joint":
        lines.append(r"\addlinespace")
lines += [r"\bottomrule", r"\end{tabular}"]
open(f"{OUT}/py_batch.tex", "w").write("\n".join(lines))

# Figure: threshold sweep
t = d[d.family == "threshold"]
gt = t.groupby(["scenario", "policy", "q_th"])[["dmr", "pw"]].mean().reset_index()
fig, ax = plt.subplots(2, 3, figsize=(7.2, 4.0), sharex=True)
for i, s in enumerate(SC):
    for k, p in enumerate(("queue_only", "joint")):
        x = gt[(gt.scenario == s) & (gt.policy == p)]
        lab = NAMES[p]
        ax[0, i].plot(x.q_th, x.dmr, color=C[k], marker=MK[k], ms=5, label=lab)
        ax[1, i].plot(x.q_th, x.pw, color=C[k], marker=MK[k], ms=5, label=lab)
    ax[0, i].set_title(s.capitalize(), fontsize=9)
    ax[1, i].set_xscale("log", base=2)
    ax[1, i].set_xticks([2, 3, 6, 12, 24]); ax[1, i].set_xticklabels(["2", "3", "6", "12", "24"])
    ax[1, i].set_xlabel(r"Queue threshold $q_{th}$")
ax[0, 0].set_ylabel("DMR (%)")
ax[1, 0].set_ylabel("Power per node (mW)")
ax[0, 0].legend(frameon=False, fontsize=8)
fig.tight_layout()
for e in ("pdf", "png"):
    fig.savefig(f"{OUT}/py_threshold.{e}", dpi=200)
plt.close(fig)

# Table: capacity with fixed vs scaled threshold
c = d[d.family == "capacity"]
gc = c.groupby(["q_max", "th_mode", "policy", "scenario"])[["pw", "dmr", "mean_delay_s"]].mean()
lines = [r"\begin{tabular}{rlrlrrrr}", r"\toprule",
         r"$Q$ & Threshold & $q_{th}$ & Policy & Low DMR & Bursty DMR & Bursty mean (s) & Bursty mW \\",
         r"\midrule"]
for Q in (10, 30, 60):
    for mode in ("fixed", "scaled"):
        qth = 6 if mode == "fixed" else max(1, round(Q / 5))
        for p in ("queue_only", "joint"):
            lo, bu = gc.loc[(Q, mode, p, "low")], gc.loc[(Q, mode, p, "bursty")]
            lines.append(f"{Q} & {mode} & {qth} & {NAMES[p]} & {lo.dmr:.3f} & {bu.dmr:.3f} & "
                         f"{bu.mean_delay_s:.4f} & {bu.pw:.4f} \\\\")
    if Q != 60:
        lines.append(r"\addlinespace")
lines += [r"\bottomrule", r"\end{tabular}"]
open(f"{OUT}/py_capacity.tex", "w").write("\n".join(lines))

# ---------------------------------------------------------------- lifetime
BATTERY_J = 2500e-3 * 3600 * 3.0            # 2xAA in series: 2500 mAh at 3 V = 27 kJ
note(f"[lifetime] battery energy = {BATTERY_J:.0f} J")


def days(p_w):
    return BATTERY_J / p_w / 86400


v2 = pd.read_csv("tossim/v2_analysis/data/v2_combined.csv")
v2["obs"] = v2.radio_on_time_s + v2.radio_off_time_s          # summed over 20 sensors
v2["p_node_mW"] = 1e3 * v2.energy_j / v2.obs                  # mean radio power per sensor
v1 = pd.read_csv("tossim/v2_analysis/data/tossim_main_fixed.csv")
qv1 = v1[v1.policy == "Proposed"].copy()
note(f"[V1 policies] {sorted(v1.policy.unique())}")
# V1 file has no radio-on/off columns; use the V2 observation time of the same seed/traffic
obs = v2[v2.policy == "Always-on"].set_index(["traffic", "seed"]).obs
qv1["p_node_mW"] = 1e3 * qv1.energy_j / qv1.set_index(["traffic", "seed"]).index.map(obs).values

main_pols = ["Always-on", "Fixed 125 ms", "Fixed 250 ms", "Fixed 500 ms", "Fixed 1000 ms",
             "Fixed 2000 ms", "Queue-aware", "QDA V2"]
v2m = v2[v2.policy.isin(main_pols)]
note(f"[V2 policies] {sorted(v2.policy.unique())}")
lt = v2m.groupby(["traffic", "policy"]).p_node_mW.mean()
lines = [r"\begin{tabular}{lrrrrrr}", r"\toprule",
         r" & \multicolumn{2}{c}{Low} & \multicolumn{2}{c}{High} & \multicolumn{2}{c}{Bursty} \\",
         r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}\cmidrule(lr){6-7}",
         r"Policy & mW & Days & mW & Days & mW & Days \\", r"\midrule"]
rows = [("QDA V1", qv1.groupby("traffic").p_node_mW.mean())] + \
       [(p, lt.xs(p, level="policy")) for p in main_pols]
for name, ser in rows:
    cells = " & ".join(f"{ser[s]:.2f} & {days(ser[s] / 1e3):.0f}" for s in SC)
    lines.append(f"{name} & {cells} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(f"{OUT}/lifetime_tossim.tex", "w").write("\n".join(lines))
for name, ser in rows:
    note(f"[lifetime TOSSIM] {name}: " + ", ".join(f"{s} {ser[s]:.3f} mW {days(ser[s]/1e3):.1f} d" for s in SC))

pm = m.groupby(["scenario", "policy"]).pw.mean()
for p in ("always_on", "queue_only", "queue_only_fair", "joint"):
    note(f"[lifetime Python] {p}: " + ", ".join(
        f"{s} {pm[(s, p)]:.4f} mW {days(pm[(s, p)] / 1e3) / 365:.2f} y" for s in SC))

# ---------------------------------------------------------------- Pareto (TOSSIM V2)
g2 = v2m.groupby(["traffic", "policy"])[["energy_j", "deadline_miss_rate_pct"]].mean().reset_index()
gv1 = qv1.groupby("traffic")[["energy_j", "deadline_miss_rate_pct"]].mean()
fig, ax = plt.subplots(1, 3, figsize=(7.2, 3.1), sharey=True)
for i, s in enumerate(SC):
    x = g2[g2.traffic == s].copy()
    pts = x[["energy_j", "deadline_miss_rate_pct"]].values
    front = [k for k in range(len(pts)) if not any(
        (pts[j] <= pts[k]).all() and (pts[j] < pts[k]).any() for j in range(len(pts)))]
    fr = x.iloc[front].sort_values("energy_j")
    note(f"[pareto {s}] front: " + "; ".join(f"{r.policy} ({r.energy_j:.2f} J, {r.deadline_miss_rate_pct:.3f}%)"
                                            for r in fr.itertuples()))
    off = x.drop(x.index[front])
    ax[i].scatter(off.energy_j, off.deadline_miss_rate_pct + 0.01, s=28, color="#b5b5b5",
                  edgecolor="white", linewidth=1, zorder=3, label="Dominated")
    ax[i].step(fr.energy_j, fr.deadline_miss_rate_pct + 0.01, where="post", color=C[0], lw=1.2,
               alpha=0.6, zorder=2)
    ax[i].scatter(fr.energy_j, fr.deadline_miss_rate_pct + 0.01, s=34, color=C[0],
                  edgecolor="white", linewidth=1, zorder=4, label="Pareto front")
    ax[i].scatter(gv1.loc[s, "energy_j"], gv1.loc[s, "deadline_miss_rate_pct"] + 0.01, s=36,
                  marker="D", color=C[1], edgecolor="white", linewidth=1, zorder=4, label="QDA V1")
    OFF = {"QDA V2": (6, -3), "Queue-aware": (6, -10), "Fixed 250 ms": (-8, 7),
           "Always-on": (-14, 7)}
    for r in x.itertuples():
        if r.policy in OFF:
            o = OFF[r.policy]
            if s == "bursty" and r.policy == "QDA V2":
                o = (-6, -13)
            if s == "bursty" and r.policy == "Queue-aware":
                o = (4, 5)
            ax[i].annotate(r.policy.replace("Fixed ", "F"), (r.energy_j, r.deadline_miss_rate_pct + 0.01),
                           fontsize=7, xytext=o, textcoords="offset points", color="#333333")
    ax[i].annotate("QDA V1", (gv1.loc[s, "energy_j"], gv1.loc[s, "deadline_miss_rate_pct"] + 0.01),
                   fontsize=7, xytext=(6, 4), textcoords="offset points", color="#333333")
    ax[i].set_xscale("log"); ax[i].set_yscale("log")
    ax[i].set_xticks([5, 10, 20, 40, 70]); ax[i].set_xticklabels(["5", "10", "20", "40", "70"])
    ax[i].minorticks_off()
    ax[i].set_title(s.capitalize(), fontsize=9)
    ax[i].set_xlabel("Radio energy (J, log)")
ax[0].set_ylabel("DMR + 0.01 (%, log)")
h, l = ax[0].get_legend_handles_labels()
fig.legend(h, l, frameon=False, fontsize=7, loc="upper center", ncol=3)
fig.tight_layout(rect=(0, 0, 1, 0.92))
for e in ("pdf", "png"):
    fig.savefig(f"{OUT}/tossim_pareto.{e}", dpi=200)
plt.close(fig)

# ---------------------------------------------------------------- summary table
sm = v2m.groupby(["traffic", "policy"])[["deadline_miss_rate_pct", "delivery_rate_pct",
                                         "mean_latency_s", "energy_j"]].mean()
s1 = qv1.groupby("traffic")[["deadline_miss_rate_pct", "delivery_rate_pct", "mean_latency_s", "energy_j"]].mean()
lines = [r"\begin{tabular}{llrrrr}", r"\toprule",
         r"Traffic & Policy & DMR (\%) & PDR (\%) & Mean (s) & Energy (J) \\", r"\midrule"]
for s in SC:
    for name, r in (("QDA V1", s1.loc[s]), ("QDA V2", sm.loc[(s, "QDA V2")]),
                    ("Fixed 250 ms (V2)", sm.loc[(s, "Fixed 250 ms")]),
                    ("Always-on (V2)", sm.loc[(s, "Always-on")])):
        lines.append(f"{s.capitalize()} & {name} & {r.deadline_miss_rate_pct:.3f} & {r.delivery_rate_pct:.2f} & "
                     f"{r.mean_latency_s:.4f} & {r.energy_j:.3f} \\\\")
    if s != "bursty":
        lines.append(r"\addlinespace")
lines += [r"\bottomrule", r"\end{tabular}"]
open(f"{OUT}/summary.tex", "w").write("\n".join(lines))
NUM.close()
print("done")
