"""Download AIDev tag v3 (matches the Circuit Breaker paper's data), print schemas, check for truncation."""

import time

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

REV = "v3"
FILES = [
    "pull_request",
    "repository",
    "pr_comments",
    "pr_reviews",
    "pr_review_comments_v2",
    "pr_timeline",
    "pr_commits",
]


def get(name, repo="hao-li/AIDev", rev=REV):
    for i in range(1, 9):
        try:
            return hf_hub_download(
                repo, f"{name}.parquet", repo_type="dataset", revision=rev
            )
        except Exception as e:
            w = min(2**i, 120)
            print(f"{name}: {type(e).__name__}, retry {i}/8 in {w}s", flush=True)
            time.sleep(w)
    raise SystemExit(f"{name} failed; re-run to resume")


paths = {}
for n in FILES:
    paths[n] = get(n)
    pf = pq.ParquetFile(paths[n])
    cols = ", ".join(
        f"{c}:{t}" for c, t in zip(pf.schema_arrow.names, pf.schema_arrow.types)
    )
    print(f"\n{n}: {pf.metadata.num_rows:,} rows\n  {cols}", flush=True)

print(
    "\n=== TRUNCATION CHECK: per-PR row counts (highest values and how many PRs have them) ==="
)
for name in ["pr_comments", "pr_reviews", "pr_review_comments_v2", "pr_commits"]:
    names = pq.ParquetFile(paths[name]).schema_arrow.names
    key = next((k for k in ["pr_id", "pull_request_url"] if k in names), None)
    if key is None:
        print(f"{name}: no PR key among {names}")
        continue
    c = pd.read_parquet(paths[name], columns=[key])[key].value_counts()
    top = c.value_counts().sort_index(ascending=False).head(6)
    print(
        f"{name} (key {key}): PRs {len(c):,} | max per PR {c.max()} | highest counts -> #PRs: "
        + ", ".join(f"{k}:{v}" for k, v in top.items())
    )

pr3 = pd.read_parquet(paths["pull_request"])
pr5 = pd.read_parquet(
    hf_hub_download("hao-li/AIDev", "pull_request.parquet", repo_type="dataset"),
    columns=["id", "state", "merged_at"],
)
print(
    f"\nv3 PRs: {len(pr3):,} | also in current main table: {pr3['id'].isin(pr5['id']).mean():.3f}"
)
m = pr3[["id", "state", "merged_at"]].merge(
    pr5, on="id", how="left", suffixes=("_v3", "_v5")
)
m["merged_v3"], m["merged_v5"] = m["merged_at_v3"].notna(), m["merged_at_v5"].notna()
print(
    "state v3 vs v5:\n",
    pd.crosstab(m["state_v3"], m["state_v5"].fillna("missing")).to_string(),
)
print("merged v3 vs v5:\n", pd.crosstab(m["merged_v3"], m["merged_v5"]).to_string())
