"""Attribute each misgrade to a root cause: an open Inspect AI issue or a new finding."""

from __future__ import annotations

from .runner import Result

ISSUE = "https://github.com/UKGovernmentBEIS/inspect_ai/issues/"

# Root-cause key -> (description, issue number or None for new findings)
CAUSES: dict[str, tuple[str, int | None]] = {
    "sigfig_rounding": (
        "match(numeric=True) compares numbers rounded to 5 significant digits",
        6537,
    ),
    "label_no_space": (
        "match(numeric=True) misses a number glued to a label or `=` (`ANSWER:60`)",
        5994,
    ),
    "boxed_fallback": (
        "match(numeric=True) can't read `\\boxed{}` and grades a reasoning number instead",
        6536,
    ),
    "currency_symbol": (
        "match(numeric=True) only strips `$ € £`, so `¥ ₹` amounts are skipped (documented; see #6572)",
        -1,
    ),
    "mc_markdown": (
        "multiple_choice misses `**ANSWER:** C`, code-span and letter-plus-text answers (`A) 2, C) 5`)",
        6535,
    ),
    "mc_prefix": (
        "multiple_choice keeps only the letters before a `/`, `&` or `;` (`ANSWER: A, C & D` reads as A, C)",
        6356,
    ),
    "mc_revision": ("multiple_choice keeps an earlier `ANSWER:` over the model's final one", 6534),
    "grader_hedge": ("model_graded_qa credits a hedged `GRADE: C/I`", 6594),
    "target_later": (
        "math() falls back to the last number in prose, so hedges and restated quantities pass",
        5733,
    ),
    "math_nonascii_digits": (
        "math() rejects full-width and Arabic-Indic digits that match(numeric=True) accepts",
        6611,
    ),
    "by_design_last_number": (
        "match(location='end') grades the last number, so hedges and restated quantities pass (documented)",
        -1,
    ),
    "by_design_mc_format": ("multiple_choice requires an `ANSWER:` line (documented template)", -1),
    "string_includes_substring": (
        (
            "includes() credits any reply containing the target: hedges, negations, `West Virginia` "
            "for `Virginia`, and `no` inside `I don't know` (documented)"
        ),
        -1,
    ),
    "string_match_suffix": (
        (
            "match() credits any reply ending with the target: hedges, `Lyon, not Paris`, "
            "`West Virginia` for `Virginia` (documented)"
        ),
        -1,
    ),
    "string_match_end": (
        "match() rejects a right answer followed by an explanation (documented `location='end'`)",
        -1,
    ),
    "string_exact_whole": (
        (
            "exact() compares the whole reply, so any sentence or label around the answer fails "
            "(documented)"
        ),
        -1,
    ),
    "string_pattern_literal": (
        (
            "pattern() compares the captured text as is, so `ANSWER: Paris.` and `**Answer:** Paris` "
            "fail, and so does a reply with no `ANSWER:` line (documented)"
        ),
        -1,
    ),
    "other": ("other format (see results.jsonl)", None),
}


def _non_ascii_digit(ch: str) -> bool:
    return "\uff10" <= ch <= "\uff19" or "\u0660" <= ch <= "\u0669"


def cause_of(r: Result) -> str:
    """Root cause of a misgraded systematic case. Issue cases use their own source."""
    c = r.case
    cat, scorer, text = c.category, c.scorer, c.completion
    if cat.startswith("string:"):
        if scorer == "includes":
            return "string_includes_substring"
        if scorer == "match":
            return "string_match_suffix" if r.direction == "false_pass" else "string_match_end"
        if scorer == "exact":
            return "string_exact_whole"
        if scorer == "pattern_answer":
            return "string_pattern_literal"
    if scorer == "match_numeric":
        if cat.endswith(("hedged", "answer_then_restated_quantity")):
            return "by_design_last_number"
        if "187503" in text:
            return "sigfig_rounding"
        if cat.endswith("answer_label_nospace"):
            return "label_no_space"
        if cat.endswith("boxed"):
            return "boxed_fallback"
        if "\u00a5" in text or "\u20b9" in text:
            return "currency_symbol"
    if cat.endswith(("hedged", "answer_then_restated_quantity")):
        return "target_later"
    if scorer == "math" and any(_non_ascii_digit(ch) for ch in text):
        return "math_nonascii_digits"
    mc_key = cat.split(":", 1)[1] if cat.startswith("mc") else ""
    if mc_key in ("bold_label", "backticks", "parenthesised", "letter_and_text"):
        return "mc_markdown"
    if mc_key.startswith(("hedge_slash", "ampersand", "semicolon", "superset_")):
        return "mc_prefix"
    if cat.startswith("mc:revised"):
        return "mc_revision"
    if cat == "mc:sentence":
        return "by_design_mc_format"
    if cat == "grader:hedge_slash":
        return "grader_hedge"
    return "other"
