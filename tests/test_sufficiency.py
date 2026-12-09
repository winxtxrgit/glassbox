"""Sufficiency: does the cited evidence, shown alone, give the same label?

The erasure test asks whether the verdict *needs* its quotes; sufficiency asks
whether the quotes are *enough*. It is reported for information and kept out of
``faithful`` and ``trustworthy``.
"""

from __future__ import annotations

import json

from glassbox.audit import audit
from glassbox.batch import run_batch
from glassbox.faithfulness import EVIDENCE_GAP, analyze, keep_only
from glassbox.prompts import DEFAULT_POLICY
from glassbox.serialize import audit_dict, batch_dict

DOC = "Hello Sam. Verify your password at http://login.example today. Thanks, IT desk."


class Toy:
    """Suspicious iff both 'password' and 'http' appear; cites only *quote*."""

    def __init__(self, quote: list[str]):
        self.quote = quote
        self.calls: list[str] = []

    def generate(self, system: str, user: str) -> str:
        document = user.split("DOCUMENT:\n", 1)[-1]
        self.calls.append(document)
        if "password" in document and "http" in document:
            evidence = [q for q in self.quote if q in document]
            return json.dumps({"label": "suspicious", "confidence": 0.9, "evidence": evidence})
        return json.dumps({"label": "benign", "confidence": 0.6, "evidence": []})


def test_keep_only_orders_merges_and_marks_gaps():
    text = "abcdefghij"
    assert keep_only(text, [(6, 8), (0, 2)]) == "ab" + EVIDENCE_GAP + "gh"
    assert keep_only(text, [(0, 4), (2, 6)]) == "abcdef"  # overlap merged
    assert keep_only(text, [(3, 99)]) == ""  # out of range is ignored


def test_quotes_that_carry_the_decision_are_sufficient():
    backend = Toy(["Verify your password at http://login.example"])
    report = analyze(DOC, backend, DEFAULT_POLICY)
    assert report.sufficient is True and report.sufficiency_label == "suspicious"
    assert backend.calls[-1] == "Verify your password at http://login.example"


def test_a_verdict_that_leans_on_uncited_text_is_not_sufficient():
    # It cites only the password ask, but needs the link (uncited) to decide.
    backend = Toy(["Verify your password"])
    report = analyze(DOC, backend, DEFAULT_POLICY)
    assert report.sufficient is False and report.sufficiency_label == "benign"


def test_sufficiency_is_not_part_of_trust_and_is_reported():
    report = audit(DOC, Toy(["Verify your password"]), DEFAULT_POLICY)
    assert report.faithfulness.sufficient is False
    assert "sufficient" not in report.checks
    data = audit_dict(report)
    assert data["faithfulness"]["sufficient"] is False


def test_no_sufficiency_call_where_faithfulness_is_na():
    backend = Toy([])
    report = analyze("Lunch at noon.", backend, DEFAULT_POLICY)  # benign: N/A
    assert report.sufficient is None and backend.calls == ["Lunch at noon."]


def test_batch_counts_sufficiency_and_keeps_it_in_checkpoints(tmp_path):
    docs = [DOC, "Lunch at noon."]
    path = tmp_path / "ckpt.jsonl"
    first = run_batch(docs, Toy(["Verify your password"]), DEFAULT_POLICY, checkpoint=path)
    assert first.sufficiency == (0, 1)
    resumed = run_batch(docs, Toy(["Verify your password"]), DEFAULT_POLICY, checkpoint=path)
    assert resumed.sufficiency == (0, 1)
    assert batch_dict(resumed)["sufficiency"] == {"sufficient": 0, "tested": 1}
