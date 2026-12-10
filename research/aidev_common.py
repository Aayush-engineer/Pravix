"""Shared data preparation for AIDev experiments (closed PRs, leakage-safe history)."""

from pathlib import Path

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download
from sklearn.metrics import roc_auc_score

PRIOR_W = 2.0
ROOT = Path(__file__).resolve().parent.parent


def build() -> pd.DataFrame:
    pr = pd.read_parquet(
        hf_hub_download("hao-li/AIDev", "pull_request.parquet", repo_type="dataset")
    )
    sz = pd.read_parquet(ROOT / "data/training/aidev_pr_size_features.parquet").rename(
        columns={"pr_id": "id"}
    )
    for c in ["created_at", "closed_at", "merged_at"]:
        pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
    pr = pr[(pr["state"] == "closed") & pr["closed_at"].notna()].copy()
    d = pr.merge(sz, on="id").sort_values("created_at").reset_index(drop=True)
    d["merged"] = d["merged_at"].notna().astype(int)
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    d["created_s"] = (d["created_at"] - epoch).dt.total_seconds()
    d["closed_s"] = (d["closed_at"] - epoch).dt.total_seconds()
    d["mins_to_merge"] = (d["merged_at"] - d["created_at"]).dt.total_seconds() / 60
    d["owner"] = d["repo_url"].str.extract(r"repos/([^/]+)/")[0]
    d["self_owned"] = (d["user"].str.lower() == d["owner"].str.lower()).astype(int)

    prior = d["merged"].mean()
    cs, cr, mg = d["created_s"].values, d["closed_s"].values, d["merged"].values
    for key, name in [("user_id", "user"), ("repo_id", "repo")]:
        n_out, s_out = np.zeros(len(d)), np.zeros(len(d))
        for idx in d.groupby(key).indices.values():
            order = np.argsort(cr[idx])
            cum = np.concatenate([[0], np.cumsum(mg[idx][order])])
            pos = np.searchsorted(cr[idx][order], cs[idx], side="left")
            n_out[idx], s_out[idx] = pos, cum[pos]
        d[f"{name}_n"] = n_out
        d[f"{name}_rate"] = (s_out + prior * PRIOR_W) / (n_out + PRIOR_W)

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
    return d


def within_repo_ci(te, score, min_n=20, min_each=5, boot=1000, seed=0):
    """Mean per-repo AUC with a bootstrap 95% CI over repos."""
    t = te.assign(score=score)
    vals = []
    for _, g in t.groupby("repo_id"):
        k = int(g["merged"].sum())
        if len(g) >= min_n and k >= min_each and len(g) - k >= min_each:
            vals.append(roc_auc_score(g["merged"], g["score"]))
    if not vals:
        return np.nan, np.nan, np.nan, 0
    v = np.array(vals)
    rng = np.random.default_rng(seed)
    means = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(boot)]
    return v.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5), len(v)
