# Pravix

**An open, reproducible audit of whether agent-authored pull request outcomes can be predicted from cheap structural signals, and whether published numbers survive on submitters a model has never seen.**

![License](https://img.shields.io/badge/license-Apache--2.0-blue)
![Status](https://img.shields.io/badge/status-Phase%200%20audit%20done-orange)
![Contributions](https://img.shields.io/badge/contributions-not%20yet%20open-lightgrey)

> **Status: research.** No tool, CLI or GitHub Action exists. The first audit is written up in [`research/findings.md`](research/findings.md).

## Why this exists

AI coding agents open a lot of pull requests, and maintainers need ways to decide which ones deserve their time. GitHub has added controls for limiting incoming pull requests. Several free triage tools score PRs with hand-set heuristics. As far as I could tell from their public descriptions, none publishes accuracy against real outcomes. I have not benchmarked them yet.

Recent papers report high accuracy at predicting review effort from structural features. Pravix asks a narrower question: how much of that accuracy survives when the evaluation holds out whole submitters, and what do the labels actually measure?

## What I have found so far

On the AIDev dataset (the version used by the MSR '26 Circuit Breaker paper, plus the 2026 release), with the limits listed in the findings file:

- A simplified model matches the paper's full-model AUC on its own splits (0.95 temporal, 0.83 repo-disjoint) The drop on unseen submitters is large for Codex (0.88 to 0.65), where ten submitters write 55% of PRs, and absent for Copilot (0.80 to 0.80), where they write 13%.
- I could not reproduce the paper's size-only baseline of 0.93. I get 0.56 to 0.65.
- The pooled temporal AUC (0.95) is mostly a Codex result. Without Codex it is 0.75, and Codex alone falls from 0.96 to 0.88 without instant merges and to 0.65 on unseen submitters. This is a decomposition, not a controlled ablation.
- Merge outcome is weakly predictable on unseen submitters: about 0.58 to 0.66 for Codex, Devin and Cursor, and 0.73 for Copilot.
- "High review effort" is mostly bot messages (about 50% to 70% depending on the agent), and for a third of high-effort PRs from Codex, Devin and Cursor there is no human message at all.

These are exploratory results from one person. Size and text features are final-state proxies, not true creation-time values.

## Data and credit

Built on the public AIDev dataset (CC BY 4.0; each source repository keeps its own license). Please cite the dataset papers (arXiv:2507.15003 and arXiv:2602.09185) and the MSR '26 Mining Challenge papers discussed in `research/findings.md`. This repository publishes aggregate results only, never PR text, commit messages or per-submitter data.

## Roadmap

- [x] **Phase 0, audit:** reproduce the published setup, test it on unseen submitters, write up what holds
- [ ] **Phase 1, better labels and identities:** human submitters for bot-authored agents, a ghosting label from timelines, true creation-time features
- [ ] **Phase 2, benchmark existing triage tools** against merge, ghosting and effort outcomes
- [ ] **Phase 3, a scorer, only if a creation-time signal survives:** calibrated, advisory, never auto-closing; CLI first, GitHub Action later

## Principles

- Reproducible claims only. Every number links to a script and a log.
- Report negative results. A model that fails on unseen submitters is a finding.
- Advisory, not punitive. Nothing here should close or reject a contributor's PR automatically.

## Repository

- `research/`: extraction and experiment scripts, and `research/results/` with their logs
- `Makefile`: `make setup`, `make data`, `make test`, `make experiments`, `make compare` (see the Reproduce section of the findings)
- `research/findings.md`: results, limits and what is not claimed
- `research/tests/` and `research/check_numbers.py`: unit tests for the leakage-safe history and evaluation helpers, and a check that every number in the findings appears in a results log
- `data/training/`: local data and caches, gitignored

## Contributing

Not open for code contributions yet. Methodology feedback, prior art and corrections are welcome. See [`CONTRIBUTING.md`](CONTRIBUTING.md). This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md); for security issues see [`SECURITY.md`](SECURITY.md).

## License

[Apache License 2.0](LICENSE).

*Pravix is an independent project. It is not affiliated with GitHub, Anthropic, OpenAI, or any coding agent vendor, and it builds on the public AIDev dataset and the MSR '26 Mining Challenge papers.*
