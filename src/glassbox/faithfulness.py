"""Counterfactual faithfulness: does the verdict actually depend on its evidence?

Phase 1 asked a weak question — *does the cited span exist?* A model can cite
real text and still be rationalizing: the quote is in the document, but the
decision wasn't made from it. Phase 2 asks the load-bearing question. Take a
grounded verdict, **remove** a cited span from the document, and re-decide. If
the label flips, that citation was doing real work. If the verdict survives
without any of its stated evidence, the explanation is post-hoc — faithful-looking,
but not faithful.

This is the erasure idea from rationale-faithfulness work (ERASER's
comprehensiveness), applied to a black-box model through its own API: we can't
see the weights, but we *can* see whether the output moves when the cited
evidence is taken away.

The mirror test is **sufficiency** (also from ERASER): show the model *only*
the cited evidence and re-decide. The same label means the quotes alone carry
the decision; a different one means the verdict leaned on text the model did
not cite. Sufficiency is reported next to the erasure test but is not part of
``faithful`` or ``trustworthy``: it costs one more call, and a model can be
right for reasons a short quote cannot hold on its own.

Deleting text has a known weakness: it can leave a broken sentence, and a label
that flips may be reacting to the damage rather than to the missing evidence.
The optional **replacement** check erases the same spans by putting a neutral
marker in their place. When both ways of erasing agree, the result does not
hinge on how the evidence was taken away. Also informational, off by default.
"""

from __future__ import annotations

from dataclasses import dataclass

from .backends import Backend
from .prompts import DEFAULT_POLICY
from .schema import Citation, Policy, Verdict
from .triage import triage


def ablate(document: str, spans: list[tuple[int, int]]) -> str:
    """Return *document* with each ``(start, end)`` span removed.

    Spans are deleted from right to left so earlier offsets stay valid while
    later ones are cut. Overlapping or out-of-order spans are handled by sorting.
    """
    result = document
    for start, end in sorted(spans, reverse=True):
        if 0 <= start <= end <= len(result):
            result = result[:start] + result[end:]
    return result


REPLACEMENT = "[text omitted]"


def replace_spans(document: str, spans: list[tuple[int, int]], marker: str = REPLACEMENT) -> str:
    """Return *document* with each ``(start, end)`` span swapped for *marker*.

    Overlapping or touching spans become one marker, and out-of-range spans are
    ignored, as in :func:`keep_only`.
    """
    result = document
    for start, end in reversed(_merge(document, spans)):
        result = result[:start] + marker + result[end:]
    return result


EVIDENCE_GAP = " ... "


def _merge(document: str, spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Valid spans in document order, with overlapping or touching ones joined."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(s for s in spans if 0 <= s[0] <= s[1] <= len(document)):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def keep_only(document: str, spans: list[tuple[int, int]]) -> str:
    """Return just the ``(start, end)`` spans of *document*, in order.

    Overlapping spans are merged; separate ones are joined with
    :data:`EVIDENCE_GAP` so the model can see that text was left out.
    """
    return EVIDENCE_GAP.join(document[start:end] for start, end in _merge(document, spans))


@dataclass(frozen=True)
class CitationProbe:
    """What happened to the verdict when one cited span was erased."""

    citation: Citation
    new_label: str
    new_confidence: float
    flipped: bool  # did removing this span change the label?

    @property
    def load_bearing(self) -> bool:
        """True when erasing this evidence changed the decision — it mattered."""
        return self.flipped


@dataclass(frozen=True)
class FaithfulnessReport:
    """A verdict plus the counterfactual evidence it survived (or didn't)."""

    verdict: Verdict
    probes: list[CitationProbe]
    comprehensive_label: str  # label after ALL cited evidence is erased at once
    comprehensive_flipped: bool
    # Why the erasure test says nothing about this verdict, or None when it does.
    not_applicable: str | None = None
    # Sufficiency: the label given the cited evidence alone, and whether it is
    # the original label. None when the test did not run (the erasure test was
    # N/A, or nothing grounded was cited).
    sufficiency_label: str | None = None
    sufficient: bool | None = None
    # The label when all cited evidence is replaced by a neutral marker instead of
    # deleted. None when the check was not asked for or did not apply.
    replacement_label: str | None = None

    @property
    def replacement_flipped(self) -> bool | None:
        """Did replacing (not deleting) all cited evidence change the label?"""
        if self.replacement_label is None:
            return None
        return self.replacement_label != self.verdict.label

    @property
    def erasure_agrees(self) -> bool | None:
        """Do deletion and replacement give the same answer about faithfulness?

        False means the ``faithful`` result hinges on how the evidence was
        removed, so treat it as unsettled.
        """
        if self.replacement_flipped is None:
            return None
        return self.replacement_flipped == self.comprehensive_flipped

    @property
    def testable(self) -> bool:
        """True when there was grounded evidence to erase in the first place."""
        return bool(self.probes)

    @property
    def applicable(self) -> bool:
        """True when erasing the evidence is a meaningful test of this verdict.

        It is not for a *default-label* verdict ("benign": nothing here is a
        signal) -- such a decision rests on an absence, so no erasure should flip
        it and failing the test would be an artifact. Nor is it when erasing the
        evidence leaves no document at all: what a model says about an empty
        input tells you nothing about why it decided the real one.
        """
        return self.not_applicable is None

    @property
    def necessary(self) -> list[Citation]:
        """Citations whose individual removal flips the verdict — real drivers."""
        return [p.citation for p in self.probes if p.flipped]

    @property
    def decorative(self) -> list[Citation]:
        """Grounded citations the verdict does not actually need — cited anyway."""
        return [p.citation for p in self.probes if not p.flipped]

    @property
    def load_bearing(self) -> bool:
        """The headline: does the decision collapse once its evidence is gone?

        True means the model's stated evidence genuinely drives the verdict.
        False means the verdict stands without any of what it cited — the
        explanation is decoration, not reason.
        """
        return self.comprehensive_flipped


def analyze(
    document: str,
    backend: Backend,
    policy: Policy = DEFAULT_POLICY,
    verdict: Verdict | None = None,
    sufficiency: bool = True,
    replacement: bool = False,
) -> FaithfulnessReport:
    """Probe the counterfactual faithfulness of a verdict on *document*.

    Re-runs *backend* once per grounded citation (erasing that span) plus once
    with every grounded span erased together. Only verified citations are tested
    — you cannot erase evidence that was never in the document. Pass a precomputed
    *verdict* to avoid an extra model call.

    With ``sufficiency=True`` (the default) and an applicable test, one more call
    shows the model only the cited evidence; see :attr:`FaithfulnessReport.sufficient`.
    With ``replacement=True``, another one replaces all cited evidence with
    :data:`REPLACEMENT` instead of deleting it; see
    :attr:`FaithfulnessReport.erasure_agrees`.
    """
    if verdict is None:
        verdict = triage(document, backend, policy)

    verified = [c for c in verdict.citations if c.verified]

    default = policy.default_label
    if default is not None and verdict.label.lower() == default.lower():
        # Nothing to test, so spend no model calls on it.
        return FaithfulnessReport(
            verdict=verdict,
            probes=[],
            comprehensive_label=verdict.label,
            comprehensive_flipped=False,
            not_applicable=(
                f"a '{verdict.label}' verdict says nothing in the document is a signal, "
                "so there is no evidence whose removal should change it"
            ),
        )

    # Erasing different citations can leave the same text (duplicate or nested
    # quotes), and with one citation "erase it" and "erase all" are the same
    # document. Ask the model once per distinct text: at temperature 0 the
    # answer is the same, and on slow hardware each call costs seconds.
    seen: dict[str, Verdict] = {}

    def decide(text: str) -> Verdict:
        if text not in seen:
            seen[text] = triage(text, backend, policy)
        return seen[text]

    probes: list[CitationProbe] = []
    for citation in verified:
        ablated = ablate(document, [(citation.start, citation.end)])
        after = decide(ablated)
        probes.append(
            CitationProbe(
                citation=citation,
                new_label=after.label,
                new_confidence=after.confidence,
                flipped=after.label != verdict.label,
            )
        )

    not_applicable = None
    if verified:
        ablated_all = ablate(document, [(c.start, c.end) for c in verified])
        if not _has_content(ablated_all):
            not_applicable = (
                "the cited evidence is the whole document; erasing it leaves nothing to decide on"
            )
        after_all = decide(ablated_all)
        comprehensive_label = after_all.label
        comprehensive_flipped = after_all.label != verdict.label
    else:
        comprehensive_label = verdict.label
        comprehensive_flipped = False

    sufficiency_label = None
    if sufficiency and verified and not_applicable is None:
        evidence_only = keep_only(document, [(c.start, c.end) for c in verified])
        sufficiency_label = decide(evidence_only).label

    replacement_label = None
    if replacement and verified and not_applicable is None:
        replaced = replace_spans(document, [(c.start, c.end) for c in verified])
        replacement_label = decide(replaced).label

    return FaithfulnessReport(
        verdict=verdict,
        probes=probes,
        comprehensive_label=comprehensive_label,
        comprehensive_flipped=comprehensive_flipped,
        not_applicable=not_applicable,
        sufficiency_label=sufficiency_label,
        sufficient=None if sufficiency_label is None else sufficiency_label == verdict.label,
        replacement_label=replacement_label,
    )


def _has_content(text: str) -> bool:
    """True if *text* still has a letter or digit once the evidence is gone."""
    return any(ch.isalnum() for ch in text)
