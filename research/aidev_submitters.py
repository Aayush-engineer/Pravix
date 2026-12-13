"""Recover a pseudonymous human submitter id per AIDev v3 PR. Raw identities are never stored or printed."""

import hashlib
import os
import re
from pathlib import Path

import pandas as pd
from huggingface_hub import hf_hub_download

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/training/v3_submitters.parquet"
SALT_FILE = ROOT / "data/training/.salt"  # gitignored via data/training/*; never commit

TRAILER = re.compile(r"(?im)^co-authored-by:\s*(.*?)\s*<([^>]*)>")
GH_NOREPLY = re.compile(r"^(?:\d+\+)?([^@]+)@users\.noreply\.github\.com$", re.I)
BOT = re.compile(
    r"\bbot\b|\[bot\]|copilot|devin|claude|codex|cursor|anthropic|openai|github-actions|dependabot|renovate",
    re.I,
)


def get(name):
    return pd.read_parquet(
        hf_hub_download(
            "hao-li/AIDev", f"{name}.parquet", repo_type="dataset", revision="v3"
        )
    )


def key_from(name, email):
    name, email = name.strip(), email.strip().lower()
    if BOT.search(name) or BOT.search(email.split("@")[0]):
        return None
    m = GH_NOREPLY.match(email)
    if m:
        login = m.group(1).lower()
        return None if BOT.search(login) else "gh:" + login
    if not email or "noreply" in email:
        return "name:" + name.lower() if name else None
    return "mail:" + email


def salt():
    if SALT_FILE.exists():
        return SALT_FILE.read_text().strip()
    s = os.urandom(16).hex()
    SALT_FILE.write_text(s)
    return s


def top_key(series):
    return series.value_counts().index[0]


pr = get("pull_request")[["id", "agent", "user"]]
pc = get("pr_commits")[["pr_id", "message"]]
tl = get("pr_timeline")

rows = []
for pid, msg in zip(pc["pr_id"], pc["message"].fillna("")):
    for name, email in TRAILER.findall(msg):
        k = key_from(name, email)
        if k:
            rows.append((pid, k))
trailer = (
    pd.DataFrame(rows, columns=["pr_id", "key"]).groupby("pr_id")["key"].agg(top_key)
)

a = tl[tl["event"] == "assigned"][["pr_id", "assignee"]].dropna()
a = a[~a["assignee"].str.contains(BOT)]
assignee = ("gh:" + a["assignee"].str.lower()).groupby(a["pr_id"]).agg(top_key)

out = []
for pid, agent, user in zip(pr["id"], pr["agent"], pr["user"]):
    key, src = None, None
    if (
        agent in ("OpenAI_Codex", "Claude_Code")
        and isinstance(user, str)
        and not BOT.search(user)
    ):
        key, src = "gh:" + user.lower(), "pr_user"
    elif agent == "Copilot" and pid in assignee.index:
        key, src = assignee[pid], "assignee"
    if key is None and pid in trailer.index:
        key, src = trailer[pid], "trailer"
    out.append((pid, key, src))

s = salt()
res = pd.DataFrame(out, columns=["id", "key", "source"])
res["submitter"] = res["key"].map(
    lambda k: (
        hashlib.sha256((s + k).encode()).hexdigest()[:12]
        if isinstance(k, str)
        else None
    )
)
res[["id", "submitter", "source"]].to_parquet(OUT)

res["agent"] = pr["agent"].values
print(
    "coverage by agent (share of PRs with a submitter id), source mix, distinct submitters, top-10 share:"
)
for ag, g in res.groupby("agent"):
    h = g.dropna(subset=["submitter"])
    print(
        f"  {ag:13s} coverage {len(h) / len(g):.3f} | sources {h['source'].value_counts().to_dict()} "
        f"| submitters {h['submitter'].nunique():,} | top-10 share {h['submitter'].value_counts(normalize=True).head(10).sum():.2f}"
    )
multi = res.dropna(subset=["submitter"]).groupby("submitter")["agent"].nunique()
print(
    f"submitters appearing under more than one agent: {(multi > 1).sum():,} of {len(multi):,}"
)
print(f"saved {OUT.name} (hashed ids only)")
