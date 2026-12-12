"""Experiment 4: rebuild the Circuit Breaker setup on AIDev tag v3, then add user-disjoint evaluation."""

import numpy as np
import pandas as pd
from huggingface_hub import hf_hub_download
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit

from aidev_common import ROOT


def get(name):
    return pd.read_parquet(
        hf_hub_download(
            "hao-li/AIDev", f"{name}.parquet", repo_type="dataset", revision="v3"
        )
    )


def is_bot(t):
    return (t["user_type"].fillna("").str.lower() == "bot") | t["user"].fillna(
        ""
    ).str.endswith("[bot]")


pr = get("pull_request")
for c in ["created_at", "closed_at", "merged_at"]:
    pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
pr["pr_url"] = pr["repo_url"] + "/pulls/" + pr["number"].astype(str)
sz = pd.read_parquet(ROOT / "data/training/aidev_v3_pr_size_features.parquet").rename(
    columns={"pr_id": "id"}
)
repo = get("repository")[["id", "language"]].rename(columns={"id": "repo_id"})

com = get("pr_comments")
com["bot"] = is_bot(com)
rcm = get("pr_review_comments_v2")
rcm["bot"] = is_bot(rcm)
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
d["instant"] = ((d["merged_at"] - d["created_at"]).dt.total_seconds() < 60).astype(int)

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

SIZE = ["log_total_changes"]
T0 = [
    "agent_code",
    "created_hour",
    "created_dow",
    "is_weekend",
    "lang",
    "title_len",
    "body_len",
    "mentions_tests",
    "has_checklist",
    "links_issue",
    "has_plan",
    "log_add_sum",
    "log_del_sum",
    "log_n_files",
    "log_total_changes",
    "touches_tests",
]

closed = (
    d[(d["state"] == "closed") & d["n_files"].notna()]
    .sort_values("created_at")
    .reset_index(drop=True)
)
print(
    f"v3 PRs {len(d):,} | closed with size features {len(closed):,} | instant-merged {closed['instant'].mean():.3f}"
)


def fit_auc(tr, te, y, cols):
    m = HistGradientBoostingClassifier(
        max_iter=200, learning_rate=0.08, random_state=42
    )
    m.fit(tr[cols], tr[y])
    return roc_auc_score(te[y], m.predict_proba(te[cols])[:, 1])


def evaluate(df, label):
    df = df.reset_index(drop=True)
    thr = max(
        df["effort"].quantile(0.8), 1
    )  # paper-style: threshold over the whole set
    df["hc"] = (df["effort"] >= thr).astype(int)
    print(
        f"\n=== {label} | rows {len(df):,} | effort threshold >= {thr:.0f} | high-cost share {df['hc'].mean():.2f}"
    )
    cut = int(len(df) * 0.8)
    tr_t, te_t = df.iloc[:cut], df.iloc[cut:]
    seen = te_t["user_id"].isin(set(tr_t["user_id"]))
    print(f"temporal-test PRs from users seen in train: {seen.mean():.2f}")
    splits = {
        "temporal 80/20": (tr_t, te_t),
        "temporal, unseen users only": (tr_t, te_t[~seen]),
    }
    for name, groups in [("repo-disjoint", "repo_id"), ("user-disjoint", "user_id")]:
        i_tr, i_te = next(
            GroupShuffleSplit(1, test_size=0.2, random_state=42).split(
                df, groups=df[groups]
            )
        )
        splits[name] = (df.iloc[i_tr], df.iloc[i_te])
    for name, (tr, te) in splits.items():
        if len(te) < 300 or te["hc"].nunique() < 2:
            print(f"  {name:30s} skipped (test rows {len(te)})")
            continue
        print(
            f"  {name:30s} test {len(te):>6,} | size-only AUC={fit_auc(tr, te, 'hc', SIZE):.3f} "
            f"| T0-lite AUC={fit_auc(tr, te, 'hc', T0):.3f}",
            flush=True,
        )


evaluate(closed, "closed PRs (includes instant merges)")
evaluate(closed[closed["instant"] == 0], "closed PRs, instant merges removed")

print("\n=== WASTED EFFORT AND MERGE RATE BY EFFORT LEVEL ===")
thr = max(closed["effort"].quantile(0.8), 1)
for lab, df in [
    ("all closed", closed),
    ("no instant merges", closed[closed["instant"] == 0]),
]:
    waste = df.loc[df["merged"] == 0, "effort"].sum() / df["effort"].sum()
    waste_h = df.loc[df["merged"] == 0, "effort_human"].sum() / df["effort_human"].sum()
    print(
        f"{lab}: share of messages on never-merged PRs = {waste:.3f} (human-only {waste_h:.3f}); "
        f"never-merged PRs are {1 - df['merged'].mean():.3f} of PRs"
    )
    t = (
        df.assign(hc=(df["effort"] >= thr))
        .groupby(["agent", "hc"])["merged"]
        .agg(["size", "mean"])
        .round(3)
    )
    print(t.to_string())
