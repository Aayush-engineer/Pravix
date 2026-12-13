"""Experiment 8 (v3): temporal vs submitter-disjoint AUC per agent, using recovered pseudonymous submitters."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from aidev_common import ROOT
from aidev_v3 import SIZE4, T0, TEXT, build_v3

d = build_v3()
sub = pd.read_parquet(ROOT / "data/training/v3_submitters.parquet")
d = d.merge(sub, on="id", how="left")
print("coverage among non-instant closed PRs:")
print(d["submitter"].notna().groupby(d["agent"]).mean().round(3).to_string())
d = d[(d["instant"] == 0) & d["submitter"].notna()].reset_index(drop=True)

SEEDS = range(5)
SETS = {
    "T0-lite": T0,
    "minus text": [c for c in T0 if c not in TEXT],
    "size only (4)": SIZE4,
}
COHORTS = {"pooled (all agents)": d}
for ag, g in d.groupby("agent"):
    COHORTS[ag] = g


def fit_auc(tr, te, cols, target):
    m = HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.08, random_state=42
    )
    m.fit(tr[cols], tr[target])
    return roc_auc_score(te[target], m.predict_proba(te[cols])[:, 1])


def disjoint(df, cols, target):
    out = []
    for s in SEEDS:
        i_tr, i_te = next(
            GroupShuffleSplit(1, test_size=0.2, random_state=s).split(
                df, groups=df["submitter"]
            )
        )
        tr, te = df.iloc[i_tr], df.iloc[i_te]
        if min(tr[target].nunique(), te[target].nunique()) < 2 or len(te) < 100:
            continue
        out.append(fit_auc(tr, te, cols, target))
    return (np.mean(out), np.std(out)) if out else (np.nan, np.nan)


def temporal(df, cols, target):
    cut = int(len(df) * 0.8)
    tr, te = df.iloc[:cut], df.iloc[cut:]
    if min(tr[target].nunique(), te[target].nunique()) < 2:
        return np.nan
    return fit_auc(tr, te, cols, target)


for name, df in COHORTS.items():
    df = df.reset_index(drop=True)
    if df["submitter"].nunique() < 50 or len(df) < 500:
        print(
            f"\n=== {name}: skipped ({df['submitter'].nunique()} submitters, {len(df)} rows)"
        )
        continue
    cut = int(len(df) * 0.8)
    seen = df.iloc[cut:]["submitter"].isin(set(df.iloc[:cut]["submitter"])).mean()
    thr = max(df["effort"].quantile(0.8), 1)
    df["hc"] = (df["effort"] >= thr).astype(int)
    top = df["submitter"].value_counts(normalize=True).head(10).sum()
    print(
        f"\n=== {name} | rows {len(df):,} | submitters {df['submitter'].nunique():,} | top-10 share {top:.2f} | "
        f"temporal-test rows from seen submitters {seen:.2f} | high-cost share {df['hc'].mean():.2f} "
        f"(thr>={thr:.0f}) | merge rate {df['merged'].mean():.2f}",
        flush=True,
    )
    for target in ["hc", "merged"]:
        for sname, cols in SETS.items():
            t = temporal(df, cols, target)
            m, sd = disjoint(df, cols, target)
            print(
                f"  {target:6s} {sname:15s} temporal {t:.3f} | submitter-disjoint {m:.3f} +/- {sd:.3f}",
                flush=True,
            )
