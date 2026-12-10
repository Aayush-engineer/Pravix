"""Experiment 3b: mirror the Circuit Breaker setup more closely (bots counted, >=100-star repos, 80/20)."""

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download
from scipy.stats import spearmanr
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from aidev_common import ROOT, build

d = build()
RC = ROOT / "data/training/cache/review_counts"


def load(name, col):
    t = pd.read_parquet(RC / f"{name}.parquet")
    return t.set_index("key")[col] if "key" in t.columns else t[col]


d["pr_url"] = d["repo_url"] + "/pulls/" + d["number"].astype(str)
for col, out in [("n_all", "eff_all"), ("n_human", "eff_human")]:
    d[out] = (
        d["id"].map(load("pr_reviews", col)).fillna(0)
        + d["id"].map(load("pr_comments", col)).fillna(0)
        + d["pr_url"].map(load("pr_review_comments", col)).fillna(0)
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

big = d["stars"].fillna(0) >= 100
print(
    f"PRs in repos with >=100 stars: {big.mean():.3f} ({big.sum():,}) | repos: {d.loc[big, 'repo_id'].nunique():,}"
)
print(
    f"bot share of all review/comment messages: {1 - d['eff_human'].sum() / d['eff_all'].sum():.3f}"
)
for lab, col in [("bots incl.", "eff_all"), ("human only", "eff_human")]:
    print(
        f"Spearman(log_changes, effort {lab}) = {spearmanr(d['log_changes'], d[col])[0]:.3f}"
    )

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


def run(df, label):
    df = df.reset_index(drop=True)
    cut = int(len(df) * 0.8)
    hold = (pd.util.hash_array(df["repo_id"].astype("int64").to_numpy()) % 5) == 0
    splits = {
        "temporal 80/20": (df.iloc[:cut], df.iloc[cut:]),
        "repo-disjoint": (df[~hold], df[hold]),
    }
    print(f"\n{label} | rows {len(df):,}")
    for split, (tr, te) in splits.items():
        for lname, ecol in [("bots incl.", "eff_all"), ("human only", "eff_human")]:
            thr = max(tr[ecol].quantile(0.8), 1)
            ytr, yte = (tr[ecol] >= thr).astype(int), (te[ecol] >= thr).astype(int)
            res = []
            for fname, cols in [("size-only", SIZE), ("struct", STRUCT)]:
                m = HistGradientBoostingClassifier(
                    max_iter=200, learning_rate=0.08, random_state=0
                )
                m.fit(tr[cols], ytr)
                res.append(
                    f"{fname} AUC={roc_auc_score(yte, m.predict_proba(te[cols])[:, 1]):.3f}"
                )
            print(
                f"  {split:15s} {lname:11s} thr>={thr:.0f} prev={yte.mean():.2f} | "
                + " | ".join(res),
                flush=True,
            )


run(d, "ALL repos")
run(d[big], "repos with >=100 stars")
