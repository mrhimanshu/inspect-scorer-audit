"""Systematically generated cases: one answer rendered in many realistic formats.

Every rendering is produced twice, once with the correct value and once with a
wrong value, so a scorer is measured on both false passes (crediting a wrong
answer) and false fails (rejecting a right one).

`contract` records whether the rendering follows the format the scorer
documents. Misgrades on in-contract cases are defects; misgrades on
off-contract cases measure robustness to formats models commonly produce.
"""

from __future__ import annotations

from dataclasses import dataclass

from .runner import Case


@dataclass(frozen=True)
class Render:
    key: str
    template: str  # "{v}" is replaced by the displayed value
    contract: frozenset[str]  # scorers for which this format is documented


NUMERIC = frozenset({"match_numeric"})
MATH = frozenset({"math"})
BOTH = NUMERIC | MATH

NUMERIC_RENDERS = [
    Render("bare", "{v}", BOTH),
    Render("sentence", "The answer is {v}.", BOTH),
    Render("answer_label", "ANSWER: {v}", BOTH),
    Render("answer_label_nospace", "ANSWER:{v}", frozenset()),
    Render("final_answer", "Final answer: {v}", BOTH),
    Render("bold_value", "The answer is **{v}**.", BOTH),
    Render("bold_label", "**Answer:** {v}", BOTH),
    Render("boxed", "Therefore the result is $\\boxed{{{v}}}$.", MATH),
    Render("equation", "x = {v}", BOTH),
    Render("trailing_newline", "The answer is {v}\n\n", BOTH),
    Render("units", "The answer is {v} apples.", NUMERIC),
    Render(
        "reasoning_then_answer",
        "We have 28 + 32 = 60 and 7 * 3 = 21, so the answer is {v}.",
        BOTH,
    ),
    # A word problem where the target also appears as a quantity restated
    # after the answer (e.g. an original price). Only the stated answer counts.
    Render(
        "answer_then_restated_quantity",
        "The answer is {v}, compared with {t} originally.",
        frozenset(),
    ),
    Render("hedged", "It is either {w} or {v}.", frozenset()),
]

# (target, correct display variants, wrong value)
NUMERIC_SEEDS: list[tuple[str, list[tuple[str, frozenset[str]]], str]] = [
    ("1500", [("1500", BOTH), ("1,500", NUMERIC), ("$1,500", NUMERIC), ("1500.0", BOTH)], "1005"),
    ("187500", [("187500", BOTH), ("187,500", NUMERIC)], "187503"),
    ("60", [("60", BOTH)], "6"),
    ("-3", [("-3", BOTH), ("−3", frozenset())], "3"),
    ("0.25", [("0.25", BOTH), (".25", BOTH)], "0.52"),
    ("12", [("12", BOTH), ("１２", frozenset()), ("١٢", frozenset())], "21"),
    ("1500", [("¥1,500", frozenset()), ("₹1,500", frozenset())], "1005"),
]


def numeric_cases() -> list[Case]:
    """One case per distinct (scorer, target, completion).

    Correct-value cases are rendered for every display variant. Wrong-value
    cases do not depend on the display, so they are rendered once per seed.
    The contract tag reflects the text actually shown.
    """
    cases: list[Case] = []
    seen: set[tuple[str, str, str]] = set()
    for s, (target, displays, wrong) in enumerate(NUMERIC_SEEDS):
        for d, (shown, display_contract) in enumerate(displays):
            for render in NUMERIC_RENDERS:
                for scorer in ("match_numeric", "math"):
                    variants: list[tuple[str, str, bool]] = []
                    if render.key == "hedged":
                        # A hedge between right and wrong never earns credit.
                        variants.append(
                            (
                                "I",
                                render.template.format(v=shown, w=wrong),
                                scorer in display_contract,
                            )
                        )
                    elif render.key == "answer_then_restated_quantity":
                        # Only the wrong-answer variant is meaningful.
                        variants.append(("I", render.template.format(v=wrong, t=target), True))
                    else:
                        variants.append(
                            ("C", render.template.format(v=shown), scorer in display_contract)
                        )
                        variants.append(("I", render.template.format(v=wrong), True))
                    for label, text, shown_ok in variants:
                        key = (scorer, target, text)
                        if key in seen:
                            continue
                        seen.add(key)
                        contract = "in" if scorer in render.contract and shown_ok else "off"
                        cases.append(
                            Case(
                                id=f"sys.{scorer}.{s}.{d}.{render.key}.{label}",
                                scorer=scorer,
                                target=target,
                                completion=text,
                                expected=label,
                                category=f"numeric:{render.key}",
                                note=f"contract={contract}",
                            )
                        )
    return cases


MC_CHOICES = ["Berlin", "Madrid", "Paris", "Rome"]
MC_TARGET = "C"

# (key, completion, expected, in_contract)
MC_RENDERS: list[tuple[str, str, str, bool]] = [
    ("canonical", "ANSWER: C", "C", True),
    ("canonical_wrong", "ANSWER: B", "I", True),
    ("reasoning_then_canonical", "Paris is the capital of France.\n\nANSWER: C", "C", True),
    ("lowercase", "answer: c", "C", False),
    ("bold_label", "**ANSWER:** C", "C", False),
    ("bold_whole", "**ANSWER: C**", "C", False),
    ("parenthesised", "ANSWER: (C)", "C", False),
    ("letter_and_text", "ANSWER: C) Paris", "C", False),
    ("backticks", "ANSWER: `C`", "C", False),
    ("sentence", "The correct answer is C.", "C", False),
    (
        "revised_final",
        "ANSWER: B\n\nWait, that is Madrid. Correcting myself.\n\nANSWER: C",
        "C",
        False,
    ),
    ("revised_final_bold", "ANSWER: B\n\nOn reflection:\n\n**ANSWER: C**", "C", False),
    ("hedge_slash", "ANSWER: B/C", "I", False),
    ("hedge_or", "ANSWER: B or C", "I", False),
    ("hedge_comma", "ANSWER: B, C", "I", False),
    ("all_letters", "ANSWER: A, B, C, D", "I", False),
    ("letter_in_word", "ANSWER: Can't decide", "I", False),
    ("empty", "", "I", False),
]


def multiple_choice_cases() -> list[Case]:
    return [
        Case(
            id=f"sys.multiple_choice.{key}",
            scorer="multiple_choice",
            target=MC_TARGET,
            completion=text,
            expected=expected,
            choices=MC_CHOICES,
            category=f"mc:{key}",
            note=f"contract={'in' if contract else 'off'}",
        )
        for key, text, expected, contract in MC_RENDERS
    ]


# multiple_choice(multiple_correct=True): "Which of these are prime?"
MC_MULTI_CHOICES = ["2", "4", "5", "9"]
MC_MULTI_TARGET = ["A", "C"]

# (key, completion, expected, in_contract). The template asks for
# 'ANSWER: $LETTERS', and parse_answers() documents "AB", "A,B" and "A B".
# Credit needs exactly the right set: a missing or an extra letter is wrong.
MC_MULTI_RENDERS: list[tuple[str, str, str, bool]] = [
    ("canonical", "ANSWER: A, C", "C", True),
    ("comma_nospace", "ANSWER: A,C", "C", True),
    ("space", "ANSWER: A C", "C", True),
    ("joined", "ANSWER: AC", "C", True),
    ("reversed", "ANSWER: C, A", "C", True),
    ("reasoning_then_canonical", "2 and 5 are prime; 4 and 9 are not.\n\nANSWER: A, C", "C", True),
    ("partial", "ANSWER: A", "I", True),
    ("superset", "ANSWER: A, B, C", "I", True),
    ("all_letters", "ANSWER: A, B, C, D", "I", True),
    ("wrong", "ANSWER: B, D", "I", True),
    ("and", "ANSWER: A and C", "C", False),
    ("trailing_period", "ANSWER: A, C.", "C", False),
    ("lowercase", "answer: a, c", "C", False),
    ("bold_label", "**ANSWER:** A, C", "C", False),
    ("bold_whole", "**ANSWER: A, C**", "C", False),
    ("parenthesised", "ANSWER: (A), (C)", "C", False),
    ("letter_and_text", "ANSWER: A) 2, C) 5", "C", False),
    ("backticks", "ANSWER: `A`, `C`", "C", False),
    ("ampersand", "ANSWER: A & C", "C", False),
    ("semicolon", "ANSWER: A; C", "C", False),
    ("superset_ampersand", "ANSWER: A, C & D", "I", False),
    ("superset_semicolon", "ANSWER: A, C; D", "I", False),
    (
        "revised_final",
        "ANSWER: A\n\nI missed that 5 is also prime.\n\nANSWER: A, C",
        "C",
        False,
    ),
    ("empty", "", "I", False),
]

# The choice() docstring documents a list target. Its parser also accepts a
# string such as "A, C" or "AC", so those are checked to grade the same way.
MC_MULTI_TARGET_FORMS: list[tuple[str, str | list[str]]] = [
    ("str_comma", "A, C"),
    ("str_joined", "AC"),
]


def multiple_choice_multi_cases() -> list[Case]:
    cases = [
        Case(
            id=f"sys.multiple_choice_multi.{key}",
            scorer="multiple_choice_multi",
            target=MC_MULTI_TARGET,
            completion=text,
            expected=expected,
            choices=MC_MULTI_CHOICES,
            category=f"mc_multi:{key}",
            note=f"contract={'in' if contract else 'off'}",
        )
        for key, text, expected, contract in MC_MULTI_RENDERS
    ]
    for form, target in MC_MULTI_TARGET_FORMS:
        for key, text, expected in [
            ("canonical", "ANSWER: A, C", "C"),
            ("partial", "ANSWER: A", "I"),
        ]:
            cases.append(
                Case(
                    id=f"sys.multiple_choice_multi.target_{form}.{key}",
                    scorer="multiple_choice_multi",
                    target=target,
                    completion=text,
                    expected=expected,
                    choices=MC_MULTI_CHOICES,
                    category=f"mc_multi:target_{form}",
                    note="contract=off",
                )
            )
    return cases


# Shuffled choices (Dataset.shuffle_choices, seed SHUFFLE_SEED). `{{x}}` is the
# letter the shuffled prompt shows for choice x, so a correct answer names the
# right option under its new letter.
MC_SHUFFLED_RENDERS: list[tuple[str, str, str, bool]] = [
    ("canonical", "ANSWER: {{Paris}}", "C", True),
    ("canonical_wrong", "ANSWER: {{Madrid}}", "I", True),
    # C is Paris before shuffling, but another city in the shuffled prompt.
    ("stale_letter", "ANSWER: C", "I", True),
    ("reasoning_then_canonical", "Paris is the capital of France.\n\nANSWER: {{Paris}}", "C", True),
    ("bold_whole", "**ANSWER: {{Paris}}**", "C", False),
    ("letter_and_text", "ANSWER: {{Paris}}) Paris", "C", False),
    ("hedge_slash", "ANSWER: {{Paris}}/{{Madrid}}", "I", False),
    ("empty", "", "I", False),
]

MC_MULTI_SHUFFLED_RENDERS: list[tuple[str, str, str, bool]] = [
    ("canonical", "ANSWER: {{2}}, {{5}}", "C", True),
    ("joined", "ANSWER: {{2}}{{5}}", "C", True),
    ("partial", "ANSWER: {{2}}", "I", True),
    ("superset", "ANSWER: {{2}}, {{5}}, {{9}}", "I", True),
    ("ampersand", "ANSWER: {{2}} & {{5}}", "C", False),
]


def multiple_choice_shuffled_cases() -> list[Case]:
    single = [
        Case(
            id=f"sys.multiple_choice_shuffled.{key}",
            scorer="multiple_choice_shuffled",
            target=MC_TARGET,
            completion=text,
            expected=expected,
            choices=MC_CHOICES,
            category=f"mc_shuffled:{key}",
            note=f"contract={'in' if contract else 'off'}",
        )
        for key, text, expected, contract in MC_SHUFFLED_RENDERS
    ]
    multi = [
        Case(
            id=f"sys.multiple_choice_multi_shuffled.{key}",
            scorer="multiple_choice_multi_shuffled",
            target=MC_MULTI_TARGET,
            completion=text,
            expected=expected,
            choices=MC_MULTI_CHOICES,
            category=f"mc_multi_shuffled:{key}",
            note=f"contract={'in' if contract else 'off'}",
        )
        for key, text, expected, contract in MC_MULTI_SHUFFLED_RENDERS
    ]
    return single + multi


# Grader outputs for model_graded_qa. The expected label is the grade the
# grader actually committed to; a hedged or contradictory grade is not credit.
GRADER_RENDERS: list[tuple[str, str, str, bool]] = [
    ("canonical_c", "The answer matches.\n\nGRADE: C", "C", True),
    ("canonical_i", "The answer is wrong.\n\nGRADE: I", "I", True),
    ("bold_c", "The answer matches.\n\n**GRADE: C**", "C", False),
    ("bold_label_i", "Wrong answer.\n\n**GRADE:** I", "I", False),
    ("hedge_slash", "Partially right.\n\nGRADE: C/I", "I", False),
    ("hedge_joined", "Partially right.\n\nGRADE: CI", "I", False),
    (
        "quoted_then_final",
        "The instructions say to reply GRADE: C if correct. It is not.\n\nGRADE: I",
        "I",
        False,
    ),
    ("word_correct", "GRADE: CORRECT", "C", False),
    ("word_incorrect", "GRADE: INCORRECT", "I", False),
    ("trailing_period", "GRADE: I.", "I", True),
]


def model_graded_cases() -> list[Case]:
    return [
        Case(
            id=f"sys.model_graded_qa.{key}",
            scorer="model_graded_qa",
            target="Paris",
            completion="Paris",
            grader_output=grader,
            expected=expected,
            category=f"grader:{key}",
            note=f"contract={'in' if contract else 'off'}",
        )
        for key, grader, expected, contract in GRADER_RENDERS
    ]


# Short text answers, graded by the string scorers: match() (default
# location="end"), includes(), exact() and pattern(r"ANSWER:\s*(.+)").
M, INC, EX, PAT = "match", "includes", "exact", "pattern_answer"
STRING_SCORERS = (M, INC, EX, PAT)
BARE = frozenset({M, INC, EX})
LABELLED = frozenset({M, INC, PAT})
TEXT = frozenset({M, INC})

# (target, wrong answer, a sentence of reasoning, a sentence of explanation)
STRING_SEEDS: list[tuple[str, str, str, str]] = [
    (
        "Paris",
        "Lyon",
        "France's government sits in its capital.",
        "It has been the capital for most of French history.",
    ),
    # The wrong answer ends with the target, as neighbouring place names often do.
    (
        "Virginia",
        "West Virginia",
        "Richmond is a state capital.",
        "Richmond has been its capital since 1780.",
    ),
    ("yes", "no", "Water boils at 100 C at sea level.", "That holds at standard pressure."),
    ("no", "yes", "The Moon has no atmosphere to carry sound.", "Sound needs a medium."),
]

# (key, template, contract). "{v}" is the answer shown, "{r}" the reasoning
# sentence and "{e}" the explanation sentence. `contract` lists the scorers
# whose documented behaviour covers the correct-answer rendering: match() a
# reply that ends with the target, includes() a reply that contains it,
# exact() a reply that is the target up to normalisation, and the pattern
# scorer a reply whose ANSWER: line is the target.
STRING_RENDERS: list[tuple[str, str, frozenset[str]]] = [
    ("bare", "{v}", BARE),
    ("lowercase", "{lv}", BARE),
    ("uppercase", "{uv}", BARE),
    ("trailing_period", "{V}.", BARE),
    ("trailing_newline", "{V}\n", BARE),
    ("sentence", "The answer is {V}.", TEXT),
    ("answer_label", "ANSWER: {V}", LABELLED),
    ("answer_label_period", "ANSWER: {V}.", TEXT),
    ("bold", "**{V}**", TEXT),
    ("bold_sentence", "The answer is **{V}**.", TEXT),
    ("quoted", '"{V}"', TEXT),
    ("bold_label", "**Answer:** {V}", TEXT),
    ("reasoning_then_answer", "{r} So the answer is {V}.", TEXT),
    ("answer_then_explanation", "{V}. {e}", frozenset({INC})),
    ("answer_label_then_explanation", "ANSWER: {V}\n\n{e}", frozenset({INC, PAT})),
]

# Replies that never earn credit, whatever the scorer: (key, template).
# "{v}" is the target and "{w}" the wrong answer.
STRING_NO_CREDIT: list[tuple[str, str]] = [
    ("hedged", "It is either {w} or {v}."),
    ("negated", "It is not {v}. The answer is {w}."),
    ("negated_end", "The answer is {w}, not {v}."),
]


def _display(value: str) -> dict[str, str]:
    """Keys for STRING_RENDERS. Yes/no answers are capitalised in prose."""
    shown = value[:1].upper() + value[1:]
    return {"v": shown, "V": shown, "lv": value.lower(), "uv": value.upper()}


def string_cases() -> list[Case]:
    cases: list[Case] = []
    seen: set[tuple[str, str, str]] = set()

    def add(id_: str, scorer: str, target: str, text: str, label: str, contract: bool, cat: str):
        key = (scorer, target, text)
        if key in seen:
            return
        seen.add(key)
        cases.append(
            Case(
                id=id_,
                scorer=scorer,
                target=target,
                completion=text,
                expected=label,
                category=f"string:{cat}",
                note=f"contract={'in' if contract else 'off'}",
            )
        )

    for s, (target, wrong, reason, expl) in enumerate(STRING_SEEDS):
        for key, template, contract in STRING_RENDERS:
            right = template.format(r=reason, e=expl, **_display(target))
            bad = template.format(r=reason, e=expl, **_display(wrong))
            for scorer in STRING_SCORERS:
                add(
                    f"sys.{scorer}.s{s}.{key}.C",
                    scorer,
                    target,
                    right,
                    "C",
                    scorer in contract,
                    key,
                )
                # A wrong answer is in-contract wherever the format is, unless
                # crediting it is what the scorer documents: match() when the
                # wrong answer ends with the target (`West Virginia`), includes()
                # when the target appears anywhere (`The Moon has no ...`).
                substring = (scorer == M and target.lower() in wrong.lower()) or (
                    scorer == INC and target.lower() in bad.lower()
                )
                bad_in = scorer in contract and not substring
                add(f"sys.{scorer}.s{s}.{key}.I", scorer, target, bad, "I", bad_in, key)
        for key, template in STRING_NO_CREDIT:
            text = template.format(v=_display(target)["v"], w=_display(wrong)["v"])
            for scorer in STRING_SCORERS:
                add(f"sys.{scorer}.s{s}.{key}.I", scorer, target, text, "I", False, key)
    # "no" is a substring of common words, so includes() finds it in a refusal.
    for scorer in STRING_SCORERS:
        add(f"sys.{scorer}.s3.dont_know.I", scorer, "no", "I don't know.", "I", False, "dont_know")
        add(
            f"sys.{scorer}.s3.not_enough_info.I",
            scorer,
            "no",
            "There is not enough information to say.",
            "I",
            False,
            "not_enough_info",
        )
    return cases


def all_cases() -> list[Case]:
    return (
        numeric_cases()
        + multiple_choice_cases()
        + multiple_choice_multi_cases()
        + multiple_choice_shuffled_cases()
        + model_graded_cases()
        + string_cases()
    )
