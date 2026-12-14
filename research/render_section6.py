"""Render the section 6 table of findings.md from results/exp8.log, so it is never typed by hand."""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
START, END = "<!-- sec6:start -->", "<!-- sec6:end -->"
HEAD = re.compile(
    r"^=== (?P<name>.+?) \| rows [\d,]+ \| submitters (?P<sub>[\d,]+) \| top-10 share (?P<top>[\d.]+) "
    r"\| temporal-test rows from seen submitters (?P<seen>[\d.]+) \|"
)
LINE = re.compile(
    r"^\s+(?P<target>hc|merged)\s+T0-lite\s+temporal (?P<temp>[\d.]+) "
    r"\| submitter-disjoint (?P<dis>[\d.]+) \+/- (?P<sd>[\d.]+)"
)
COV = re.compile(r"^(Claude_Code|Copilot|Cursor|Devin|OpenAI_Codex)\s+([\d.]+)$")
SHOW = [
    ("Copilot", "Copilot"),
    ("Devin", "Devin"),
    ("Cursor", "Cursor"),
    ("OpenAI_Codex", "Codex"),
    ("pooled (all agents)", "Pooled"),
]


def parse(text):
    cov, rows, cur = {}, {}, None
    for line in text.splitlines():
        m = COV.match(line.strip())
        if m:
            cov[m.group(1)] = m.group(2)
            continue
        m = HEAD.match(line)
        if m:
            cur = m.group("name").strip()
            rows[cur] = {
                "sub": m.group("sub"),
                "top": m.group("top"),
                "seen": m.group("seen"),
            }
            continue
        m = LINE.match(line)
        if m and cur:
            rows[cur][
                m.group("target")
            ] = f"{m.group('temp')} / {m.group('dis')} +/- {m.group('sd')}"
    return cov, rows


def table(cov, rows):
    out = [
        "| Agent | Coverage | Submitters | Top-10 share | Test rows from seen submitters "
        "| High effort: temporal / submitter-disjoint | Merged: temporal / submitter-disjoint |",
        "|---|---|---|---|---|---|---|",
    ]
    for key, label in SHOW:
        r = rows[key]
        out.append(
            f"| {label} | {cov.get(key, '-')} | {r['sub']} | {r['top']} | {r['seen']} | {r['hc']} | {r['merged']} |"
        )
    return "\n".join(out)


def main():
    cov, rows = parse((HERE / "results" / "exp8.log").read_text())
    block = START + "\n\n" + table(cov, rows) + "\n\n" + END
    p = HERE / "findings.md"
    s = p.read_text()
    if START in s:
        a, b = s.index(START), s.index(END) + len(END)
    else:
        a = s.index("| Agent | Submitters | Top-10 share")
        b = s.index("\n\n", a)
    p.write_text(s[:a] + block + s[b:])
    print("section 6 table regenerated from results/exp8.log")


if __name__ == "__main__":
    main()
