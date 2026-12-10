"""Per-PR comment/review counts from AIDev (small columns only), retry + resumable per file.

Tables use different PR keys (pr_id / pull_request_url / issue_url); the key used is
recorded in a `key_type` column so the experiment can join each file correctly.
"""

import time
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/training/cache/review_counts"
OUT.mkdir(parents=True, exist_ok=True)
WANT = [
    "pr_id",
    "pull_request_url",
    "issue_url",
    "user",
    "user_type",
    "state",
    "submitted_at",
    "created_at",
    "pull_request_review_id",
    "in_reply_to_id",
]
KEYS = ["pr_id", "pull_request_url", "issue_url"]
FILES = ["pr_reviews", "pr_review_comments", "pr_comments"]


def retry(fn, label, tries=8):
    for i in range(1, tries + 1):
        try:
            return fn()
        except Exception as e:
            wait = min(2**i, 120)
            print(
                f"{label}: {type(e).__name__}, retry {i}/{tries} in {wait}s", flush=True
            )
            time.sleep(wait)
    raise SystemExit(f"{label} failed; re-run to resume")


fs = HfFileSystem()
for name in FILES:
    target = OUT / f"{name}.parquet"
    if target.exists():
        print(name, "cached")
        continue
    path = f"datasets/hao-li/AIDev/{name}.parquet"

    def schema():
        with fs.open(path, "rb") as f:
            pf = pq.ParquetFile(f)
            return pf.schema_arrow, pf.num_row_groups

    sch, ngroups = retry(schema, f"{name} schema")
    print(
        f"\n{name}: {ngroups} row groups\n  "
        + ", ".join(f"{n}:{t}" for n, t in zip(sch.names, sch.types))
    )
    key = next((k for k in KEYS if k in sch.names), None)
    if key is None:
        print(f"  no usable PR key in {name}; skipping")
        continue
    cols = [c for c in WANT if c in sch.names]
    print(f"  using key: {key}")
    parts = []
    for g in range(ngroups):

        def read():
            with fs.open(path, "rb") as f:
                return pq.ParquetFile(f).read_row_group(g, columns=cols).to_pandas()

        t = retry(read, f"{name} group {g}")
        bot = pd.Series(False, index=t.index)
        if "user_type" in t:
            bot |= t["user_type"].fillna("").str.lower() == "bot"
        if "user" in t:
            bot |= t["user"].fillna("").str.endswith("[bot]")
        t["is_bot"] = bot
        parts.append(
            t.groupby(key).agg(n_all=("is_bot", "size"), n_bot=("is_bot", "sum"))
        )
        if g % 5 == 0 or g == ngroups - 1:
            print(f"  {name} group {g + 1}/{ngroups}", flush=True)
    res = pd.concat(parts).groupby(level=0).sum()
    res["n_human"] = res["n_all"] - res["n_bot"]
    res.index.name = "key"
    res = res.reset_index()
    res["key_type"] = key
    res.to_parquet(target)
    print(
        f"  saved {name}: {len(res):,} PRs | median n_human={res['n_human'].median()} "
        f"| share with >=1 human={(res['n_human'] > 0).mean():.3f}"
    )
