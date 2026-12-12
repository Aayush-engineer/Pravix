"""AIDev tag v3 (the Circuit Breaker paper's dataset): closed PRs with effort labels and T0-lite features."""

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download

from aidev_common import ROOT

SIZE1 = ["log_total_changes"]
SIZE4 = ["log_add_sum", "log_del_sum", "log_n_files", "log_total_changes"]
TIME = ["created_hour", "created_dow", "is_weekend"]
TEXT = [
    "title_len",
    "body_len",
    "mentions_tests",
    "has_checklist",
    "links_issue",
    "has_plan",
]
T0 = ["agent_code", "lang", "touches_tests"] + TIME + TEXT + SIZE4


def get(name):
    return pd.read_parquet(
        hf_hub_download(
            "hao-li/AIDev", f"{name}.parquet", repo_type="dataset", revision="v3"
        )
    )


def _is_bot(t):
    return (t["user_type"].fillna("").str.lower() == "bot") | t["user"].fillna(
        ""
    ).str.endswith("[bot]")


def build_v3() -> pd.DataFrame:
    pr = get("pull_request")
    for c in ["created_at", "closed_at", "merged_at"]:
        pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
    pr["pr_url"] = pr["repo_url"] + "/pulls/" + pr["number"].astype(str)
    sz = pd.read_parquet(
        ROOT / "data/training/aidev_v3_pr_size_features.parquet"
    ).rename(columns={"pr_id": "id"})
    repo = get("repository")[["id", "language"]].rename(columns={"id": "repo_id"})
    com, rcm = get("pr_comments"), get("pr_review_comments_v2")
    com["bot"], rcm["bot"] = _is_bot(com), _is_bot(rcm)
    cnt = com.groupby("pr_id").agg(n_com=("bot", "size"), n_com_bot=("bot", "sum"))
    rcnt = rcm.groupby("pull_request_url").agg(
        n_rc=("bot", "size"), n_rc_bot=("bot", "sum")
    )
    d = (
        pr.merge(sz, on="id", how="left")
        .merge(repo, on="repo_id", how="left")
        .merge(cnt, left_on="id", right_index=True, how="left")
        .merge(rcnt, left_on="pr_url", right_index=True, how="left")
    )
    for c in ["n_com", "n_com_bot", "n_rc", "n_rc_bot"]:
        d[c] = d[c].fillna(0)
    d["effort"] = d["n_com"] + d["n_rc"]
    d["effort_human"] = d["effort"] - d["n_com_bot"] - d["n_rc_bot"]
    d["merged"] = d["merged_at"].notna().astype(int)
    d["instant"] = ((d["merged_at"] - d["created_at"]).dt.total_seconds() < 60).astype(
        int
    )
    body = d["body"].fillna("")
    d["title_len"] = d["title"].fillna("").str.len()
    d["body_len"] = body.str.len()
    d["mentions_tests"] = body.str.contains("test", case=False).astype(int)
    d["has_checklist"] = body.str.contains(r"- \[[ xX]\]", regex=True).astype(int)
    d["links_issue"] = body.str.contains(r"#\d+", regex=True).astype(int)
    d["has_plan"] = body.str.contains(
        r"plan|steps|reproduce|expected|why|context", case=False, regex=True
    ).astype(int)
    d["created_hour"] = d["created_at"].dt.hour
    d["created_dow"] = d["created_at"].dt.dayofweek
    d["is_weekend"] = d["created_dow"].isin([5, 6]).astype(int)
    d["agent_code"] = d["agent"].astype("category").cat.codes
    d["lang"] = d["language"].astype("category").cat.codes
    d["total_changes"] = d["add_sum"] + d["del_sum"]
    for c in ["total_changes", "add_sum", "del_sum", "n_files"]:
        d["log_" + c] = np.log1p(d[c].clip(lower=0))
    d["touches_tests"] = d["touches_tests"].astype(float)
    return (
        d[(d["state"] == "closed") & d["n_files"].notna()]
        .sort_values("created_at")
        .reset_index(drop=True)
    )
