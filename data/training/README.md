# data/training

This folder holds the raw, self-collected agent-PR dataset used for Phase 0
model validation. **The actual data files are gitignored** — they're
regenerable from the GitHub API via `research/pull_pr_data.py`, so they
aren't committed to keep the repo small and avoid redistributing scraped
GitHub data wholesale.

## Regenerating the dataset

```bash
cd research
cp ../.env.example ../.env   # add your own GITHUB_TOKEN
pip install -r requirements.txt
python pull_pr_data.py
```

See the script's docstring and `--help` for options (`--repos`, `--authors`,
`--limit`, `--include-force-push`).

## Schema

Output: `pr_dataset_raw.csv`, one row per pull request.

| Column | Type | Description |
|---|---|---|
| `repo` | string | `owner/name` of the repository |
| `pr_number` | int | PR number within the repo |
| `author` | string | GitHub login of the PR author (bot/app account) |
| `created_at` | datetime (UTC) | When the PR was opened |
| `closed_at` | datetime (UTC) | When the PR was closed (merged or not); empty if still open |
| `merged_at` | datetime (UTC) | When the PR was merged; empty if never merged |
| `merged` | bool | Derived: `True` if `merged_at` is set |
| `state` | string | `open` or `closed` (GitHub's state field) |
| `additions` | int | Lines added |
| `deletions` | int | Lines removed |
| `diff_size` | int | `additions + deletions` |
| `changed_files` | int | Number of files touched |
| `commits` | int | Number of commits in the PR |
| `comments` | int | Issue-level comment count |
| `review_comments` | int | Code review comment count |
| `has_plan` | bool | Heuristic: does the PR body contain something resembling a stated plan (headers, numbered steps, checklists)? |
| `body_length` | int | Character length of the PR description |
| `title` | string | PR title |
| `duration_hours` | float or null | Hours between `created_at` and `closed_at`; null if still open |
| `force_pushed` | bool or null | Whether a force-push occurred during review. Null unless the script was run with `--include-force-push` |

## Known limitations (update as discovered)

- **Sample is not a random sample of all agent PRs** — it's limited to the repos and bot author logins listed in `pull_pr_data.py`, which were chosen because they're known to receive agent PR traffic, not randomly selected. Treat findings as directional, not universally representative, until the sample is broadened.
- **`has_plan` is a keyword/pattern heuristic**, not a semantic understanding of whether a real plan was stated. It will have false positives and negatives — documented honestly, not treated as ground truth.
- **`facebook/react` is excluded** — the GitHub Search API consistently returns a 422 error for structured queries against this repo (confirmed across multiple runs and retry attempts), for reasons not yet understood. See commit history in `research/pull_pr_data.py` for details.
- **Some agent identities are hard to pin down.** GitHub's native agent flow can route PRs from different underlying models (e.g. Claude, Codex) through a shared `copilot-swe-agent` app identity, so per-agent breakdowns may undercount some agents. Documented as a caveat, not silently ignored.