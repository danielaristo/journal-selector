#!/usr/bin/env python3
"""Reproduces the benchmark metrics and tests reported in the article from dataset_192.csv.

Usage:  python3 analysis.py            (needs pandas, numpy, scipy)
Writes: summary_results.csv (Recall@k with Wilson 95% CIs, MRR, mean rank, hit rate)
Prints: McNemar (exact) tests with one Holm-adjusted family, Cochran's Q and Friedman for Medicine.
"""
import numpy as np
import pandas as pd
from scipy import stats

df = pd.read_csv("dataset_192.csv", keep_default_na=False)
KS = (1, 3, 5, 10)
TOOLS = {"js": "Journal Selector", "mm": "Manuscript Matcher", "jane": "JANE"}


def rank(d, t):
    return pd.to_numeric(d[f"{t}_rank"], errors="coerce")


def hit(d, t, k):
    return (d[f"{t}_found"] == "Y") & (rank(d, t) <= k)


def wilson(k, n, z=1.96):
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half, centre + half


def summary_row(label, d, t):
    row = {"group": label, "tool": TOOLS[t], "n": len(d)}
    for k in KS:
        s = int(hit(d, t, k).sum())
        lo, hi = wilson(s, len(d))
        row[f"recall@{k}"] = round(s / len(d), 3)
        row[f"ci95_lo@{k}"] = round(lo, 3)
        row[f"ci95_hi@{k}"] = round(hi, 3)
    r = rank(d, t)
    row["mrr"] = round(float((1 / r).fillna(0).mean()), 3)
    row["mean_rank_when_found"] = round(float(r.mean()), 2)
    row["hit_rate"] = round(float((d[f"{t}_found"] == "Y").mean()), 3)
    return row


rows = []
for t in ("js", "mm"):
    rows.append(summary_row("all (n=192)", df, t))
    for a, g in df.groupby("area"):
        rows.append(summary_row(a, g, t))
    for q, g in df.groupby("quartile"):
        rows.append(summary_row(q, g, t))
med = df[df.area == "Medicine"]
for t in ("js", "mm", "jane"):
    rows.append(summary_row("Medicine (3 tools)", med, t))
pd.DataFrame(rows).to_csv("summary_results.csv", index=False)

# --- paired exact McNemar tests, one Holm family -----------------------------
family = []


def mcnemar(d, a, b, k, label):
    x, y = hit(d, a, k), hit(d, b, k)
    only_a, only_b = int((x & ~y).sum()), int((~x & y).sum())
    n = only_a + only_b
    p = 1.0 if n == 0 else stats.binomtest(only_a, n, 0.5).pvalue
    family.append((label, only_a, only_b, p))


for k in KS:
    mcnemar(df, "js", "mm", k, f"all: JS vs MM @{k}")
for a, g in df.groupby("area"):
    mcnemar(g, "js", "mm", 10, f"{a}: JS vs MM @10")
for q, g in df.groupby("quartile"):
    mcnemar(g, "js", "mm", 10, f"{q}: JS vs MM @10")
for k in (1, 3, 5):
    mcnemar(med, "js", "mm", k, f"Medicine: JS vs MM @{k}")
for k in KS:
    mcnemar(med, "js", "jane", k, f"Medicine: JS vs JANE @{k}")
    mcnemar(med, "mm", "jane", k, f"Medicine: MM vs JANE @{k}")

ps = np.array([f[3] for f in family])
order = np.argsort(ps)
m = len(ps)
adj = np.zeros(m)
run = 0.0
for i, idx in enumerate(order):
    run = max(run, min(1.0, (m - i) * ps[idx]))
    adj[idx] = run
print(f"McNemar exact tests, Holm-adjusted over a family of {m}")
for f, a in zip(family, adj):
    print(f"  {f[0]:<44} only-first={f[1]:>3} only-second={f[2]:>3}  p={f[3]:.2e}  p_holm={a:.2e}")

# --- Medicine: Cochran's Q and Friedman --------------------------------------
for k in (1, 3, 5, 10):
    X = np.column_stack([hit(med, t, k).astype(int) for t in ("js", "mm", "jane")])
    Cj, Ri, kk = X.sum(0), X.sum(1), 3
    den = kk * Cj.sum() - (Ri ** 2).sum()
    Q = (kk - 1) * (kk * (Cj ** 2).sum() - Cj.sum() ** 2) / den
    print(f"Cochran's Q @{k}: hits JS/MM/JANE = {Cj.tolist()}  Q={Q:.2f}  p={stats.chi2.sf(Q, 2):.4g}")
ranks = [rank(med, t).fillna(100).values for t in ("js", "mm", "jane")]
fr = stats.friedmanchisquare(*ranks)
print(f"Friedman on ranks (not found = last): chi2={fr.statistic:.2f}  p={fr.pvalue:.4g}")
