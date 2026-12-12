"""Experiment 7 (v3): is "high effort" mostly a bot-reviewer artifact? Paper label vs human-only label."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from aidev_v3 import SIZE4, T0, build_v3

d = build_v3()
d = d[d["instant"] == 0].reset_index(drop=True)
SEEDS = range(5)

thr_all = max(d["effort"].quantile(0.8), 1)
d["hc"] = d["effort"] >= thr_all
rows = {}
for agent, g in d.groupby("agent"):
    hi = g[g["hc"]]
    rows[agent] = {
        "PRs": len(g),
        "bot share of messages": 1
        - g["effort_human"].sum() / max(g["effort"].sum(), 1),
        "high-cost share": g["hc"].mean(),
        "high-cost PRs, zero human msgs": (
            (hi["effort_human"] == 0).mean() if len(hi) else np.nan
        ),
    }
print(f"non-instant closed PRs | paper-label threshold >= {thr_all:.0f}")
print(pd.DataFrame(rows).T.round(3).to_string())


def loo_auc(df, key):
    g = df.groupby(key)["y"]
    n, s = g.transform("size"), g.transform("sum")
    ok = n >= 2
    score = ((s - df["y"]) / (n - 1))[ok]
    y = df.loc[ok, "y"]
    return (roc_auc_score(y, score), int(ok.sum())) if y.nunique() > 1 else (np.nan, 0)


def fit_auc(tr, te, cols):
    m = HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.08, random_state=42
    )
    m.fit(tr[cols], tr["y"])
    return roc_auc_score(te["y"], m.predict_proba(te[cols])[:, 1])


def user_disjoint(df, cols):
    out = []
    for s in SEEDS:
        i_tr, i_te = next(
            GroupShuffleSplit(1, test_size=0.2, random_state=s).split(
                df, groups=df["user_id"]
            )
        )
        tr, te = df.iloc[i_tr], df.iloc[i_te]
        if min(tr["y"].nunique(), te["y"].nunique()) < 2 or len(te) < 100:
            continue
        out.append(fit_auc(tr, te, cols))
    return (np.mean(out), np.std(out)) if out else (np.nan, np.nan)


codex = d[d["agent"] == "OpenAI_Codex"].reset_index(drop=True)
print(
    f"\n=== Codex only | rows {len(codex):,} | users {codex['user_id'].nunique():,} | repos {codex['repo_id'].nunique():,}"
)
for lab, col in [
    ("paper label (all messages)", "effort"),
    ("human messages only", "effort_human"),
]:
    thr = max(codex[col].quantile(0.8), 1)
    codex["y"] = (codex[col] >= thr).astype(int)
    u, nu = loo_auc(codex, "user_id")
    r, nr = loo_auc(codex, "repo_id")
    print(f"\n  {lab}: threshold >= {thr:.0f} | positive share {codex['y'].mean():.2f}")
    print(
        f"    AUC from the submitter's OTHER PRs (no model): {u:.3f} (n={nu:,}) | from the repo's other PRs: {r:.3f} (n={nr:,})"
    )
    cut = int(len(codex) * 0.8)
    for name, cols in [("T0-lite", T0), ("size only (4)", SIZE4)]:
        t = (
            fit_auc(codex.iloc[:cut], codex.iloc[cut:], cols)
            if codex["y"].iloc[cut:].nunique() > 1
            else np.nan
        )
        m, sd = user_disjoint(codex, cols)
        print(
            f"    {name:14s} temporal {t:.3f} | user-disjoint {m:.3f} +/- {sd:.3f}",
            flush=True,
        )
