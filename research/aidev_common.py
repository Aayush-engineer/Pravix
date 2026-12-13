"""Shared data preparation for AIDev experiments (closed PRs, leakage-safe history)."""

from pathlib import Path

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download

from aidev_eval import past_stats, smoothed_rate, within_repo_ci  # noqa: F401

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

    # The shrinkage prior is the global merge rate (a small look-ahead, kept so logged results stay reproducible).
    prior = d["merged"].mean()
    for key, name in [("user_id", "user"), ("repo_id", "repo")]:
        n_out, s_out = past_stats(d["created_s"], d["closed_s"], d["merged"], d[key])
        d[f"{name}_n"] = n_out
        d[f"{name}_rate"] = smoothed_rate(n_out, s_out, prior, PRIOR_W)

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
