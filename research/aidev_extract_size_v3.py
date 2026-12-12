"""Extract per-PR size features from AIDev pr_commit_details (resumable, parallel).

Streams only small columns (skips the 10 GB `patch` text), caches one small pickle
per parquet row group in data/training/cache/, and can be re-run safely after
a network failure: finished groups are skipped.
"""

import pickle
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem, hf_hub_download

PATH = "datasets/hao-li/AIDev@v3/pr_commit_details.parquet"
COLS = ["pr_id", "sha", "filename", "additions", "deletions", "status"]
CACHE = Path("data/training/cache/commit_details_v3")
OUT = Path("data/training/aidev_v3_pr_size_features.parquet")
WORKERS = 2
RETRIES = 8
TEST = re.compile(
    r"(^|/)(tests?|__tests__|spec)(/|$)|(_test|\.test|\.spec|_spec)\.|(^|/)test_", re.I
)


def retry(fn, label):
    for attempt in range(1, RETRIES + 1):
        try:
            return fn()
        except Exception as e:  # network errors surface as many exception types
            wait = min(2**attempt, 120)
            print(
                f"{label}: {type(e).__name__}, retry {attempt}/{RETRIES} in {wait}s",
                flush=True,
            )
            time.sleep(wait)
    return None


def process_group(g):
    out = CACHE / f"g{g:03d}.pkl"
    if out.exists():
        return g, "cached"

    def read():
        with HfFileSystem().open(PATH, "rb") as f:
            return pq.ParquetFile(f).read_row_group(g, columns=COLS).to_pandas()

    t = retry(read, f"group {g}")
    if t is None:
        return g, "FAILED"
    fn = t["filename"].fillna("")
    uniq = fn.unique()
    is_test = dict(zip(uniq, [bool(TEST.search(u)) for u in uniq]))
    t["is_test"] = fn.map(is_test)
    t["fh"] = pd.util.hash_array(fn.to_numpy(dtype=object))
    t["sh"] = pd.util.hash_array(t["sha"].fillna("").to_numpy(dtype=object))
    sums = t.groupby("pr_id").agg(
        add_sum=("additions", "sum"), del_sum=("deletions", "sum")
    )
    files = t[["pr_id", "fh", "is_test"]].drop_duplicates()
    shas = t[["pr_id", "sh"]].drop_duplicates()
    tmp = out.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump((sums, files, shas), fh)
    tmp.replace(out)
    return g, "ok"


def main():
    CACHE.mkdir(parents=True, exist_ok=True)

    def meta():
        with HfFileSystem().open(PATH, "rb") as f:
            return pq.ParquetFile(f).metadata

    md = retry(meta, "metadata")
    if md is None:
        sys.exit(
            "Cannot reach Hugging Face. Fix network/DNS, then re-run (progress is saved)."
        )
    n = md.num_row_groups
    todo = [g for g in range(n) if not (CACHE / f"g{g:03d}.pkl").exists()]
    print(f"{n} row groups, {n - len(todo)} cached, {len(todo)} to fetch", flush=True)

    t0, failed, done = time.time(), [], 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for fut in as_completed([ex.submit(process_group, g) for g in todo]):
            g, status = fut.result()
            done += 1
            if status == "FAILED":
                failed.append(g)
            print(
                f"[{done}/{len(todo)}] group {g}: {status} | {time.time() - t0:.0f}s",
                flush=True,
            )
    if failed:
        sys.exit(
            f"{len(failed)} groups failed: {sorted(failed)}. Re-run to retry only those."
        )

    parts = [pickle.load(open(CACHE / f"g{g:03d}.pkl", "rb")) for g in range(n)]
    sums = pd.concat([p[0] for p in parts]).groupby("pr_id").sum()
    files = (
        pd.concat([p[1] for p in parts])
        .drop_duplicates()
        .groupby("pr_id")
        .agg(n_files=("fh", "size"), n_test_files=("is_test", "sum"))
    )
    commits = pd.concat([p[2] for p in parts]).drop_duplicates().groupby("pr_id").size()
    out = sums.join(files).join(commits.rename("n_commits")).reset_index()
    out["touches_tests"] = out["n_test_files"] > 0
    out.to_parquet(OUT)

    pr = pd.read_parquet(
        hf_hub_download(
            "hao-li/AIDev", "pull_request.parquet", repo_type="dataset", revision="v3"
        ),
        columns=["id", "state", "agent"],
    )
    closed = pr[pr["state"] == "closed"]
    cov = closed["id"].isin(out["pr_id"])
    print(f"\nsaved {out.shape} -> {OUT}")
    print(
        f"closed PRs with commit details: {cov.mean():.3f} ({cov.sum():,} of {len(closed):,})"
    )
    print(
        "coverage by agent:\n", cov.groupby(closed["agent"]).mean().round(3).to_string()
    )
    print(
        out[["add_sum", "del_sum", "n_files", "n_commits", "touches_tests"]]
        .describe()
        .round(1)
    )


if __name__ == "__main__":
    main()
