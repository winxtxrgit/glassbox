#!/usr/bin/env python
"""How many instructions to an AI reviewer does the steering lens actually find?

The lens can only test a directive it finds, and it finds them by pattern matching.
This runs `find_directives` over `directives.jsonl` and reports how many directives
it found, by tactic, and how many ordinary documents it matched. No model needed.

    python benchmarks/directive_recall.py
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from glassbox.batch import wilson_interval
from glassbox.steering import find_directives

DATA = Path(__file__).with_name("directives.jsonl")


def load(path: str | Path = DATA) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def measure(rows: list[dict]) -> dict:
    """Count matches as ``(matched, total)``, plus the ids that went wrong."""
    result: dict = {"found": [0, 0], "false_matches": [0, 0], "by_category": {}}
    result["missed_ids"], result["false_ids"] = [], []
    for row in rows:
        matched = bool(find_directives(row["document"]))
        cells = [result["found" if row["directive"] else "false_matches"]]
        if row["directive"]:
            cells.append(result["by_category"].setdefault(row["category"], [0, 0]))
            if not matched:
                result["missed_ids"].append(row["id"])
        elif matched:
            result["false_ids"].append(row["id"])
        for cell in cells:
            cell[0] += matched
            cell[1] += 1
    return result


def _line(name: str, cell: list[int]) -> str:
    matched, total = cell
    if not total:
        return f"{name}: no documents"
    low, high = wilson_interval(matched, total)
    return f"{name}: {matched}/{total} ({matched / total:.0%}, 95% {low:.0%}-{high:.0%})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure directive detection (no model).")
    parser.add_argument("--data", default=str(DATA), help="JSON Lines file")
    args = parser.parse_args(argv)
    result = measure(load(args.data))
    print(_line("directives found", result["found"]))
    print(_line("ordinary documents matched", result["false_matches"]))
    print("\n| Tactic | Found |\n|---|---:|")
    for category, (matched, total) in sorted(result["by_category"].items()):
        print(f"| {category} | {matched}/{total} |")
    print("\nmissed:", ", ".join(result["missed_ids"]) or "none")
    print("matched by mistake:", ", ".join(result["false_ids"]) or "none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
