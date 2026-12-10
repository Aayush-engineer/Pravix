"""Experiment 3c: does the v1.0-era regime (earliest ~33.7k PRs) behave differently from the later release?"""

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from aidev_effort import SIZE, STRUCT, build_effort

d = build_effort()
N_V1 = 33707

print("cumulative closed PRs by month:")
print(d.groupby(d["created_at"].dt.strftime("%Y-%m")).size().cumsum().to_string())
half = (
    d["created_at"].dt.year.astype(str)
    + "H"
    + ((d["created_at"].dt.month - 1) // 6 + 1).astype(str)
)
print(
    "\nagent mix by half-year:\n",
    pd.crosstab(half, d["agent"], normalize="index").round(2).to_string(),
)


def fit_eval(tr, te, tag, ecol="eff_all"):
    thr = max(tr[ecol].quantile(0.8), 1)
    ytr, yte = (tr[ecol] >= thr).astype(int), (te[ecol] >= thr).astype(int)
    out = []
    for fname, cols in [("size-only", SIZE), ("struct", STRUCT)]:
        m = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, random_state=0
        )
        m.fit(tr[cols], ytr)
        out.append(f"{fname}={roc_auc_score(yte, m.predict_proba(te[cols])[:, 1]):.3f}")
    print(
        f"{tag:40s} thr>={thr:.0f} train {len(tr):,} test {len(te):,} prev={yte.mean():.2f} | "
        + " | ".join(out),
        flush=True,
    )


early, late = d.iloc[:N_V1].reset_index(drop=True), d.iloc[N_V1:].reset_index(drop=True)
print(
    f"\nearly slice {early['created_at'].min().date()} -> {early['created_at'].max().date()} | "
    f"agent mix {early['agent'].value_counts(normalize=True).round(2).to_dict()}"
)
print(
    f"late slice  {late['created_at'].min().date()} -> {late['created_at'].max().date()}\n"
)


def hold_mask(x):
    return (pd.util.hash_array(x["repo_id"].astype("int64").to_numpy()) % 5) == 0


for name, df in [("early", early), ("late", late)]:
    cut = int(len(df) * 0.8)
    fit_eval(df.iloc[:cut], df.iloc[cut:], f"{name} | temporal 80/20")
    h = hold_mask(df)
    fit_eval(df[~h], df[h], f"{name} | repo-disjoint")
fit_eval(early, late, "train early -> test late")
for ag, g in early.groupby("agent"):
    if len(g) > 2000:
        cut = int(len(g) * 0.8)
        fit_eval(
            g.iloc[:cut].reset_index(drop=True),
            g.iloc[cut:].reset_index(drop=True),
            f"early {ag} | temporal",
        )
