"""Experiment 1: does PR structure add signal beyond who/where history? (AIDev, closed PRs)"""

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

pr = pd.read_parquet(
    hf_hub_download("hao-li/AIDev", "pull_request.parquet", repo_type="dataset")
)
sz = pd.read_parquet("data/training/aidev_pr_size_features.parquet").rename(
    columns={"pr_id": "id"}
)

for c in ["created_at", "closed_at", "merged_at"]:
    pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
pr = pr[(pr["state"] == "closed") & pr["closed_at"].notna()].copy()
covered = pr["id"].isin(sz["id"])
print("closed PRs:", f"{len(pr):,}", "| with commit details:", f"{covered.mean():.3f}")
print("coverage by agent:\n", covered.groupby(pr["agent"]).mean().round(3).to_string())

d = pr[covered].merge(sz, on="id").sort_values("created_at").reset_index(drop=True)
d["merged"] = d["merged_at"].notna().astype(int)
epoch = pd.Timestamp("1970-01-01", tz="UTC")
d["created_s"] = (d["created_at"] - epoch).dt.total_seconds()
d["closed_s"] = (d["closed_at"] - epoch).dt.total_seconds()
d["owner"] = d["repo_url"].str.extract(r"repos/([^/]+)/")[0]
d["self_owned"] = (d["user"].str.lower() == d["owner"].str.lower()).astype(int)

PRIOR, W = d["merged"].mean(), 2.0


def past_stats(key):
    """For each PR: count and merges among same-key PRs that CLOSED before it was created."""
    n_out, s_out = np.zeros(len(d)), np.zeros(len(d))
    cs, cr, mg = d["created_s"].values, d["closed_s"].values, d["merged"].values
    for idx in d.groupby(key).indices.values():
        order = np.argsort(cr[idx])
        cum = np.concatenate([[0], np.cumsum(mg[idx][order])])
        pos = np.searchsorted(cr[idx][order], cs[idx], side="left")
        n_out[idx], s_out[idx] = pos, cum[pos]
    return n_out, s_out


for key, name in [("user_id", "user"), ("repo_id", "repo")]:
    n, s = past_stats(key)
    d[f"{name}_n"] = n
    d[f"{name}_rate"] = (s + PRIOR * W) / (n + W)

body = d["body"].fillna("")
d["body_len"] = np.log1p(body.str.len())
d["title_len"] = d["title"].fillna("").str.len()
d["has_plan"] = body.str.contains(
    r"(?m)^\s*(?:\d+\.|- \[[ xX]\])\s", regex=True
).astype(int)
for c in ["add_sum", "del_sum", "n_files", "n_commits"]:
    d["log_" + c] = np.log1p(d[c].clip(lower=0))
d["test_ratio"] = d["n_test_files"] / d["n_files"].clip(lower=1)
d["touches_tests"] = d["touches_tests"].astype(int)
d["agent_code"] = d["agent"].astype("category").cat.codes

HISTORY = ["user_n", "user_rate", "repo_n", "repo_rate", "self_owned"]
STRUCT = [
    "log_add_sum",
    "log_del_sum",
    "log_n_files",
    "log_n_commits",
    "touches_tests",
    "test_ratio",
    "body_len",
    "title_len",
    "has_plan",
    "agent_code",
]
SETS = {
    "history only": HISTORY,
    "structure only": STRUCT,
    "history + structure": HISTORY + STRUCT,
}


def within_repo_auc(te, score, min_n=20, min_each=5):
    t = te.assign(score=score)
    vals, wts = [], []
    for _, g in t.groupby("repo_id"):
        k = int(g["merged"].sum())
        if len(g) >= min_n and k >= min_each and len(g) - k >= min_each:
            vals.append(roc_auc_score(g["merged"], g["score"]))
            wts.append(len(g))
    if not vals:
        return np.nan, np.nan, 0
    return float(np.mean(vals)), float(np.median(vals)), len(vals)


def evaluate(tr, te, label):
    for name, cols in SETS.items():
        m = HistGradientBoostingClassifier(
            max_iter=200, learning_rate=0.08, random_state=0
        )
        m.fit(tr[cols], tr["merged"])
        s = m.predict_proba(te[cols])[:, 1]
        wr_mean, wr_med, nrep = within_repo_auc(te, s)
        print(
            f"{label:16s}{name:22s} overall AUC={roc_auc_score(te['merged'], s):.3f} | "
            f"within-repo mean={wr_mean:.3f} median={wr_med:.3f} (repos={nrep})",
            flush=True,
        )


cut = int(len(d) * 0.75)
print(f"\nrows: {len(d):,} | temporal test starts {d.loc[cut, 'created_at'].date()}")
evaluate(d.iloc[:cut], d.iloc[cut:], "temporal")

hold = (pd.util.hash_array(d["repo_id"].astype("int64").to_numpy()) % 5) == 0
print(
    f"repo-disjoint: {hold.mean():.2f} of rows held out, {d.loc[hold, 'repo_id'].nunique():,} repos"
)
evaluate(d[~hold], d[hold], "repo-disjoint")
