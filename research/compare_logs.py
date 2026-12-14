"""Compare freshly generated logs (research/results_rerun) with the committed ones (research/results)."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NUM = re.compile(r"-?\d+\.\d+")


def clean(path):
    out, skip_next = [], False
    for line in path.read_text().splitlines():
        line = line.rstrip()
        if skip_next:
            skip_next = False
            if line.startswith(" "):
                continue
        if line.startswith("Warning"):
            continue
        if "Warning:" in line:
            skip_next = True
            continue
        if line.strip():
            out.append(line)
    return "\n".join(out)


def main():
    status = 0
    for new in sorted((HERE / "results_rerun").glob("*.log")):
        old = HERE / "results" / new.name
        if not old.exists():
            print(f"no committed baseline  {new.name}")
            continue
        a, b = clean(old), clean(new)
        if a == b:
            print(f"identical              {new.name}")
            continue
        fa, fb = NUM.findall(a), NUM.findall(b)
        if len(fa) == len(fb) and NUM.sub("#", a) == NUM.sub("#", b):
            diff = max(abs(float(x) - float(y)) for x, y in zip(fa, fb))
            print(f"numbers differ (max {diff:.4f})  {new.name}")
            status |= diff > 0.01
        else:
            print(f"STRUCTURE DIFFERS      {new.name}")
            status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
