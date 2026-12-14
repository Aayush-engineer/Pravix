# Contributing to Pravix

Thanks for your interest. Pravix is a single-author research audit of agent-authored pull request prediction. The first audit is written up in [`research/findings.md`](research/findings.md).

## Current status: code contributions are not open yet

There is no product code to extend. Further work (see the [Roadmap](README.md#roadmap)) depends on whether a creation-time signal survives better data, and I would rather settle that first than have contributors build on an open question.

## What helps most right now

- **Challenge the methodology.** Specific pushback is worth more than code: "this feature leaks the label", "that split still shares submitters", "your effort label is dominated by bots".
- **Report a reproduction attempt.** Run `make setup && make test` (minutes) or the full `make data && make experiments && make compare` (hours). Open an issue with what you ran, your Python and package versions, and the output of `make compare`.
- **Point out prior art.** If a paper or tool already does what an audit claim describes, please say so. I would rather learn it now. The related-work list in the findings was written from abstracts and excerpts, so corrections there are especially welcome.
- **Report incorrect numbers.** If a table in the findings does not match its log in `research/results/`, that is a bug. Open one with the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md).
- **Suggest research directions** with the [feature request template](.github/ISSUE_TEMPLATE/feature_request.md).

## Please do not include in issues

- Personal information about developers, or the names of individual submitters.
- PR titles, bodies or commit messages copied from the AIDev dataset. Each source repository keeps its own license.
- Access tokens of any kind.

## Running things locally

Requires Python 3.12. From the repository root:

    make setup   # virtualenv and dependencies
    make test    # unit tests and the check that findings numbers appear in the logs

The long reproduction path is described in the Reproduce section of `research/findings.md`.

## If code contributions open later

I will publish a full contribution guide at that point and update this file. Watch the repository if you want to know.

## Licensing of contributions

Pravix is licensed under [Apache-2.0](LICENSE). Anything you contribute will be licensed under the same terms, so please don't submit anything you don't have the right to license that way.

## Code of Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By participating, you agree to abide by its terms.

## Questions?

Open an issue with the `question` label, or see [`SECURITY.md`](SECURITY.md) if it is a security concern.
