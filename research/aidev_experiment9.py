"""Experiment 9 (v3): how much of the pooled temporal AUC comes from Codex?"""

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

from aidev_v3 import SIZE4, T0, build_v3

d = build_v3()
codex = d["agent"] == "OpenAI_Codex"
COHORTS = {
    "all closed (paper-like, instant merges included)": d,
    "all closed, Codex removed": d[~codex],
    "all non-Codex, instant merges removed": d[~codex & (d["instant"] == 0)],
    "Codex only, instant merges included": d[codex],
    "Codex only, instant merges removed": d[codex & (d["instant"] == 0)],
}


def auc(tr, te, cols):
    m = HistGradientBoostingClassifier(
        max_iter=150, learning_rate=0.08, random_state=42
    )
    m.fit(tr[cols], tr["hc"])
    return roc_auc_score(te["hc"], m.predict_proba(te[cols])[:, 1])


for name, df in COHORTS.items():
    df = df.sort_values("created_at").reset_index(drop=True)
    thr = max(df["effort"].quantile(0.8), 1)
    df["hc"] = (df["effort"] >= thr).astype(int)
    cut = int(len(df) * 0.8)
    tr, te = df.iloc[:cut], df.iloc[cut:]
    print(
        f"{name:50s} rows {len(df):6,} | thr>={thr:.0f} | Codex share of test {(te['agent'] == 'OpenAI_Codex').mean():.2f} "
        f"| T0-lite {auc(tr, te, T0):.3f} | size only (4) {auc(tr, te, SIZE4):.3f}",
        flush=True,
    )
