"""Experiment 2: leakage controls. Single-commit cohort, no-commit-count ablation, external-only."""

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from aidev_common import build, within_repo_ci

d = build()
print(
    f"closed PRs with details: {len(d):,} | single-commit share: {(d['n_commits'] == 1).mean():.3f}"
)

HISTORY = ["user_n", "user_rate", "repo_n", "repo_rate", "self_owned"]
STRUCT_NOC = [
    "log_add_sum",
    "log_del_sum",
    "log_n_files",
    "touches_tests",
    "test_ratio",
    "body_len",
    "title_len",
    "has_plan",
]
SETS = {
    "history": HISTORY,
    "struct (no commit count)": STRUCT_NOC,
    "struct + commit count": STRUCT_NOC + ["log_n_commits"],
    "history + struct (no commits)": HISTORY + STRUCT_NOC,
}
COHORTS = {
    "ALL": d["n_commits"] >= 1,
    "SINGLE-COMMIT": d["n_commits"] == 1,
    "SINGLE-COMMIT, external": (d["n_commits"] == 1) & (d["self_owned"] == 0),
}


def run(tr, te, split, cohort):
    print(
        f"\n{cohort} | {split} | train {len(tr):,} test {len(te):,} | test merge rate {te['merged'].mean():.2f}"
    )
    for name, cols in SETS.items():
        m = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, random_state=0
        )
        m.fit(tr[cols], tr["merged"])
        s = m.predict_proba(te[cols])[:, 1]
        mean, lo, hi, n = within_repo_ci(te, s)
        print(
            f"  {name:30s} overall={roc_auc_score(te['merged'], s):.3f} | "
            f"within-repo={mean:.3f} [{lo:.3f}, {hi:.3f}] (repos={n})",
            flush=True,
        )


for cname, mask in COHORTS.items():
    c = d[mask].reset_index(drop=True)
    cut = int(len(c) * 0.75)
    run(c.iloc[:cut], c.iloc[cut:], "temporal", cname)
    hold = (pd.util.hash_array(c["repo_id"].astype("int64").to_numpy()) % 5) == 0
    run(c[~hold], c[hold], "repo-disjoint", cname)

x = d[d["merged"] == 1]
print(f"\nmerged within 1 min: {(x['mins_to_merge'] < 1).mean():.3f} of merged PRs")
