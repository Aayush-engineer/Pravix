# Findings

**Status:** exploratory Phase 0 audit by a single author, not peer reviewed. Every number below comes from a script in `research/` and a log in `research/results/`. Where a result depends on a proxy or a choice I made, it says so.

## Question

Can cheap structural features of an agent-authored pull request predict (a) whether it is merged and (b) how much review activity it attracts, and do the usual evaluation splits overstate how well that works for people the model has never seen?

## Data

- **AIDev tag v3**: 33,596 PRs, 2,807 repos, created 2024-12-24 to 2025-07-30. This appears to be the dataset behind the MSR '26 Circuit Breaker paper. It matches the paper's 21,799 Codex PRs and its 42.9% Codex instant-merge share.
- **AIDev main (v5)**: cutoff 2026-03-31. 331,008 closed PRs with commit details, in 22,308 repos.
- Only closed PRs are used. Merged means `merged_at` is set. An instant merge is a merge within 60 seconds of creation.

## Labels and features, and their limits

- **Effort** = comments + review comments per PR (v3 experiments follow the paper: bots included; the v5 experiments also add review objects). **High effort** = at or above the 80th percentile, minimum 1 message.
- **Size** features are summed over all commits in `pr_commit_details`. They describe the PR as it ended, not as it was opened, and can count a line more than once.
- **Text** features come from the final PR description, which agents can edit after creation.
- **History** features (v5 only) use only PRs of the same user or repo that had closed before the current PR was opened.
- Copilot, Devin and Cursor PRs are authored by one bot account each, so "user" is a person only for Codex and Claude Code (459 PRs in v3). Submitter-disjoint results are meaningful for Codex, not for the other agents.
- Our features are a simplified subset of the paper's (no CI, docs or dependency file flags) and the model is scikit-learn HistGradientBoosting, not LightGBM.

## Results

### 1. History explains most of the headline merge AUC (v5, temporal split, last 25% of PRs)

| Features | Overall AUC | Within-repo AUC (95% CI over 447 repos) |
|---|---|---|
| History only (user and repo past merge rate, self-owned flag) | 0.801 | 0.542 [0.525, 0.558] |
| Structure only (size, files, tests, description; no commit count) | 0.635 | 0.605 [0.591, 0.619] |
| History + structure | 0.822 | 0.628 [0.613, 0.643] |

In the single-commit cohort with repo-disjoint evaluation, within-repo AUC is 0.602 for history, 0.627 for structure and 0.666 for both. Adding the final commit count raised within-repo merge AUC by about 0.015 here, and within-repo effort AUC by about 0.04 (`exp3.log`), which is consistent with a leak of review-time activity. Source: `results/exp2.log`.

### 2. Review effort in v5

- Paper-style label (bot messages counted), size alone, repo-disjoint: AUC 0.662. The paper reports 0.65 for the same split (`exp3b.log`).
- Human-messages-only label, within-repo AUC, repo-disjoint: size alone 0.693, full structure set 0.700. In the single-commit cohort, size alone is at chance (0.506) (`exp3.log`).
- Bots wrote 55.9% of all review and comment messages.

Sources: `results/exp3.log`, `results/exp3b.log`.

### 3. Reproduction attempt on v3 (31,268 closed PRs with size features)

| Evaluation | Paper | Our simplified model |
|---|---|---|
| Temporal 80/20 | 0.957 | 0.946 |
| Repo-disjoint | 0.8345 | 0.831 +/- 0.025 (5 seeds) |
| User-disjoint | not reported | **0.752 +/- 0.053** |
| User-disjoint, instant merges removed (21,722 PRs) | not reported | 0.785 +/- 0.019 |

Size alone: the paper reports 0.933 on a temporal split. One size feature gives 0.564 and four size columns give 0.652 in ours. **We could not reproduce the paper's size-only baseline.** Sources: `results/exp4.log`, `results/exp5.log`.

### 4. Submitter memorization (v3, Codex only, instant merges removed, 1,074 users)

| Target | Model | Temporal | User-disjoint |
|---|---|---|---|
| High effort | all features | 0.882 | 0.630 +/- 0.038 |
| High effort | size only (4) | 0.596 | 0.494 +/- 0.020 |
| Merged | all features | 0.602 | 0.610 +/- 0.026 |

90% of the temporal test rows come from users who also appear in training. With a human-messages-only label the gap persists (0.837 temporal, 0.583 +/- 0.037 user-disjoint, and size alone also gets 0.583). Sources: `results/exp6.log`, `results/exp7.log`.

### 5. What "high effort" means

- For Codex, Devin and Cursor, 33% to 40% of high-effort PRs have zero human messages. For Copilot it is 2.5%.
- Merge rate of high-effort versus low-effort PRs differs by agent and does not point one way: Copilot 0.68 vs 0.36, Devin 0.54 vs 0.63, Codex 0.72 vs 0.87 (0.71 vs 0.75 without instant merges).
- Never-merged PRs receive about their proportional share of messages: 23% of closed PRs and 31% of messages (33% and 32% without instant merges).

Sources: `results/exp4.log`, `results/exp7.log`.

## What these results support

- A simplified model matches the paper's full-model AUC on the paper's own splits, and loses roughly 0.2 on unseen submitters. A few submitters account for most PRs, and a person's PRs resemble each other.
- On unseen submitters, merge outcome is barely predictable from these features (about 0.57 to 0.61 on v3, about 0.60 to 0.67 within repos on v5).
- "High effort" measures engagement, partly by bots, and is not waste.

## What these results do not support

- That the paper is wrong. Our features and label differ from theirs, and their feature table is not in their package.
- That any feature is known at creation time. Size and text are final-state proxies.
- Anything about ghosting. It has not been tested.
- Anything about the human submitters of Copilot, Devin or Cursor PRs.
- Anything about existing triage tools. They have not been benchmarked.
- That a deployed scorer would be useful.

## Next

1. Recover a human submitter for bot-authored agents from `pr_timeline` (assignee and actor fields).
2. Build the ghosting label from the timeline and test it.
3. Build true creation-time features from first-commit data or GH Archive events.
4. Benchmark existing triage tools against merge, ghosting and effort.
5. Add repo-level bootstrap intervals and multiple seeds to every experiment.

## Reproduce

Run the extract scripts and `aidev_experiment1.py` from the repository root and the other scripts from `research/`, using the virtualenv. The first downloads are large and a flaky connection may need IPv6 disabled.

    python research/aidev_extract_size.py
    python research/aidev_extract_reviews.py
    python research/aidev_extract_size_v3.py
    cd research
    python aidev_experiment2.py
    python aidev_experiment3.py
    python aidev_experiment3b.py
    python aidev_experiment4.py
    python aidev_experiment5.py
    python aidev_experiment6.py
    python aidev_experiment7.py
