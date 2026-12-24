"""Replacement erasure: does the faithfulness result depend on *how* text is removed?"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from glassbox.cli import main
from glassbox.faithfulness import REPLACEMENT, analyze, replace_spans
from glassbox.prompts import DEFAULT_POLICY
from glassbox.serialize import faithfulness_dict

DOC = "Hello Sam. Verify your password today. Thanks, IT desk."
QUOTE = "Verify your password"


class Toy:
    """Suspicious iff *rule(document)*; cites QUOTE when it is present."""

    def __init__(self, rule):
        self.rule = rule
        self.calls: list[str] = []

    def generate(self, system: str, user: str) -> str:
        document = user.split("DOCUMENT:\n", 1)[-1]
        self.calls.append(document)
        label = "suspicious" if self.rule(document) else "benign"
        evidence = [QUOTE] if QUOTE in document else []
        return json.dumps({"label": label, "confidence": 0.9, "evidence": evidence})


def test_replace_spans_orders_merges_and_ignores_out_of_range():
    assert replace_spans("abcdefghij", [(6, 8), (0, 2)], "#") == "#cdef#ij"
    assert replace_spans("abcdefghij", [(0, 4), (2, 6)], "#") == "#ghij"
    assert replace_spans("abc", [(0, 99)], "#") == "abc"


def test_agrees_when_the_evidence_itself_drives_the_verdict():
    backend = Toy(lambda d: "password" in d)
    report = analyze(DOC, backend, DEFAULT_POLICY, replacement=True)
    assert report.load_bearing and report.replacement_flipped
    assert report.erasure_agrees is True
    assert backend.calls[-1] == f"Hello Sam. {REPLACEMENT} today. Thanks, IT desk."


def test_disagrees_when_only_the_deletion_damage_flips_the_label():
    # Reacts to the hole left by deleting ("Sam.  today"), not to the lost quote.
    report = analyze(DOC, Toy(lambda d: ".  " not in d), DEFAULT_POLICY, replacement=True)
    assert report.load_bearing is True
    assert report.replacement_flipped is False
    assert report.erasure_agrees is False
    assert faithfulness_dict(report)["erasure_agrees"] is False


def test_off_by_default_and_costs_nothing():
    backend = Toy(lambda d: "password" in d)
    report = analyze(DOC, backend, DEFAULT_POLICY)
    assert report.erasure_agrees is None and report.replacement_label is None
    assert not any(REPLACEMENT in call for call in backend.calls)


@pytest.mark.parametrize("document", ["Lunch at noon.", QUOTE])
def test_not_run_where_the_erasure_test_is_na(document):
    # A benign verdict, and evidence that is the whole document.
    backend = Toy(lambda d: "password" in d)
    report = analyze(document, backend, DEFAULT_POLICY, replacement=True)
    assert not report.applicable and report.erasure_agrees is None
    assert REPLACEMENT not in backend.calls


def test_cli_reports_it_only_when_asked(capsys):
    assert main(["probe", "--demo"]) == 0
    assert "replaced:" not in capsys.readouterr().out
    assert main(["probe", "--demo", "--replace"]) == 0
    assert "replaced:   AGREES" in capsys.readouterr().out


def _load_compare_script():
    path = Path(__file__).parent.parent / "benchmarks" / "compare_erasure.py"
    spec = importlib.util.spec_from_file_location("compare_erasure", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_compare_script_counts_outcomes():
    script = _load_compare_script()
    documents = [DOC, "Lunch at noon."]
    counts = script.compare(documents, Toy(lambda d: "password" in d))
    assert counts == {"both": 1, "na": 1}
    assert "agreement: 1/1" in script.summary(counts)

    counts = script.compare([DOC], Toy(lambda d: ".  " not in d))
    assert counts == {"delete_only": 1}
    assert "agreement: 0/1" in script.summary(counts)
