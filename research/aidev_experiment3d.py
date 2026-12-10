"""Experiment 3d: are temporal AUCs inflated by prolific-user / template fingerprints? User-disjoint splits."""

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from aidev_effort import SIZE, STRUCT, build_effort

d = build_effort()
N_V1 = 33707
FINGERPRINT = ["body_len", "title_len"]
SETS = {
    "size-only": SIZE,
    "struct": STRUCT,
    "struct w/o body/title len": [c for c in STRUCT if c not in FINGERPRINT],
}
ECOL = "eff_all"


def fit_eval(tr, te, tag):
    thr = max(tr[ECOL].quantile(0.8), 1)
    ytr, yte = (tr[ECOL] >= thr).astype(int), (te[ECOL] >= thr).astype(int)
    if len(te) < 500 or yte.nunique() < 2 or ytr.nunique() < 2:
        print(f"  {tag:30s} skipped (test {len(te):,} rows)")
        return
    res = []
    for name, cols in SETS.items():
        m = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, random_state=0
        )
        m.fit(tr[cols], ytr)
        res.append(f"{name}={roc_auc_score(yte, m.predict_proba(te[cols])[:, 1]):.3f}")
    print(
        f"  {tag:30s} test {len(te):>7,} prev={yte.mean():.2f} | " + " | ".join(res),
        flush=True,
    )


def hold(df, col):
    return (pd.util.hash_array(df[col].astype("int64").to_numpy()) % 5) == 0


def run(df, label):
    df = df.reset_index(drop=True)
    cut = int(len(df) * 0.8)
    tr_t, te_t = df.iloc[:cut], df.iloc[cut:]
    seen = te_t["user_id"].isin(set(tr_t["user_id"]))
    top = df["user_id"].value_counts(normalize=True)
    print(
        f"\n{label} | rows {len(df):,} | users {df['user_id'].nunique():,} | "
        f"top-10 users share {top.head(10).sum():.2f} | temporal-test PRs from users seen in train: {seen.mean():.2f}"
    )
    fit_eval(tr_t, te_t, "temporal 80/20")
    fit_eval(tr_t, te_t[~seen], "temporal, unseen users only")
    fit_eval(df[~hold(df, "repo_id")], df[hold(df, "repo_id")], "repo-disjoint")
    fit_eval(df[~hold(df, "user_id")], df[hold(df, "user_id")], "user-disjoint")


early, late = d.iloc[:N_V1], d.iloc[N_V1:]
run(early, "EARLY")
run(early[early["agent"] == "OpenAI_Codex"], "EARLY, Codex only")
run(late, "LATE")
