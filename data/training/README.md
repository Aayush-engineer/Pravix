# data/training

Everything in this folder except this README is generated locally and gitignored. AIDev content is not redistributed: each source repository keeps its own license (see the dataset card at huggingface.co/datasets/hao-li/AIDev), so this repository publishes aggregate results only. Do not commit, share or publish any file listed below.

`make data` (run from the repository root) creates these from the AIDev dataset on Hugging Face:

| Path | What it is | Script |
|---|---|---|
| `aidev_pr_size_features.parquet` | Per-PR size aggregates for the current release (`main`): `pr_id`, `add_sum`, `del_sum`, `n_files`, `n_test_files`, `n_commits`, `touches_tests`. Summed over all commits in `pr_commit_details`, so they describe the PR as it ended. | `research/aidev_extract_size.py` |
| `aidev_v3_pr_size_features.parquet` | The same columns for the v3 tag, the version the Circuit Breaker paper appears to use. | `research/aidev_extract_size_v3.py` |
| `cache/commit_details/`, `cache/commit_details_v3/` | One small pickle per parquet row group, so interrupted extraction can resume. | same scripts |
| `cache/review_counts/` | Per-PR counts of reviews, comments and review comments, split into bot and human (`n_all`, `n_bot`, `n_human`), from the `main` tables. v3 effort labels are computed in memory by `research/aidev_v3.py`. | `research/aidev_extract_reviews.py` |
| `v3_submitters.parquet` | An integer submitter code per v3 PR (assigned in order of first appearance, so identical on every run) and the source it came from. | `research/aidev_submitters.py` |
| `*.log` | Working copies of what the scripts print. The committed copies are in `research/results/`. | |

The submitter codes carry no names, logins or emails, but they identify a person within the dataset. Rerunning the script on the public data rebuilds the mapping, so do not publish this file or any per-submitter results.

`pr_dataset_raw.csv` and its `.bak`, if present, are the vscode-centered sample scraped by the original Phase 0 plan with `research/pull_pr_data.py`. The audit does not use them.

Extraction streams only small columns from very large files. It takes about an hour on a slow connection and resumes where it stopped. See the Reproduce section of `research/findings.md` for timeouts and IPv6 on WSL.
