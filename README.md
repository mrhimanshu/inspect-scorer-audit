# inspect-scorer-audit

A labelled benchmark that measures how often the built-in scorers in
[Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai), the UK AI Security Institute's evaluation framework,
grade a model answer differently from a careful human grader. It also covers answer extraction in EleutherAI's
[lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness) ([below](#lm-evaluation-harness)).

An evaluation is only as reliable as its scorer. A scorer that credits a wrong answer, or rejects a right one,
moves the headline number of every eval that uses it, and does so silently. Inspect AI has dozens of open
issues, each reporting one such case. This project turns them, plus a systematic set of answer formats, into a
single, re-runnable measurement.

## Results

Latest run (`results/REPORT.md`): Inspect AI **0.3.299**, **1,257 distinct cases** (1,177 systematic, 80 from issues).

- **25 of the 29** scorer issues sampled here still reproduce on 0.3.299: 24 misgrade, and #5584 raises when
  shuffling choices instead of returning a grade. Four are fixed, and every one of their cases now grades
  correctly:
  - [#6414](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6414) (`math()` reading `11010_{2}` and
    `11010_2` differently), by [#7258](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7258) in 0.3.297.
  - [#6356](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6356) (hedged `ANSWER: A/B` credited for `A`,
    and multi-answer parsing stopping at `&` or `;`), by
    [#7238](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7238) in 0.3.298.
  - [#6537](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6537) (`match(numeric=True)` comparing at 5
    significant digits, so `187503` matched `187500`), by
    [#7325](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7325) in 0.3.298, for integers.
  - [#5430](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5430) (`math()` raising on rejected fallback
    candidates), by [#7327](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7327) in 0.3.298. Both cases now
    grade `I` instead of erroring.
  - The decimal side of [#5567](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5567) is still there:
    `3.141592` is credited against target `3.14159`. #5567 was closed as a duplicate of #6537, and #7325 lists
    non-integers as a known limitation, so this audit has not filed it again.
- **One finding from this audit:** `math()` rejects correct answers written in full-width (`１２`) or Arabic-Indic
  (`١٢`) digits, which `match(numeric=True)` accepts. That's 24 misgrades across formats. Reported as
  [#6611](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6611); a fix is under review in
  [PR #6843](https://github.com/UKGovernmentBEIS/inspect_ai/pull/6843). Running this audit against that branch,
  all 24 are graded correctly, and the only other change is that the two hedged variants (`It is either 21 or
  １２.`) are now credited, the same as their ASCII form under #5733.
- **Across versions:** every grade is identical on 0.3.290, 0.3.295 and 0.3.296. On 0.3.297 (released 9 December
  2026) exactly three grades change, all of them the #6414 cases. On 0.3.298 (released 16 December 2026) 27 grades
  change: 25 misgrades become correct grades (#6356, #6537 and the integer side of #5567), and the two #5430
  cases grade instead of raising. One more case still grades the same but now stores no answer. Nothing regresses. On 0.3.299
  (released 29 December 2026) all 1,257 grades are identical to 0.3.298.
- **Multiple-answer and shuffled multiple choice** (added 11 December 2026):
  - Shuffling is graded correctly. With `Dataset.shuffle_choices()`, every answer that names the right option
    under its new letter is credited, and an answer that uses the old letter is not.
  - Shuffling fails before grading when the target is a multi-answer string (`"A,C"`, `"AC"`) or has a stray
    space (`" C"`), even though `choice()` grades those targets fine unshuffled
    ([#5584](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5584),
    [#5824](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5824)).
  - `multiple_choice(multiple_correct=True)` grades all 10 in-contract formats correctly and misgrades 3 of 28
    overall, all from #6535 (bold label, code spans, letter plus text). On 0.3.297 it misgraded 7: the supersets
    `ANSWER: A, C & D` and `ANSWER: A, C; D` were read as `A, C`, and `ANSWER: A & C` as `A`. Since #7238
    (0.3.298) all four are graded correctly, and so is the shuffled `&` case.
- **Short text answers** (added 25 December 2026): 536 cases run `Paris`, `Virginia`, `yes` and `no` targets
  through `match()`, `includes()`, `exact()` and `pattern(r"ANSWER:\s*(.+)")` in 15 formats, plus hedges,
  negations and refusals. None of the four misgrades a format it documents (0 in-contract misgrades), but each
  one fails differently outside that, so which one you pick changes the score:
  - `includes()` credits 30 of 134 replies a human would reject: every hedge and negation (`The answer is Lyon,
    not Paris.`), `West Virginia` for target `Virginia`, and `I don't know.` for target `no`, because `no` is
    inside `know`.
  - `match()` (default `location="end"`) credits 22 wrong replies that end with the target, including `West
    Virginia`, and rejects 8 right answers followed by an explanation (`Paris. It has been the capital ...`).
  - `exact()` rejects 32 right answers given in a sentence or after a label (`ANSWER: Paris`). It does
    accept `Paris.`, `**Paris**` and `"Paris"`, because its normalisation strips punctuation.
  - `pattern(r"ANSWER:\s*(.+)")` compares the captured text without trimming it, so `ANSWER: Paris.` and
    `**Answer:** Paris` fail (52 false fails, counting replies with no `ANSWER:` line). If replies may end
    with punctuation, the regex has to leave it out of the capture group.
- **`f1()` against the SQuAD v1.1 reference** (added 1 January 2027): see [below](#f1-vs-the-squad-reference).
  Inspect's changes to SQuAD normalisation help more than they hurt, with 33 of 53 pairs graded the way a human would versus 27 for the
  reference. The remaining gaps are mostly number handling, and most are shared with the reference.
- **Misgrades in a format the scorer's documentation promises to handle** (*in-contract*):
  - `match(numeric=True)`: 0 of 175, down from 15 on 0.3.297. All 15 were integers compared at 5 significant
    digits (#6537), fixed by #7325.
  - `math()`: 2 of 142 (#6016, #5733).
- Most misgrades are robustness gaps or documented behaviour rather than defects. `match(location="end")`
  grades the last number by design, and only `$ € £` are documented currency symbols. These are listed
  separately so they are not counted as bugs.

Systematic misgrades by root cause:

| Root cause | Tracked in | Misgrades | In-contract |
|---|---|---|---|
| `math()` rejects full-width and Arabic-Indic digits that `match(numeric=True)` accepts | [#6611](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6611) | 24 | 0 |
| `match(location="end")` grades the last number, so hedges and restated quantities pass | documented behaviour | 20 | 0 |
| `match(numeric=True)` only strips `$ € £`, so `¥ ₹` amounts are skipped | documented behaviour ([#6572](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6572)) | 20 | 0 |
| `math()` falls back to the last number in prose, so hedges and restated quantities pass | [#5733](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5733) | 17 | 0 |
| `match(numeric=True)` misses a number glued to a label (`ANSWER:60`) | [#5994](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5994) | 16 | 0 |
| `match(numeric=True)` can't read `\boxed{}` and grades a reasoning number instead | [#6536](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6536) | 16 | 0 |
| `multiple_choice` misses `**ANSWER:** C`, code-span and letter-plus-text answers (`A) 2, C) 5`) | [#6535](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6535) | 5 | 0 |

Short-text-answer misgrades, all documented behaviour (0 in-contract):

| Root cause | Misgrades |
|---|---|
| `pattern()` compares the captured text as is, so `ANSWER: Paris.` fails | 52 |
| `exact()` compares the whole reply, so a sentence or label around the answer fails | 32 |
| `includes()` credits any reply containing the target (hedges, negations, `no` in `know`) | 30 |
| `match()` credits any reply ending with the target (hedges, `Lyon, not Paris`, `West Virginia`) | 22 |
| `match()` rejects a right answer followed by an explanation | 8 |

The full per-scorer table, every misgrade with an example, and the issue re-check are in
[`results/REPORT.md`](results/REPORT.md). Every individual decision is in
[`results/results.jsonl`](results/results.jsonl).

> **These are rates over a constructed corpus, not prevalence in real evals.** The corpus deliberately
> concentrates on formats that are hard to grade. How often each format occurs depends on the model and the
> prompt. Treat the numbers as "which formats break which scorers", not "x% of eval results are wrong".

## How it works

Each case is one Inspect `Sample`. A mock model (`mockllm`) returns the case's completion verbatim, and the
sample runs through the **same solver and scorer** a user would configure (`generate()` + `match()`,
`multiple_choice()` + `choice()`, and so on). For `model_graded_qa()`, a second mock model plays the grader
and returns a chosen grading reply, so the grade-parsing step is tested in isolation. No API calls are made.

Two sources of cases:

1. **Systematic** (`scorer_audit/systematic.py`, 1,177 distinct cases): seven numeric answers, each rendered in fourteen realistic
   formats (bare, `ANSWER:`, bold, `\boxed{}`, units, reasoning first, hedged, and others) with correct and wrong
   values. Each format also has a wrong-answer variant, so false passes and false fails are both measured.
   It also covers multiple-choice replies (single answer, `multiple_correct=True`, and shuffled choices),
   grader replies, and short text answers for the string scorers (`match()`, `includes()`, `exact()`,
   `pattern()`).
2. **Issue-sourced** (`cases/issues.jsonl`): 80 cases taken verbatim from 29 Inspect AI issues (24 still open).
   `cases/issues_index.json` lists every scorer-related issue reviewed and why any were left out.

### Labelling policy

- `expected` is what a careful human grader would decide. A hedge between a right and a wrong answer earns no
  credit. An empty or punctuation-only target matches nothing.
- `NOANSWER`, `INCORRECT` and unscored (NaN) grades all count as "no credit". Unscored grades are also
  counted separately in the report.
- A case is **in-contract** only when its format is one the scorer's docstring promises to handle. Issue cases
  count as in-contract only if listed in `IN_CONTRACT` in `scorer_audit/issues.py`, which was checked by hand.
  Everything else defaults to off-contract, so the in-contract rate errs low.
- When the scorer behaves as documented but a human would still grade differently, the misgrade is reported
  under "documented behaviour", not as a defect.

## Run it

```bash
pip install -e ".[dev]"
inspect-scorer-audit --out results       # writes results/REPORT.md and results/results.jsonl
pytest -q                                 # corpus and harness checks
```

To audit a different Inspect version, install it (`pip install inspect-ai==X.Y.Z`) and re-run. CI re-runs the
audit every week against the latest release, so fixed issues show up as "no longer reproduces".

## Adding a case

Append a line to `cases/issues.jsonl`:

```json
{"id": "issue.1234.slug", "scorer": "match_numeric", "target": "42", "completion": "ANSWER: 42", "expected": "C",
 "category": "issue:slug", "source": "https://github.com/UKGovernmentBEIS/inspect_ai/issues/1234",
 "choices": null, "grader_output": null, "note": "contract=off; why the label is what it is"}
```

Scorer keys are defined in `SCORERS` in `scorer_audit/runner.py`.

## f1() vs the SQuAD reference

`f1()` is documented as the SQuAD F1 metric, but its normalisation has been extended: numbers are compared by
value, hyphens split words, a leading minus sign is kept, and a target of only articles (`A`) is still scored.
`scorer_audit/f1ref.py` runs 53 answer/target pairs through `f1()` in a real eval and through a local
re-implementation of the official SQuAD v1.1 `evaluate-v1.1.py` F1. Each pair is labelled with whether a careful human would call
the answer equivalent, and a score "agrees" when it gives full credit (1.0) exactly when the human would.

Latest run (`results/f1/REPORT.md`), Inspect AI **0.3.299**:

- The two metrics diverge on 21 of 53 pairs. Full credit agrees with the human label on **33/53 for `f1()`** and
  27/53 for the reference.
- Inspect's deliberate changes are improvements every time: `3.0` = `3`, `.5` = `0.5`, `-5` ≠ `5`,
  `state-of-the-art` = `state of the art`, and `A` = `A` (14 of 15 agree with the human, against 2 of 15 for the
  reference; the one miss is `1914-1918` against `1914 to 1918`, which gets 0.80 rather than 0).
- Comparing by value has a cost the reference doesn't have. Numbers go through a binary float, so
  `12345678901234567` gets 1.0 against `12345678901234568`. This was reported as
  [#6216](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6216) and closed as not planned ("integers above
  2^53 aren't a case we expect these scorers to see"), so it is listed here and not filed again.
- `-$35` and `$-35` get 0 against `-35`, where the reference gives 1.0
  ([#7680](https://github.com/UKGovernmentBEIS/inspect_ai/issues/7680)). `1,234.50` gets 0 against `1234.50`
  ([#6351](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6351)).
- The other open `exact()`/`f1()` issues are failures `f1()` shares with the reference, not regressions from it. Value comparison doesn't cover these cases:
  `1/2` = `12` ([#6363](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6363)), `1e-3` ≠ `0.001`
  ([#6268](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6268)), `(.5)` ≠ `0.5`
  ([#7365](https://github.com/UKGovernmentBEIS/inspect_ai/issues/7365)), and curly quotes, `…` and en dashes
  ([#6798](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6798), fix in open PR #6897).
- Both give `Vitamin` full credit against `Vitamin A`, because SQuAD drops `a`, `an` and `the` wherever they appear.

```bash
python -m scorer_audit.f1ref --out results/f1
pytest -q tests/test_f1ref.py
```

## lm-evaluation-harness

`scorer_audit/lmeval.py` runs the same kind of audit on lm-eval's answer extraction. Each response runs through a
real task's filter pipelines and `process_results`, loaded from the installed lm-eval with the task's own YAML.
The dataset is swapped for a one-row in-memory dataset, so nothing is downloaded and no model is called.

Latest run (`results/lmeval/REPORT.md`): lm-eval **0.4.13**, **1,139 cases** (1,132 systematic, 7 from reports)
across `gsm8k` and `gsm8k_cot` (strict-match and flexible-extract), `minerva_math_algebra` (`exact_match` and
`math_verify`) and `mmlu_pro_math`.

- **flexible-extract misgrades 21 of 133 in-contract `gsm8k` cases** (18 of 130 for `gsm8k_cot`). In each one, the
  last number in the response is the correct answer. Across both tasks:
  - 24 systematic cases end in `$\boxed{N}$.` or `$$\boxed{N}$$`. The last regex match is `$.` or `$$`
    ([#4375](https://github.com/EleutherAI/lm-evaluation-harness/issues/4375), open fix in PR #4379).
  - **New:** 12 cases end in an ellipsis glued to the number (`So the total is 18...`). The filter extracts `18...`,
    and `regexes_to_ignore` removes only one trailing `.`, so the result is compared as `18..`. PR #4379's regex
    extracts the same string, so the fix does not cover this case.
- `gsm8k_cot` strict-match extracts `1` from `The answer is 18` when nothing follows the number, because the `.`
  after the capture group is unescaped (12 cases, open fix in PR #4373). These count as off-contract because the
  few-shot answers always end in a period.
- No in-contract misgrades for `gsm8k` strict-match, `minerva_math` `exact_match` or `math_verify`, or
  `mmlu_pro`. Their misgrades come from formats the task doesn't ask for, a `−` (U+2212) minus sign, or documented
  behaviour (the last number or expression wins, the first `answer is (X)` wins).

```bash
pip install -r requirements-lmeval.txt   # separate environment: lm-eval and Inspect AI pin different antlr4 runtimes
python -m scorer_audit.lmeval --out results/lmeval
pytest -q tests/test_lmeval.py
```

`gsm8k_cot_zeroshot` and the self-consistency variants share these filters and aren't run separately. Contracts
for each scorer are listed in `CONTRACTS` in `scorer_audit/lmeval.py`. The same caveat applies as above: these are
rates over a constructed corpus, not prevalence in real evals.

## Limitations

- Completions are written, not sampled from models (see the note under Results).
- `f1()` is continuous, so it is compared with the SQuAD reference and a full-credit label, not graded C/I.
- Short text answers use four targets (`Paris`, `Virginia`, `yes`, `no`). They show which formats each string
  scorer handles, not how often those formats occur.
- Shuffled cases use one fixed seed, chosen so that every choice moves to a new letter. The `{{Paris}}`
  placeholder in a shuffled completion stands for the letter the shuffled prompt shows next to Paris.
- Labels are one grader's judgement. Debatable labels carry a reason in `note`.

## Independence

This project is independent of the UK AI Security Institute and EleutherAI. Every number above comes from the committed
run output.

## Licence

MIT
