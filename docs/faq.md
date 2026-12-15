# FAQ

## What is Pravix right now?

A research audit, not a tool. It asks whether published claims about predicting the outcome of agent-authored pull requests from cheap structural features hold up under careful evaluation, using the public AIDev dataset. The results, with their limits, are in [`research/findings.md`](../research/findings.md). No CLI, GitHub Action or hosted service exists.

## What did it find?

- A simplified model reproduces the full-model AUC of the MSR '26 Circuit Breaker paper on the paper's own temporal split (0.946 against 0.957), but not its size-only baseline.
- The pooled temporal AUC is mostly a Codex result. Without Codex it is 0.75, and Codex alone falls from 0.96 to 0.88 once instant merges are removed and to 0.65 on unseen submitters. For Copilot there is no such drop.
- Merge outcome is weakly predictable on unseen submitters, from 0.58 (Codex) to 0.73 (Copilot).
- "High review effort" is largely bot messages. For three of the five agents, a third or more of high-effort PRs have no human message.

## What can't I conclude from it?

- That any feature is known at PR creation time. Size and text features are final-state proxies.
- Anything about ordinary repositories. AIDev's curated subset is limited to repositories with 100 or more stars.
- Anything about ghosting, which has not been tested, or about existing triage tools, which have not been benchmarked.
- That submitter identities are exact. For Copilot, Devin and Cursor they are inferred from assignees and co-author trailers.
- That the papers cited are wrong. Their features and labels differ from mine, and I read only abstracts and excerpts.

## Should I use a model like this to triage pull requests?

Not on this evidence. On unseen submitters the signal is modest at best, and "high effort" measures engagement, not value. If you want a triage score, test it on your own repository's history against a baseline that only knows who submitted and where, and hold out whole submitters when you evaluate it.

## Why not just use PR-Agent, CodeRabbit or the heuristic "slop" scorers?

They do different jobs. LLM reviewers read the diff and comment on quality, and heuristic scorers apply hand-set rules. This audit does not compare against them, and I have not benchmarked any of them (see the [Roadmap](../README.md#roadmap)). I do not claim a better alternative.

## Does it replace human code review? Would it close pull requests automatically?

No. Nothing here is built to close, block or reject anything, and advisory-only is a design rule of the project.

## Why no LLM?

I did not test one. The problems the audit found are about label definitions and evaluation splits, and a stronger model would not fix either.

## Is my repository's data sent anywhere?

No. Nothing runs against your repository. The scripts read the public AIDev dataset from Hugging Face. A free Hugging Face token only speeds downloads, and no GitHub token is needed for the audit.

## Does the project identify individual developers?

No. Submitters are stored only as integer codes in order of first appearance, with no names, logins or emails, and only aggregate results appear in the repository. Please don't name individual developers in issues.

## How do I check the numbers?

Run `make setup && make test` to run the unit tests and confirm that every number in the findings appears in a results log. Run `make data && make experiments && make compare` for the full reproduction, which takes hours. That check is weak: it shows a number exists in a log, not that it is the right one, so read the tables against the logs in `research/results/` if it matters to you. Small numeric differences can come from library versions. If you cannot reproduce a number, please open an issue.

## Is this affiliated with GitHub, Anthropic, OpenAI or any coding-agent vendor?

No. Pravix is an independent project. Tools and companies named here are mentioned only to describe the ecosystem, not as an endorsement or partnership.

## Can I contribute?

Not code yet, but feedback is welcome and useful. See [CONTRIBUTING.md](../CONTRIBUTING.md).
