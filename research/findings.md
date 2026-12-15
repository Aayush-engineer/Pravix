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
- **History** features (v5 only) use only PRs of the same user or repo that had closed before the current PR was opened. The shrinkage prior is the global merge rate over all PRs, which is a small look-ahead (kept so the logged results stay reproducible).
- Copilot, Devin and Cursor PRs are authored by one bot account each, so "user" is a person only for Codex and Claude Code (459 PRs in v3). Submitter-disjoint results are meaningful for Codex, not for the other agents.
- Our features are a simplified subset of the paper's (no CI, docs or dependency file flags) and the model is scikit-learn HistGradientBoosting, not LightGBM.

## Related work (read from abstracts and excerpts only)

Several points in this audit overlap with published work. I list it here so the claims below are read as confirmations and quantifications, not as discoveries.

- Circuit Breaker, "Early-Stage Prediction of Review Effort in AI-Generated Pull Requests" (MSR '26, arXiv:2601.00753): the final version reports size-only AUC falling from 0.93 to 0.65 on a repo-disjoint split and attributes this to temporal confounders. It also states 99% label agreement when bot messages are excluded. I have not checked how that agreement was computed; section 5 below reports that 33% to 40% of high-effort PRs from three agents have no human message.
- "Let's Make Every Pull Request Meaningful" (arXiv:2601.18749): regression analysis of human and agentic PRs; reports that submitter attributes dominate merge outcomes.
- "Reliable Mining of Heterogeneous AI Coding-Agent Data" (arXiv:2611.20297): reports that pooling records from several agents can reverse conclusions, and that removing the dominant agent flips a merge-rate gap. Section 7 below is a similar decomposition for AUC.
- "Predicting Acceptance and Review Effort in Human and Agent Pull Requests" (arXiv:2607.12057): a leakage-aware, submission-time-features pipeline on AIDev.
- An IJRASET paper (doi:10.22214/ijraset.2026.84804) argues that repository popularity confounds agent PR acceptance and reports that AIDev's 100+ star tier covers a small share of decided agent PRs. I have not verified that figure.

What this audit adds, as far as I know: submitter-disjoint evaluation with recovered submitters for four agents (the effect is large for Codex and absent for Copilot), the human versus bot breakdown of the effort label, a history-only baseline with within-repo AUC, and code, tests and logs for all of it. Everything here uses AIDev's curated subset of repositories with 100 or more stars, a small and popular slice of agent PRs, so none of it should be assumed to generalize to ordinary repositories.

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
| "User-disjoint" (bot accounts counted as users; **superseded by section 6**) | not reported | 0.752 +/- 0.053 |
| Same, instant merges removed (21,722 PRs; **superseded by section 6**) | not reported | 0.785 +/- 0.019 |

Size alone: the paper reports 0.933 on a temporal split. One size feature gives 0.564 and four size columns give 0.652 in ours. **We could not reproduce the paper's size-only baseline.** Sources: `results/exp4.log`, `results/exp5.log`.

### 4. Submitter memorization (v3, Codex only, instant merges removed, 1,074 users)

| Target | Model | Temporal | User-disjoint |
|---|---|---|---|
| High effort | all features | 0.882 | 0.630 +/- 0.038 |
| High effort | size only (4) | 0.596 | 0.494 +/- 0.020 |
| Merged | all features | 0.602 | 0.610 +/- 0.026 |

90% of the temporal test rows come from users who also appear in training. With a human-messages-only label the gap persists (0.837 temporal, 0.583 +/- 0.037 user-disjoint, and size alone also gets 0.583). Section 6 reports 0.649 +/- 0.031 for the same cohort under a different assignment of submitters to folds; earlier salted versions of that experiment gave 0.66 to 0.68 (`results/superseded/`), so treat the Codex figure as roughly 0.63 to 0.68. Sources: `results/exp6.log`, `results/exp7.log`.

### 5. What "high effort" means

- For Codex, Devin and Cursor, 33% to 40% of high-effort PRs have zero human messages. For Copilot it is 2.5%.
- Merge rate of high-effort versus low-effort PRs differs by agent and does not point one way: Copilot 0.68 vs 0.36, Devin 0.54 vs 0.63, Codex 0.72 vs 0.87 (0.71 vs 0.75 without instant merges).
- Never-merged PRs receive about their proportional share of messages: 23% of closed PRs and 31% of messages (33% and 32% without instant merges).

Sources: `results/exp4.log`, `results/exp7.log`.

## 6. Recovered submitters per agent (v3, instant merges removed, Experiment 8)

Sections 3 to 5 group by the PR's `user_id`, which is a person only for Codex and Claude Code. Copilot, Devin and Cursor PRs are authored by a bot account, so any "user-disjoint" result there that grouped by `user_id` is superseded by this section. Here a pseudonymous submitter is recovered per PR: the PR author (Codex, Claude Code), the PR assignee (Copilot) or a human co-author trailer in the commit messages (Devin, Cursor). Submitters are stored only as integer codes assigned in order of first appearance, and only aggregates are published. I have not verified that an assignee or co-author is the person who triggered the agent.

<!-- sec6:start -->

| Agent | Coverage | Submitters | Top-10 share | Test rows from seen submitters | High effort: temporal / submitter-disjoint | Merged: temporal / submitter-disjoint |
|---|---|---|---|---|---|---|
| Copilot | 0.998 | 940 | 0.13 | 0.48 | 0.796 / 0.800 +/- 0.012 | 0.719 / 0.726 +/- 0.017 |
| Devin | 0.960 | 499 | 0.30 | 0.75 | 0.639 / 0.713 +/- 0.022 | 0.664 / 0.636 +/- 0.037 |
| Cursor | 0.683 | 241 | 0.31 | 0.66 | 0.556 / 0.554 +/- 0.048 | 0.623 / 0.660 +/- 0.031 |
| Codex | 0.998 | 1,066 | 0.55 | 0.91 | 0.883 / 0.649 +/- 0.031 | 0.606 / 0.575 +/- 0.019 |
| Pooled | - | 2,844 | 0.33 | 0.74 | 0.864 / 0.814 +/- 0.023 | 0.613 / 0.666 +/- 0.010 |

<!-- sec6:end -->

AUC of the full feature set, 5 seeds for the disjoint splits; coverage is the share of PRs with a recovered submitter. An earlier version of this experiment hashed submitters with a random salt, which changed the fold assignment on every run: one salted run is kept in `results/superseded/exp8_salted_a.log` (Codex effort 0.68, pooled 0.83); a second run with another salt, in a separate clone, gave 0.66 and 0.81 (its log was lost when a temporary directory was cleared, so those two figures come from my terminal output); individual cells moved by up to about 0.06 across the runs. Treat any single cell as uncertain by roughly that much, and the pattern across agents as the finding. Claude Code was skipped (356 rows). The memorization effect is large only where a few submitters dominate (Codex). For Copilot, where submitters are spread out, temporal and submitter-disjoint results match, and size alone reaches about 0.77 for effort and 0.69 for merge. Sources: `results/submitters.log`, `results/exp8.log`.

## 7. Where the pooled temporal AUC comes from (v3, Experiment 9)

| Cohort (temporal 80/20, single seed) | Rows | Effort threshold | Codex share of test | Full features | Size only (4) |
|---|---|---|---|---|---|
| All closed, instant merges included (paper-like) | 31,268 | 2 | 0.77 | 0.946 | 0.652 |
| All closed, Codex removed | 10,281 | 6 | 0.00 | 0.748 | 0.702 |
| Non-Codex, instant merges removed | 10,086 | 6 | 0.00 | 0.743 | 0.706 |
| Codex only, instant merges included | 20,987 | 1 | 1.00 | 0.959 | 0.588 |
| Codex only, instant merges removed | 11,636 | 1 | 1.00 | 0.882 | 0.596 |

The pooled test set is 77% Codex, so the pooled number is mostly a Codex number. The chain is 0.946 pooled, 0.959 Codex, 0.882 Codex without instant merges, and 0.649 +/- 0.031 for Codex on unseen submitters (section 6). Each step changes the cohort and the effort threshold, so this is a decomposition and not a controlled ablation. Without Codex the temporal AUC is about 0.75, in the same range as the per-agent submitter-disjoint results in section 6 (0.59 to 0.79). I have not checked whether the paper's own test set has a similar Codex share; v3 is 65% Codex overall. Source: `results/exp9.log`.

## What these results support

- A simplified model matches the paper's full-model AUC on the paper's own splits. The drop on unseen submitters is large for Codex (0.88 to 0.65), where ten submitters write 55% of PRs, and absent for Copilot (0.80 to 0.80), where they write 13% (section 6).
- Merge outcome is weakly predictable on unseen submitters: 0.58 for Codex, 0.64 for Devin, 0.66 for Cursor (small sample) and 0.73 for Copilot (section 6).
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

Requires Python 3.12 and a few GB of network transfer from the Hugging Face Hub. The extraction steps stream only small columns and take about an hour on a slow connection; they are resumable. I have not measured disk use exactly.

    make setup        # virtualenv and dependencies
    make data         # extract features, review counts and submitters (slow)
    make test         # unit tests, and a check that numbers in findings.md appear in the logs
    make experiments  # rerun every experiment into research/results_rerun/
    make compare      # compare the rerun logs with the committed ones in research/results/

If downloads time out, disabling IPv6 (`sudo sysctl -w net.ipv6.conf.all.disable_ipv6=1`) fixed it for me on WSL. Small numeric differences between a rerun and the committed logs can come from library versions; `make compare` reports the largest difference per log. The legacy scripts `pull_pr_data.py` and `train_baseline.py` belong to the original plan and are not part of this audit.

A fresh install from `research/requirements.txt` gave Python 3.12.3, pandas 3.1.2, scikit-learn 1.10.0, numpy 2.5.5, pyarrow 26.0.1 and huggingface_hub 2.7.0. The committed logs were produced earlier in a different environment whose exact versions I did not record, so small numeric differences in `make compare` are possible.
