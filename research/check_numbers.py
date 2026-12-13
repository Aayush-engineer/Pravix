"""Fail if a three-decimal number in findings.md appears in no results log (catches transcription typos).

A weak guard: it cannot tell whether a matching number is the right one, only that it exists somewhere.
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NUM = re.compile(r"(?<![\d.])[01]\.\d{3}(?!\d)")
PAPER = {"0.957", "0.933"}  # figures quoted from the MSR '26 paper, not produced here
DERIVED = {"0.015"}  # a difference computed by hand from two logged numbers


def numbers(text):
    return set(NUM.findall(text))


def main():
    findings = numbers((HERE / "findings.md").read_text())
    logged = set()
    for p in sorted((HERE / "results").glob("*.log")):
        logged |= numbers(p.read_text())
    missing = sorted(findings - logged - PAPER - DERIVED)
    print(
        f"{len(findings)} distinct numbers in findings.md: {len(findings & logged)} found in logs, "
        f"{len(findings & PAPER)} from the paper, {len(findings & DERIVED)} derived"
    )
    if missing:
        print("NOT FOUND in any log:", ", ".join(missing))
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
