"""Check that tag v3 matches the Circuit Breaker paper, and how the 30-row cap affects the effort label."""

import pandas as pd
from huggingface_hub import hf_hub_download


def get(name):
    return pd.read_parquet(
        hf_hub_download(
            "hao-li/AIDev", f"{name}.parquet", repo_type="dataset", revision="v3"
        )
    )


pr = get("pull_request")
for c in ["created_at", "closed_at", "merged_at"]:
    pr[c] = pd.to_datetime(pr[c], utc=True, errors="coerce")
pr["instant"] = ((pr["merged_at"] - pr["created_at"]).dt.total_seconds() < 60).astype(
    int
)
print(
    f"PRs {len(pr):,} | merged {pr['merged_at'].notna().mean():.3f} | open {(pr['state'] == 'open').mean():.3f}"
)
print(
    f"instant-merge share of ALL PRs: {pr['instant'].mean():.3f}  (package README says 0.326)"
)
print("by agent (n, merged rate, instant share):")
print(
    pr.assign(m=pr["merged_at"].notna())
    .groupby("agent")
    .agg(n=("m", "size"), merged=("m", "mean"), instant=("instant", "mean"))
    .round(3)
    .to_string()
)


def is_bot(t):
    return (t["user_type"].fillna("").str.lower() == "bot") | t["user"].fillna(
        ""
    ).str.endswith("[bot]")


com = get("pr_comments")
com["bot"] = is_bot(com)
rcm = get("pr_review_comments_v2")
rcm["bot"] = is_bot(rcm)
pr["pr_url"] = pr["repo_url"] + "/pulls/" + pr["number"].astype(str)
cnt = com.groupby("pr_id").agg(n_com=("bot", "size"), n_com_bot=("bot", "sum"))
rcnt = rcm.groupby("pull_request_url").agg(
    n_rc=("bot", "size"), n_rc_bot=("bot", "sum")
)
print(
    f"\nreview-comment URL join: {rcnt.index.isin(pr['pr_url']).mean():.3f} of URLs match a PR"
)
d = pr.join(cnt, on="id").join(rcnt, on="pr_url")
for c in ["n_com", "n_com_bot", "n_rc", "n_rc_bot"]:
    d[c] = d[c].fillna(0)
d["effort"] = d["n_com"] + d["n_rc"]
thr = d["effort"].quantile(0.8)
print(
    f"\neffort quantiles (comments + review_comments, bots included): "
    f"{d['effort'].quantile([0.5, 0.75, 0.8, 0.9, 0.95, 0.99]).to_dict()}"
)
print(
    f"threshold (80th pct) = {thr:.0f} | PRs at/above threshold: {(d['effort'] >= max(thr, 1)).mean():.3f}"
)
hi = d["effort"] >= max(thr, 1)
print(
    f"capped comments (n_com == 30): {(d['n_com'] == 30).sum()} PRs | among high-effort PRs: {(d.loc[hi, 'n_com'] == 30).mean():.3f}"
)
print(
    f"bot share of comment+review-comment messages: "
    f"{(d['n_com_bot'].sum() + d['n_rc_bot'].sum()) / d['effort'].sum():.3f}"
)
print("merge rate high vs low effort (closed PRs only):")
cl = d[d["state"] == "closed"].copy()
cl["hi"] = cl["effort"] >= max(thr, 1)
print(
    cl.groupby("hi")["merged_at"].apply(lambda s: s.notna().mean()).round(3).to_string()
)
