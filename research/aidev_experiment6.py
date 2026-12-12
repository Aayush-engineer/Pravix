"""Experiment 6 (v3): temporal vs user-disjoint AUC within cohorts that have human submitters."""

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from aidev_v3 import SIZE4, T0, TEXT, build_v3

d = build_v3()
d = d[d["instant"] == 0].reset_index(drop=True)
SEEDS = range(5)
MIN_USERS = 50
SETS = {
    "T0-lite": T0,
    "minus text": [c for c in T0 if c not in TEXT],
    "size only (4)": SIZE4,
}
codex = d[d["agent"] == "OpenAI_Codex"]
COHORTS = {
    "all non-instant (pooled)": d,
    "Codex only": codex,
    "Codex single-commit": codex[codex["n_commits"] == 1],
}


def fit_auc(tr, te, cols, target):
    m = HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.08, random_state=42
    )
    m.fit(tr[cols], tr[target])
    return roc_auc_score(te[target], m.predict_proba(te[cols])[:, 1])


def user_disjoint(df, cols, target):
    out = []
    for s in SEEDS:
        i_tr, i_te = next(
            GroupShuffleSplit(1, test_size=0.2, random_state=s).split(
                df, groups=df["user_id"]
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


for cname, df in COHORTS.items():
    df = df.reset_index(drop=True)
    if df["user_id"].nunique() < MIN_USERS:
        print(f"\n=== {cname}: skipped ({df['user_id'].nunique()} users)")
        continue
    cut = int(len(df) * 0.8)
    seen = df.iloc[cut:]["user_id"].isin(set(df.iloc[:cut]["user_id"])).mean()
    thr = max(df["effort"].quantile(0.8), 1)
    df["hc"] = (df["effort"] >= thr).astype(int)
    print(
        f"\n=== {cname} | rows {len(df):,} | users {df['user_id'].nunique():,} | "
        f"temporal-test rows from seen users {seen:.2f} | high-cost share {df['hc'].mean():.2f} "
        f"(thr>={thr:.0f}) | merge rate {df['merged'].mean():.2f}",
        flush=True,
    )
    for target in ["hc", "merged"]:
        for name, cols in SETS.items():
            t = temporal(df, cols, target)
            m, sd = user_disjoint(df, cols, target)
            print(
                f"  {target:6s} {name:15s} temporal {t:.3f} | user-disjoint {m:.3f} +/- {sd:.3f}",
                flush=True,
            )
