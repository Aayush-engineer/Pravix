"""Experiment 5 (v3): which feature groups carry the signal under user-disjoint evaluation, with seeds."""

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from aidev_v3 import SIZE1, SIZE4, T0, TEXT, TIME, build_v3

closed = build_v3()
SEEDS = range(5)
SETS = {
    "T0-lite (all features)": T0,
    "minus agent": [c for c in T0 if c != "agent_code"],
    "minus time of day/week": [c for c in T0 if c not in TIME],
    "minus text features": [c for c in T0 if c not in TEXT],
    "minus language": [c for c in T0 if c != "lang"],
    "size only (1 feature)": SIZE1,
    "size only (4 features)": SIZE4,
}


def auc(tr, te, cols):
    m = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.08, random_state=42
    )
    m.fit(tr[cols], tr["hc"])
    return roc_auc_score(te["hc"], m.predict_proba(te[cols])[:, 1])


def group_aucs(df, cols, key):
    out = []
    for s in SEEDS:
        i_tr, i_te = next(
            GroupShuffleSplit(1, test_size=0.2, random_state=s).split(
                df, groups=df[key]
            )
        )
        out.append(auc(df.iloc[i_tr], df.iloc[i_te], cols))
    return np.mean(out), np.std(out)


def run(df, label):
    df = df.reset_index(drop=True)
    thr = max(df["effort"].quantile(0.8), 1)
    df["hc"] = (df["effort"] >= thr).astype(int)
    top10 = df["user_id"].value_counts(normalize=True).head(10).sum()
    print(
        f"\n=== {label} | rows {len(df):,} | users {df['user_id'].nunique():,} | top-10 users share {top10:.2f} "
        f"| threshold >= {thr:.0f} | high-cost share {df['hc'].mean():.2f}",
        flush=True,
    )
    cut = int(len(df) * 0.8)
    for name, cols in SETS.items():
        temporal = auc(df.iloc[:cut], df.iloc[cut:], cols)
        m, sd = group_aucs(df, cols, "user_id")
        print(
            f"  {name:26s} temporal={temporal:.3f} | user-disjoint {m:.3f} +/- {sd:.3f}",
            flush=True,
        )
    m, sd = group_aucs(df, T0, "repo_id")
    print(f"  T0-lite, repo-disjoint (same seeds): {m:.3f} +/- {sd:.3f}", flush=True)


run(closed, "closed PRs (instant merges included)")
run(closed[closed["instant"] == 0], "closed PRs, instant merges removed")
