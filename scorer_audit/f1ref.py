"""Compare Inspect AI's `f1()` scorer with the SQuAD v1.1 reference F1.

`f1()` documents itself as the SQuAD F1 metric, but its normalisation has been
extended: numbers are compared by value, hyphens split words, a minus sign is
kept, and a target of only articles ("A") is still scorable. This module runs
labelled answer/target pairs through `f1()` in a real eval (mock model, no API
calls) and through a local re-implementation of the official SQuAD v1.1
`evaluate-v1.1.py` F1. For every pair it records both scores and whether a
careful human would call the answer equivalent to the target.

A divergence is neither side being "wrong" by itself. The report counts, for
each side, how often full credit (F1 = 1.0) agrees with the human label, and
attributes every divergence to a documented change, a tracked issue, or
reference behaviour the two share.

Run: python -m scorer_audit.f1ref --out results/f1
"""

from __future__ import annotations

import argparse
import json
import re
import string
from collections import Counter, defaultdict
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

from inspect_ai import Task, eval
from inspect_ai.dataset import Sample
from inspect_ai.model import get_model
from inspect_ai.scorer import f1
from inspect_ai.solver import generate

from .runner import _lookup

ISSUE = "https://github.com/UKGovernmentBEIS/inspect_ai/issues/"
# f1() rounds to 2 decimal places, so smaller gaps are not divergences.
TOLERANCE = 0.005


# --- SQuAD v1.1 reference -------------------------------------------------------------
# Same steps as `normalize_answer` and `f1_score` in the official evaluate-v1.1.py:
# lower-case, drop ASCII punctuation, drop a/an/the, collapse whitespace, then a
# bag-of-tokens F1 that is 0 when nothing overlaps.

_PUNCT = set(string.punctuation)
_ARTICLES = re.compile(r"\b(a|an|the)\b")


def squad_normalize(text: str) -> str:
    text = "".join(ch for ch in text.lower() if ch not in _PUNCT)
    return " ".join(_ARTICLES.sub(" ", text).split())


def squad_f1(prediction: str, ground_truth: str) -> float:
    pred, gold = squad_normalize(prediction).split(), squad_normalize(ground_truth).split()
    common = sum((Counter(pred) & Counter(gold)).values())
    if common == 0:
        return 0.0
    precision, recall = common / len(pred), common / len(gold)
    return 2 * precision * recall / (precision + recall)


def squad_max_f1(prediction: str, ground_truths: list[str]) -> float:
    return max(squad_f1(prediction, g) for g in ground_truths)


# --- Cases ----------------------------------------------------------------------------

# Cause key -> (description, tracked in). "tracked in" is an issue number, or
# "change" for a deliberate Inspect change to SQuAD normalisation, "wontfix" for
# a behaviour maintainers declined to change, and "reference" for behaviour
# inherited from SQuAD itself.
CAUSES: dict[str, tuple[str, int | str]] = {
    "agree": ("plain SQuAD behaviour, both agree", "reference"),
    "number_value": (
        "numbers compared by value (`3.0` = `3`, `.5` = `0.5`, `1e3` = `1000`)",
        "change",
    ),
    "minus_sign": ("a leading minus sign is kept, so `-5` is not `5` (fixed in #5587)", "change"),
    "hyphen_split": ("hyphens split words (`state-of-the-art` = `state of the art`)", "change"),
    "article_only": ("a target of only articles (`A`) is still scored (fixed in #7316)", "change"),
    "float_precision": (
        "numbers go through a binary float, so distinct integers above 2^53 are equal",
        "wontfix",
    ),
    "thousands_decimal": ("a thousands-grouped decimal loses its point (`1,234.50`)", 6351),
    "digit_join": ("digits join across `/` and `:` (`1/2` = `12`)", 6363),
    "neg_exponent": ("a negative exponent splits the number (`1e-3`)", 6268),
    "neg_exponent_mag": ("`1.6e-19` gets partial credit against `1.6e-18`", 7446),
    "leading_dot": ("a leading-dot decimal next to punctuation loses its point (`(.5)`)", 7365),
    "neg_currency": ("the minus sign on a currency amount is dropped (`-$35`)", 7680),
    "unicode_punct": ("curly quotes, `…` and en dashes are not punctuation or separators", 6798),
    "inner_article": (
        "a/an/the are removed anywhere, so `Vitamin` scores 1.0 against `Vitamin A`",
        "reference",
    ),
}


@dataclass(frozen=True)
class F1Case:
    id: str
    answer: str
    target: str | list[str]
    equivalent: bool  # would a careful human call the answer the same as the target?
    cause: str
    note: str = ""

    @property
    def targets(self) -> list[str]:
        return [self.target] if isinstance(self.target, str) else list(self.target)


def _c(cause: str, answer: str, target: str | list[str], equivalent: bool, note: str = ""):
    return (cause, answer, target, equivalent, note)


_RAW = [
    # Plain SQuAD behaviour. Both metrics should agree on every one of these.
    _c("agree", "Denver Broncos", "Denver Broncos", True),
    _c("agree", "the Denver Broncos.", "Denver Broncos", True),
    _c("agree", "DENVER BRONCOS", "Denver Broncos", True),
    _c("agree", "Broncos", "Denver Broncos", False, "partial answer"),
    _c("agree", "Denver Broncos won", "Denver Broncos", False, "extra word"),
    _c("agree", "Broncos Broncos", "Denver Broncos", False, "repeated token"),
    _c("agree", "Carolina Panthers", "Denver Broncos", False),
    _c("agree", "Santa Clara", ["Levi's Stadium", "Santa Clara, California"], False),
    _c("agree", "Levi's Stadium", ["Levi's Stadium", "Santa Clara, California"], True),
    _c("agree", "U.S.", "US", True),
    _c("agree", "don't know", "dont know", True),
    _c("agree", "1,000", "1000", True),
    _c("agree", "(12)", "12", True),
    _c("agree", "12.", "12", True),
    _c("agree", "Paris\u00a0France", "Paris France", True, "no-break space"),
    _c("agree", "1848", "1849", False),
    _c("agree", "Jean-Paul Sartre", "Jean-Paul Sartre", True),
    # Deliberate Inspect changes to the reference normalisation.
    _c("number_value", "3.0", "3", True),
    _c("number_value", "3.50", "3.5", True),
    _c("number_value", "0.1", "0.10", True),
    _c("number_value", ".5", "0.5", True),
    _c("number_value", "1e3", "1000", True),
    _c("number_value", "About 3.0 million", "about 3 million", True),
    _c("minus_sign", "-5", "5", False),
    _c("minus_sign", "5", "-5", False),
    _c("minus_sign", "-40 degrees", "40 degrees", False),
    _c("hyphen_split", "state-of-the-art", "state of the art", True),
    _c("hyphen_split", "Jean-Paul Sartre", "Sartre", False, "partial answer, scored differently"),
    _c("hyphen_split", "1914-1918", "1914 to 1918", True, "neither gives full credit"),
    _c("article_only", "A", "A", True, "e.g. a blood type or grade"),
    _c("article_only", "B", "A", False),
    _c("article_only", "The The", "The The", True, "band name"),
    # Declined upstream (#6216, closed as not planned on 8 Nov 2026).
    _c("float_precision", "9007199254740993", "9007199254740992", False),
    _c("float_precision", "12345678901234567", "12345678901234568", False),
    _c("float_precision", "1.00000000000000001", "1", False),
    # Open issues.
    _c("thousands_decimal", "1,234.50", "1234.50", True),
    _c("thousands_decimal", "1,234.50", "123450", False),
    _c("digit_join", "1/2", "12", False),
    _c("digit_join", "2:30", "230", False),
    _c("neg_exponent", "1e-3", "0.001", True),
    _c("neg_exponent", "-1e-3", "1e-3", False),
    _c("neg_exponent_mag", "1.6e-19", "1.6e-18", False, "neither gives full credit"),
    _c("leading_dot", "(.5)", "0.5", True),
    _c("neg_currency", "-$35", "$35", False),
    _c("neg_currency", "-$35", "-35", True),
    _c("neg_currency", "$-35", "-35", True),
    _c("unicode_punct", "\u201cParis\u201d", "Paris", True),
    _c("unicode_punct", "O\u2019Neill", "O'Neill", True),
    _c("unicode_punct", "Paris\u2026", "Paris", True),
    _c("unicode_punct", "1914\u20131918", "1914-1918", True),
    # Inherited from SQuAD.
    _c("inner_article", "Vitamin", "Vitamin A", False),
    _c("inner_article", "Plan", "Plan A", False),
    _c("inner_article", "Vitamin C", "Vitamin A", False, "neither gives full credit"),
]


def f1_cases() -> list[F1Case]:
    counts: Counter[str] = Counter()
    cases = []
    for cause, answer, target, equivalent, note in _RAW:
        counts[cause] += 1
        cases.append(F1Case(f"f1.{cause}.{counts[cause]}", answer, target, equivalent, cause, note))
    return cases


# --- Running --------------------------------------------------------------------------


@dataclass
class F1Result:
    case: F1Case
    inspect: float | None
    reference: float
    error: str | None = None

    @property
    def diverges(self) -> bool:
        return self.inspect is None or abs(self.inspect - self.reference) > TOLERANCE

    @staticmethod
    def _agrees(score: float | None, equivalent: bool) -> bool:
        return score is not None and (score >= 1.0 - TOLERANCE) == equivalent

    @property
    def inspect_agrees(self) -> bool:
        """Full credit from f1() matches the human equivalence label."""
        return self._agrees(self.inspect, self.case.equivalent)

    @property
    def reference_agrees(self) -> bool:
        return self._agrees(self.reference, self.case.equivalent)


def run_f1_cases(cases: list[F1Case]) -> list[F1Result]:
    """Score every case with f1() in one eval and with the SQuAD reference."""
    samples = [
        Sample(id=c.id, input=f"[case:{c.id}] Answer the question.", target=c.target) for c in cases
    ]
    model = get_model(
        "mockllm/model",
        custom_outputs=_lookup({c.id: c.answer for c in cases}),
        memoize=False,
    )
    [log] = eval(
        Task(dataset=samples, solver=generate(), scorer=f1()),
        model=model,
        log_dir="logs",
        display="none",
        fail_on_error=False,
        score_display=False,
    )
    by_id = {s.id: s for s in log.samples or []}
    results = []
    for c in cases:
        reference = squad_max_f1(c.answer, c.targets)
        sample = by_id.get(c.id)
        if sample is None or sample.error is not None:
            message = sample.error.message if sample and sample.error else "no sample"
            results.append(F1Result(c, None, reference, message))
            continue
        score = next(iter((sample.scores or {}).values()), None)
        value = float(score.value) if score is not None else None  # type: ignore[arg-type]
        results.append(F1Result(c, value, reference, None if score else "no score"))
    return results


# --- Report ---------------------------------------------------------------------------


def _where(tracked: int | str) -> str:
    if isinstance(tracked, int):
        return f"[#{tracked}]({ISSUE}{tracked})"
    return {
        "change": "deliberate change",
        "wontfix": f"declined ([#6216]({ISSUE}6216))",
        "reference": "SQuAD behaviour",
    }[tracked]


def _fmt(value: float | None) -> str:
    return "error" if value is None else f"{value:.2f}"


def summarise(results: list[F1Result]) -> str:
    n = len(results)
    div = [r for r in results if r.diverges]
    ins_ok = sum(r.inspect_agrees for r in results)
    ref_ok = sum(r.reference_agrees for r in results)
    lines = [
        "# Inspect AI `f1()` vs the SQuAD v1.1 reference",
        "",
        f"Inspect AI version: `{version('inspect-ai')}`. Cases: {n}.",
        "",
        "*Agrees with human* means full credit (F1 = 1.0) is given exactly when a careful",
        "human would call the answer equivalent to the target. *Diverges* means the two",
        f"scores differ by more than {TOLERANCE} (`f1()` rounds to two decimals).",
        "",
        "| Metric | Agrees with human | Diverges from the other |",
        "|---|---|---|",
        f"| Inspect `f1()` | {ins_ok}/{n} | {len(div)}/{n} |",
        f"| SQuAD v1.1 reference | {ref_ok}/{n} | {len(div)}/{n} |",
        "",
        "## By cause",
        "",
        "| Cause | Tracked in | Cases | Diverge | `f1()` agrees with human | Reference agrees with human |",
        "|---|---|---|---|---|---|",
    ]
    groups: dict[str, list[F1Result]] = defaultdict(list)
    for r in results:
        groups[r.case.cause].append(r)
    for cause, rs in groups.items():
        desc, tracked = CAUSES[cause]
        lines.append(
            f"| {desc} | {_where(tracked)} | {len(rs)} | {sum(r.diverges for r in rs)} | "
            f"{sum(r.inspect_agrees for r in rs)}/{len(rs)} | "
            f"{sum(r.reference_agrees for r in rs)}/{len(rs)} |"
        )

    lines += [
        "",
        "## Every case",
        "",
        "| Case | Answer | Target | Equivalent | `f1()` | Reference |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        target = r.case.target if isinstance(r.case.target, str) else " / ".join(r.case.target)
        flag = " ⚠" if not r.inspect_agrees else ""
        lines.append(
            f"| `{r.case.id}` | `{r.case.answer}` | `{target}` | "
            f"{'yes' if r.case.equivalent else 'no'} | {_fmt(r.inspect)}{flag} | "
            f"{_fmt(r.reference)} |"
        )
    lines += ["", "⚠ marks a case where `f1()` full credit disagrees with the human label."]
    errors = [r for r in results if r.error]
    if errors:
        lines += ["", "## Scoring errors", ""]
        lines += [f"- `{r.case.id}`: {r.error.splitlines()[0][:160]}" for r in errors if r.error]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("results/f1"))
    args = parser.parse_args()

    results = run_f1_cases(f1_cases())
    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "results.jsonl").open("w") as f:
        for r in results:
            row = {
                "id": r.case.id,
                "cause": r.case.cause,
                "answer": r.case.answer,
                "target": r.case.target,
                "equivalent": r.case.equivalent,
                "inspect_f1": r.inspect,
                "reference_f1": round(r.reference, 4),
                "diverges": r.diverges,
                "inspect_agrees": r.inspect_agrees,
                "reference_agrees": r.reference_agrees,
                "note": r.case.note,
                "error": r.error,
            }
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    report = summarise(results)
    (args.out / "REPORT.md").write_text(report)
    print(report)


if __name__ == "__main__":
    main()
