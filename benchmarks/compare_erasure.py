#!/usr/bin/env python
"""Does the faithfulness result depend on how the evidence is erased?

For every document where the erasure test applies, erase the cited evidence twice
(delete it, then replace it with a neutral marker) and count how often both ways
agree. Many disagreements would mean `faithful` partly measures broken sentences.

    python benchmarks/compare_erasure.py --model qwen2.5:3b --corpus benchmarks/corpus.jsonl
"""

from __future__ import annotations

import argparse
import os
from collections import Counter

from glassbox.backends import DEFAULT_HOST, DEFAULT_TIMEOUT, Backend, BackendError, OllamaBackend
from glassbox.batch import load_documents, wilson_interval
from glassbox.faithfulness import analyze
from glassbox.triage import TriageError


def compare(documents: list[str], backend: Backend, max_consecutive_errors: int = 3) -> Counter:
    """Count outcomes: both, delete_only, replace_only, neither, na, error."""
    counts: Counter = Counter()
    consecutive = 0
    for index, document in enumerate(documents, 1):
        try:
            report = analyze(document, backend, sufficiency=False, replacement=True)
            consecutive = 0
        except TriageError:
            outcome = "error"
            consecutive = 0
        except BackendError:
            consecutive += 1
            if consecutive >= max_consecutive_errors:
                raise  # the server is gone, not slow
            outcome = "error"
        else:
            if report.erasure_agrees is None:
                outcome = "na"
            elif report.erasure_agrees:
                outcome = "both" if report.comprehensive_flipped else "neither"
            else:
                outcome = "delete_only" if report.comprehensive_flipped else "replace_only"
        counts[outcome] += 1
        print(f"  [{index}/{len(documents)}] {outcome}", flush=True)
    return counts


def summary(counts: Counter) -> str:
    agree = counts["both"] + counts["neither"]
    tested = agree + counts["delete_only"] + counts["replace_only"]
    lines = [
        "| Label flips when evidence is... | Verdicts |",
        "|---|---:|",
        f"| deleted and replaced | {counts['both']} |",
        f"| deleted only | {counts['delete_only']} |",
        f"| replaced only | {counts['replace_only']} |",
        f"| neither | {counts['neither']} |",
        "",
    ]
    if tested:
        low, high = wilson_interval(agree, tested)
        rate = f"{agree / tested:.0%}, 95% {low:.0%}-{high:.0%}"
        lines.append(f"agreement: {agree}/{tested} ({rate})")
    else:
        lines.append("agreement: no verdict could be tested")
    lines.append(f"not tested: {counts['na']} n/a, {counts['error']} errors")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare deleting and replacing evidence.")
    parser.add_argument("--model", required=True, help="Ollama model tag")
    parser.add_argument("--corpus", default="benchmarks/corpus.jsonl", help="JSON Lines corpus")
    parser.add_argument("--host", default=os.environ.get("GLASSBOX_HOST") or DEFAULT_HOST)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    args = parser.parse_args(argv)
    backend = OllamaBackend(model=args.model, host=args.host, timeout=args.timeout)
    print()
    print(summary(compare(load_documents(args.corpus), backend)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
