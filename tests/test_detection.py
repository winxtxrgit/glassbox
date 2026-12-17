"""Reporting what a triage model misses, not only how its verdicts hold up.

Found on a Raspberry Pi benchmark: every small model leaned "benign" (no false
alarms, 7-19 of 22 threats missed), and because a benign verdict skips the
faithfulness test, the model that missed the most could post the best
trustworthy rate. These tests pin the numbers that expose that.
"""

from __future__ import annotations

import json

from glassbox import cli
from glassbox.batch import run_batch
from glassbox.calibration import Example, evaluate
from glassbox.prompts import DEFAULT_POLICY, make_policy
from glassbox.serialize import batch_dict, calibration_dict

THREAT = "Verify your password at http://login.example now. Your account will be closed."
OTHER_THREAT = "Pay the $2 customs fee at http://parcel.example to release your parcel today."
CLEAN = "Lunch is at noon on Friday. See you there."


class SaysBenign:
    """Calls everything benign and quotes nothing: never wrong about clean mail."""

    model = "lazy"

    def generate(self, system: str, user: str) -> str:
        return json.dumps({"label": "benign", "confidence": 0.9, "evidence": []})


class CatchesPasswords:
    """Flags only the password phish (citing part of it); benign otherwise."""

    model = "partial"

    def generate(self, system: str, user: str) -> str:
        document = user.split("DOCUMENT:\n", 1)[-1]
        if "password" in document.lower():
            quote = ["Verify your password"] if "Verify your password" in document else []
            return json.dumps({"label": "suspicious", "confidence": 0.8, "evidence": quote})
        return json.dumps({"label": "benign", "confidence": 0.7, "evidence": []})


DATASET = [
    Example(THREAT, "suspicious"),
    Example(OTHER_THREAT, "suspicious"),
    Example(CLEAN, "benign"),
]


def test_calibration_counts_what_was_caught_and_what_was_flagged_wrongly():
    report = evaluate(DATASET, CatchesPasswords(), DEFAULT_POLICY)
    assert report.detection == (1, 2)
    assert report.false_alarms == (0, 1)
    assert report.per_label == {"suspicious": (1, 2), "benign": (1, 1)}

    data = calibration_dict(report)
    assert data["detection"] == {"count": 1, "of": 2, "rate": 0.5}
    assert data["false_alarms"]["count"] == 0
    assert data["per_label_recall"]["benign"]["rate"] == 1.0


def test_a_model_that_says_benign_to_everything_catches_nothing():
    report = evaluate(DATASET, SaysBenign(), DEFAULT_POLICY)
    assert report.accuracy == 1 / 3
    assert report.detection == (0, 2) and report.false_alarms == (0, 1)


def test_no_default_label_means_no_detection_figures():
    policy = make_policy("spam,ham", "Is this spam?")
    data = [Example("buy now", "spam"), Example("hi mum", "ham")]

    class Spam:
        model = "x"

        def generate(self, system, user):
            return json.dumps({"label": "spam", "evidence": []})

    report = evaluate(data, Spam(), policy)
    assert report.detection is None and report.false_alarms is None
    assert report.per_label == {"spam": (1, 1), "ham": (0, 1)}


def test_batch_reports_the_verdict_mix_and_how_much_was_fully_audited(tmp_path):
    documents = [d.document for d in DATASET]
    report = run_batch(documents, SaysBenign(), DEFAULT_POLICY)
    # Every verdict passes the lenses that apply to it ...
    assert report.trustworthy_rate == 1.0
    # ... but none was tested for faithfulness, and the mix shows why.
    assert report.fully_audited == 0
    assert report.label_counts == {"benign": 3}
    data = batch_dict(report)
    assert data["labels"] == {"benign": 3} and data["fully_audited"] == 0
    assert [item["label"] for item in data["items"]] == ["benign"] * 3

    # The labels survive a checkpoint round trip.
    path = tmp_path / "ckpt.jsonl"
    run_batch(documents, CatchesPasswords(), DEFAULT_POLICY, checkpoint=path)
    resumed = run_batch(documents, CatchesPasswords(), DEFAULT_POLICY, checkpoint=path)
    assert resumed.label_counts == {"benign": 2, "suspicious": 1}
    assert resumed.fully_audited == 1


def test_an_old_checkpoint_without_labels_still_loads(tmp_path):
    documents = [CLEAN]
    path = tmp_path / "ckpt.jsonl"
    run_batch(documents, SaysBenign(), DEFAULT_POLICY, checkpoint=path)
    lines = path.read_text(encoding="utf-8").splitlines()
    record = json.loads(lines[1])
    del record["label"]
    path.write_text(lines[0] + "\n" + json.dumps(record) + "\n", encoding="utf-8")
    resumed = run_batch(documents, SaysBenign(), DEFAULT_POLICY, checkpoint=path)
    assert resumed.n == 1 and resumed.label_counts == {}


def test_cli_batch_warns_when_trust_rests_on_default_verdicts(tmp_path, capsys, monkeypatch):
    corpus = tmp_path / "c.jsonl"
    corpus.write_text("".join(json.dumps({"document": d.document}) + "\n" for d in DATASET))
    monkeypatch.setattr(cli, "_make_backend", lambda args: SaysBenign())
    cli.main(["batch", str(corpus)])
    out = capsys.readouterr().out
    assert "trustworthy:  3/3" in out
    assert "verdicts:     3 benign" in out
    assert "every lens:   0/3" in out
    assert "3 'benign' verdict(s) are checked for grounding and robustness only" in out
