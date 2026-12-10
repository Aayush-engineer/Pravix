"""Effort labels and structure features on top of aidev_common.build()."""

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download

from aidev_common import ROOT, build

RC = ROOT / "data/training/cache/review_counts"
SIZE = ["log_changes"]
STRUCT = [
    "log_changes",
    "log_add_sum",
    "log_del_sum",
    "log_n_files",
    "touches_tests",
    "test_ratio",
    "body_len",
    "title_len",
    "has_plan",
    "agent_code",
    "lang",
]


def _load(name, col):
    t = pd.read_parquet(RC / f"{name}.parquet")
    return t.set_index("key")[col] if "key" in t.columns else t[col]


def build_effort() -> pd.DataFrame:
    d = build()
    d["pr_url"] = d["repo_url"] + "/pulls/" + d["number"].astype(str)
    for col, out in [("n_all", "eff_all"), ("n_human", "eff_human")]:
        d[out] = (
            d["id"].map(_load("pr_reviews", col)).fillna(0)
            + d["id"].map(_load("pr_comments", col)).fillna(0)
            + d["pr_url"].map(_load("pr_review_comments", col)).fillna(0)
        )
    repo = pd.read_parquet(
        hf_hub_download("hao-li/AIDev", "repository.parquet", repo_type="dataset")
    )
    repo = repo[["id", "stars", "language"]].rename(columns={"id": "repo_id"})
    d = (
        d.merge(repo, on="repo_id", how="left")
        .sort_values("created_at")
        .reset_index(drop=True)
    )
    d["lang"] = d["language"].astype("category").cat.codes
    d["log_changes"] = np.log1p(d["add_sum"].clip(lower=0) + d["del_sum"].clip(lower=0))
    return d
