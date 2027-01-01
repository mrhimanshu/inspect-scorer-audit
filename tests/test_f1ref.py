"""Checks on the f1() comparison: the reference metric, the corpus and the harness."""

from __future__ import annotations

import pytest

from scorer_audit.f1ref import CAUSES, F1Case, f1_cases, run_f1_cases, squad_f1, squad_max_f1


@pytest.mark.parametrize(
    "prediction, truth, expected",
    [
        ("the Denver Broncos.", "Denver Broncos", 1.0),
        ("Broncos", "Denver Broncos", 2 / 3),
        ("Broncos Broncos", "Denver Broncos", 0.5),
        ("3.0", "3", 0.0),  # the reference compares tokens, not values
        ("-5", "5", 1.0),  # and drops the minus sign as punctuation
        ("state-of-the-art", "state of the art", 0.0),
        ("A", "A", 0.0),  # normalises to nothing on both sides
        ("Paris", "Lyon", 0.0),
    ],
)
def test_reference_matches_squad_v11(prediction: str, truth: str, expected: float) -> None:
    assert squad_f1(prediction, truth) == pytest.approx(expected)


def test_reference_takes_best_target() -> None:
    assert squad_max_f1("Levi's Stadium", ["Santa Clara", "Levi's Stadium"]) == 1.0


def test_cases_are_well_formed() -> None:
    cases = f1_cases()
    assert len({c.id for c in cases}) == len(cases)
    assert {c.cause for c in cases} == set(CAUSES)
    # the corpus tests both directions: false full credit and missed full credit
    assert any(c.equivalent for c in cases) and any(not c.equivalent for c in cases)


def test_harness_scores_through_real_pipeline() -> None:
    cases = [
        F1Case("h.f1.full", "Denver Broncos", "Denver Broncos", True, "agree"),
        F1Case("h.f1.partial", "Broncos", "Denver Broncos", False, "agree"),
        F1Case("h.f1.multi", "Santa Clara", ["Lyon", "Santa Clara"], True, "agree"),
    ]
    full, partial, multi = run_f1_cases(cases)
    assert full.error is None and full.inspect == 1.0 and not full.diverges
    assert partial.inspect == pytest.approx(0.67) and partial.inspect_agrees
    assert multi.inspect == 1.0 and multi.reference == 1.0
