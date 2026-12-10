"""Experiment 3: predict HIGH REVIEW EFFORT (Circuit Breaker-style target) from creation-time-ish features."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

from aidev_common import PRIOR_W, ROOT, build

d = build()
RC = ROOT / "data/training/cache/review_counts"


def load(name):
    t = pd.read_parquet(RC / f"{name}.parquet")
    if "key" in t.columns:
        return t.set_index("key")["n_human"]
    return t["n_human"]  # older format: index is already pr_id


rev, com, rcm = load("pr_reviews"), load("pr_comments"), load("pr_review_comments")
d["pr_url"] = d["repo_url"] + "/pulls/" + d["number"].astype(str)
d["n_rev"] = d["id"].map(rev).fillna(0)
d["n_com"] = d["id"].map(com).fillna(0)
d["n_rc"] = d["pr_url"].map(rcm).fillna(0)
d["effort"] = d["n_rev"] + d["n_com"] + d["n_rc"]

print(f"closed PRs: {len(d):,}")
print(
    "join check | reviews:",
    f"{d['id'].isin(rev.index).mean():.3f}",
    "| comments:",
    f"{d['id'].isin(com.index).mean():.3f}",
    "| review-comments (url join):",
    f"{d['pr_url'].isin(rcm.index).mean():.3f}",
)
anyrow = d["id"].isin(rev.index) | d["id"].isin(com.index) | d["pr_url"].isin(rcm.index)
print("share with any review/comment row:", f"{anyrow.mean():.3f}")
print("by agent:\n", anyrow.groupby(d["agent"]).mean().round(3).to_string())
print("effort quantiles:", d["effort"].quantile([0.5, 0.75, 0.8, 0.9, 0.99]).to_dict())
thr = max(d["effort"].quantile(0.8), 1)
d["hi"] = (d["effort"] >= thr).astype(int)
print(
    f"high-effort threshold >= {thr:.0f} | prevalence {d['hi'].mean():.3f} | "
    f"merge rate high vs low: {d.loc[d.hi == 1, 'merged'].mean():.2f} / {d.loc[d.hi == 0, 'merged'].mean():.2f}"
)

# past-only effort history (same leakage-safe construction as merge history)
prior = d["hi"].mean()
cs, cr, y = d["created_s"].values, d["closed_s"].values, d["hi"].values
for key, name in [("user_id", "user"), ("repo_id", "repo")]:
    n_out, s_out = np.zeros(len(d)), np.zeros(len(d))
    for idx in d.groupby(key).indices.values():
        order = np.argsort(cr[idx])
        cum = np.concatenate([[0], np.cumsum(y[idx][order])])
        pos = np.searchsorted(cr[idx][order], cs[idx], side="left")
        n_out[idx], s_out[idx] = pos, cum[pos]
    d[f"{name}_erate"] = (s_out + prior * PRIOR_W) / (n_out + PRIOR_W)

HISTORY = ["user_n", "user_erate", "repo_n", "repo_erate", "self_owned"]
SIZE = ["log_add_sum", "log_del_sum", "log_n_files"]
STRUCT = SIZE + ["touches_tests", "test_ratio", "body_len", "title_len", "has_plan"]
SETS = {
    "size only": SIZE,
    "history": HISTORY,
    "struct (no commit count)": STRUCT,
    "history + struct": HISTORY + STRUCT,
    "struct + commit count (LEAKY)": STRUCT + ["log_n_commits"],
}
COHORTS = {"ALL": d["n_commits"] >= 1, "SINGLE-COMMIT": d["n_commits"] == 1}


def within_repo(te, score, min_n=20, min_each=5, boot=1000):
    t = te.assign(score=score)
    vals = []
    for _, g in t.groupby("repo_id"):
        k = int(g["hi"].sum())
        if len(g) >= min_n and k >= min_each and len(g) - k >= min_each:
            vals.append(roc_auc_score(g["hi"], g["score"]))
    if not vals:
        return np.nan, np.nan, np.nan, 0
    v = np.array(vals)
    rng = np.random.default_rng(0)
    means = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(boot)]
    return v.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5), len(v)


def coverage(te, score, frac=0.2):
    k = max(1, int(len(score) * frac))
    top = np.argsort(-score)[:k]
    e = te["effort"].values
    return e[top].sum() / e.sum()


def run(tr, te, split, cohort):
    print(
        f"\n{cohort} | {split} | train {len(tr):,} test {len(te):,} | test high-effort rate {te['hi'].mean():.2f}"
    )
    for name, cols in SETS.items():
        m = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, random_state=0
        )
        m.fit(tr[cols], tr["hi"])
        s = m.predict_proba(te[cols])[:, 1]
        mean, lo, hi, n = within_repo(te, s)
        print(
            f"  {name:32s} AUC={roc_auc_score(te['hi'], s):.3f} AP={average_precision_score(te['hi'], s):.3f} "
            f"cov@20%={coverage(te, s):.2f} | within-repo={mean:.3f} [{lo:.3f}, {hi:.3f}] (repos={n})",
            flush=True,
        )


for cname, mask in COHORTS.items():
    c = d[mask].reset_index(drop=True)
    cut = int(len(c) * 0.75)
    run(c.iloc[:cut], c.iloc[cut:], "temporal", cname)
    hold = (pd.util.hash_array(c["repo_id"].astype("int64").to_numpy()) % 5) == 0
    run(c[~hold], c[hold], "repo-disjoint", cname)
