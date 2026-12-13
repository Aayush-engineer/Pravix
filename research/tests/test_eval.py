import numpy as np
import pandas as pd
import pytest

from aidev_eval import past_stats, smoothed_rate, within_repo_ci


def test_pr_only_sees_prs_that_closed_before_it_opened():
    # PR0 open 0-10 merged; PR1 open 5-20 not merged; PR2 open 15-30 not merged.
    n, s = past_stats([0, 5, 15], [10, 20, 30], [1, 0, 0], ["a", "a", "a"])
    assert n.tolist() == [
        0,
        0,
        1,
    ]  # PR2 sees PR0 only: PR1 closes at 20, after PR2 opens at 15
    assert s.tolist() == [0, 0, 1]


def test_pr_closing_exactly_when_another_opens_is_not_counted():
    n, _ = past_stats([0, 10], [10, 20], [1, 1], ["a", "a"])
    assert n.tolist() == [0, 0]


def test_groups_are_independent():
    n, s = past_stats([0, 20, 20], [10, 30, 30], [1, 0, 1], ["a", "a", "b"])
    assert n.tolist() == [0, 1, 0]
    assert s.tolist() == [0, 1, 0]


def test_row_order_does_not_matter():
    created, closed, outcome = (
        np.array([15, 0, 5]),
        np.array([30, 10, 20]),
        np.array([0, 1, 0]),
    )
    n, s = past_stats(created, closed, outcome, ["a"] * 3)
    assert n.tolist() == [
        1,
        0,
        0,
    ]  # only the PR created at 15 has anything closed before it
    assert s.tolist() == [1, 0, 0]


def test_smoothed_rate_falls_back_to_the_prior_without_history():
    assert smoothed_rate(0, 0, prior=0.7, w=2.0) == pytest.approx(0.7)
    assert smoothed_rate(10, 10, prior=0.5, w=2.0) == pytest.approx(11 / 12)


def _frame():
    return pd.DataFrame(
        [(repo, i % 2) for repo in range(5) for i in range(30)],
        columns=["repo_id", "merged"],
    )


def test_within_repo_auc_perfect_and_inverted_scores():
    df = _frame()
    y = df["merged"].to_numpy(dtype=float)
    mean, _, _, n = within_repo_ci(df, y, boot=50)
    assert n == 5 and mean == pytest.approx(1.0)
    mean_inv, _, _, _ = within_repo_ci(df, -y, boot=50)
    assert mean_inv == pytest.approx(0.0)


def test_within_repo_auc_skips_small_and_one_sided_repos():
    df = _frame()
    one_sided = pd.DataFrame({"repo_id": [99] * 40, "merged": [1] * 40})
    tiny = pd.DataFrame({"repo_id": [100] * 6, "merged": [0, 1] * 3})
    both = pd.concat([df, one_sided, tiny], ignore_index=True)
    _, _, _, n = within_repo_ci(both, np.arange(len(both), dtype=float), boot=50)
    assert n == 5
