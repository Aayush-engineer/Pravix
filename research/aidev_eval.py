"""Evaluation helpers with no network or dataset dependencies (unit-tested in research/tests)."""

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score


def past_stats(created_s, closed_s, outcome, groups):
    """For each PR: (count, sum of outcome) over PRs of the same group that had CLOSED before it was created.

    A PR closing exactly when another opens is not counted, and a PR never counts itself.
    """
    created_s = np.asarray(created_s, dtype=float)
    closed_s = np.asarray(closed_s, dtype=float)
    outcome = np.asarray(outcome, dtype=float)
    n_out, s_out = np.zeros(len(created_s)), np.zeros(len(created_s))
    for idx in pd.DataFrame({"g": np.asarray(groups)}).groupby("g").indices.values():
        order = np.argsort(closed_s[idx])
        cum = np.concatenate([[0.0], np.cumsum(outcome[idx][order])])
        pos = np.searchsorted(closed_s[idx][order], created_s[idx], side="left")
        n_out[idx], s_out[idx] = pos, cum[pos]
    return n_out, s_out


def smoothed_rate(n, s, prior, w):
    """Rate shrunk toward a prior; equals the prior when there is no history."""
    return (s + prior * w) / (n + w)


def within_repo_ci(te, score, min_n=20, min_each=5, boot=1000, seed=0):
    """Mean per-repo AUC with a bootstrap 95% CI over repos. Skips small or one-sided repos."""
    t = te.assign(score=score)
    vals = []
    for _, g in t.groupby("repo_id"):
        k = int(g["merged"].sum())
        if len(g) >= min_n and k >= min_each and len(g) - k >= min_each:
            vals.append(roc_auc_score(g["merged"], g["score"]))
    if not vals:
        return np.nan, np.nan, np.nan, 0
    v = np.array(vals)
    rng = np.random.default_rng(seed)
    means = [v[rng.integers(0, len(v), len(v))].mean() for _ in range(boot)]
    return v.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5), len(v)
