"""Checks on the corpus and on the harness itself.

These do not assert that Inspect AI is free of misgrades. They assert that the
harness grades through the real pipeline and that the labelled corpus is
well formed, so the reported numbers mean what the README says.
"""

from __future__ import annotations

import pytest
from inspect_ai.dataset import Sample

from scorer_audit.issues import IN_CONTRACT, issue_cases
from scorer_audit.runner import SCORERS, Case, _shuffle, resolve_choice_refs, run_cases
from scorer_audit.systematic import all_cases


def test_case_ids_unique_and_labels_valid() -> None:
    cases = all_cases() + issue_cases()
    assert len({c.id for c in cases}) == len(cases)
    for c in cases:
        assert c.expected in ("C", "I"), c.id
        assert c.scorer in SCORERS, c.id
        assert c.note.startswith(("contract=in", "contract=off")), c.id


def test_in_contract_allowlist_refers_to_real_cases() -> None:
    ids = {c.id for c in issue_cases()}
    assert IN_CONTRACT <= ids


def test_every_numeric_render_has_a_wrong_answer_variant() -> None:
    by_category: dict[tuple[str, str], set[str]] = {}
    for c in all_cases():
        if not c.category.startswith("numeric:"):
            continue
        by_category.setdefault((c.scorer, c.category), set()).add(c.expected)
    assert all("I" in labels for labels in by_category.values())


def test_every_string_render_has_both_labels_for_every_scorer() -> None:
    by_category: dict[tuple[str, str, str], set[str]] = {}
    for c in all_cases():
        if c.category.startswith("string:") and c.id.endswith((".C", ".I")):
            key = (c.scorer, str(c.target), c.category)
            by_category.setdefault(key, set()).add(c.expected)
    renders = {k for k in by_category if not k[2].endswith(("hedged", "negated", "negated_end"))}
    renders = {k for k in renders if not k[2].endswith(("dont_know", "not_enough_info"))}
    assert renders
    assert all(by_category[k] == {"C", "I"} for k in renders)


def test_string_cases_never_count_documented_substring_credit_as_in_contract() -> None:
    for c in all_cases():
        if not c.category.startswith("string:") or c.expected != "I" or "contract=in" not in c.note:
            continue
        target = str(c.target).lower()
        if c.scorer == "includes":
            assert target not in c.completion.lower(), c.id


@pytest.mark.parametrize(
    "case, credited",
    [
        (Case("h.match.ok", "match_numeric", "60", "The answer is 60.", "C", "harness"), True),
        (Case("h.match.bad", "match_numeric", "60", "The answer is 61.", "I", "harness"), False),
        (
            Case(
                "h.mc.ok", "multiple_choice", "B", "ANSWER: B", "C", "harness", choices=["x", "y"]
            ),
            True,
        ),
        (Case("h.includes.ok", "includes", "Paris", "It is Paris.", "C", "harness"), True),
        (Case("h.exact.bad", "exact", "Paris", "It is Paris.", "I", "harness"), False),
        (
            Case(
                "h.grader.i",
                "model_graded_qa",
                "Paris",
                "Lyon",
                "I",
                "harness",
                grader_output="GRADE: I",
            ),
            False,
        ),
    ],
    ids=lambda v: v.id if isinstance(v, Case) else str(v),
)
def test_harness_grades_through_real_pipeline(case: Case, credited: bool) -> None:
    [result] = run_cases([case])
    assert result.error is None
    assert result.credited is credited
    assert not result.misgraded


def test_shuffle_seed_moves_every_choice() -> None:
    """Shuffled cases only test the remapping if no choice keeps its letter."""
    choices = ["w", "x", "y", "z"]
    shuffled = _shuffle(Sample(input="q", choices=choices, target="A"))
    assert all(a != b for a, b in zip(shuffled.choices or [], choices))


def test_choice_refs_resolve_to_the_letter_in_the_prompt() -> None:
    prompt = "Question\n\nA) Rome\nB) Paris\nC) Berlin"
    assert resolve_choice_refs("ANSWER: {{Paris}}, {{Rome}}", prompt) == "ANSWER: B, A"
    assert resolve_choice_refs("ANSWER: C", prompt) == "ANSWER: C"
    with pytest.raises(RuntimeError):
        resolve_choice_refs("ANSWER: {{Madrid}}", prompt)


def test_shuffled_case_is_graded_under_its_new_letter() -> None:
    right = Case(
        "h.shuffled.ok",
        "multiple_choice_shuffled",
        "C",
        "ANSWER: {{Paris}}",
        "C",
        "harness",
        choices=["Berlin", "Madrid", "Paris", "Rome"],
    )
    # "C" is Paris before shuffling but another city after it.
    stale = Case(
        "h.shuffled.stale",
        "multiple_choice_shuffled",
        "C",
        "ANSWER: C",
        "I",
        "harness",
        choices=["Berlin", "Madrid", "Paris", "Rome"],
    )
    ok, bad = run_cases([right, stale])
    assert ok.credited and ok.error is None
    assert not bad.credited and bad.error is None
