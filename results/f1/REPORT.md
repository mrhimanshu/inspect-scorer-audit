# Inspect AI `f1()` vs the SQuAD v1.1 reference

Inspect AI version: `0.3.299`. Cases: 53.

*Agrees with human* means full credit (F1 = 1.0) is given exactly when a careful
human would call the answer equivalent to the target. *Diverges* means the two
scores differ by more than 0.005 (`f1()` rounds to two decimals).

| Metric | Agrees with human | Diverges from the other |
|---|---|---|
| Inspect `f1()` | 33/53 | 21/53 |
| SQuAD v1.1 reference | 27/53 | 21/53 |

## By cause

| Cause | Tracked in | Cases | Diverge | `f1()` agrees with human | Reference agrees with human |
|---|---|---|---|---|---|
| plain SQuAD behaviour, both agree | SQuAD behaviour | 17 | 0 | 17/17 | 17/17 |
| numbers compared by value (`3.0` = `3`, `.5` = `0.5`, `1e3` = `1000`) | deliberate change | 6 | 6 | 6/6 | 0/6 |
| a leading minus sign is kept, so `-5` is not `5` (fixed in #5587) | deliberate change | 3 | 3 | 3/3 | 0/3 |
| hyphens split words (`state-of-the-art` = `state of the art`) | deliberate change | 3 | 3 | 2/3 | 1/3 |
| a target of only articles (`A`) is still scored (fixed in #7316) | deliberate change | 3 | 2 | 3/3 | 1/3 |
| numbers go through a binary float, so distinct integers above 2^53 are equal | declined ([#6216](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6216)) | 3 | 3 | 0/3 | 3/3 |
| a thousands-grouped decimal loses its point (`1,234.50`) | [#6351](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6351) | 2 | 1 | 0/2 | 1/2 |
| digits join across `/` and `:` (`1/2` = `12`) | [#6363](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6363) | 2 | 0 | 0/2 | 0/2 |
| a negative exponent splits the number (`1e-3`) | [#6268](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6268) | 2 | 0 | 0/2 | 0/2 |
| `1.6e-19` gets partial credit against `1.6e-18` | [#7446](https://github.com/UKGovernmentBEIS/inspect_ai/issues/7446) | 1 | 1 | 1/1 | 1/1 |
| a leading-dot decimal next to punctuation loses its point (`(.5)`) | [#7365](https://github.com/UKGovernmentBEIS/inspect_ai/issues/7365) | 1 | 0 | 0/1 | 0/1 |
| the minus sign on a currency amount is dropped (`-$35`) | [#7680](https://github.com/UKGovernmentBEIS/inspect_ai/issues/7680) | 3 | 2 | 0/3 | 2/3 |
| curly quotes, `…` and en dashes are not punctuation or separators | [#6798](https://github.com/UKGovernmentBEIS/inspect_ai/issues/6798) | 4 | 0 | 0/4 | 0/4 |
| a/an/the are removed anywhere, so `Vitamin` scores 1.0 against `Vitamin A` | SQuAD behaviour | 3 | 0 | 1/3 | 1/3 |

## Every case

| Case | Answer | Target | Equivalent | `f1()` | Reference |
|---|---|---|---|---|---|
| `f1.agree.1` | `Denver Broncos` | `Denver Broncos` | yes | 1.00 | 1.00 |
| `f1.agree.2` | `the Denver Broncos.` | `Denver Broncos` | yes | 1.00 | 1.00 |
| `f1.agree.3` | `DENVER BRONCOS` | `Denver Broncos` | yes | 1.00 | 1.00 |
| `f1.agree.4` | `Broncos` | `Denver Broncos` | no | 0.67 | 0.67 |
| `f1.agree.5` | `Denver Broncos won` | `Denver Broncos` | no | 0.80 | 0.80 |
| `f1.agree.6` | `Broncos Broncos` | `Denver Broncos` | no | 0.50 | 0.50 |
| `f1.agree.7` | `Carolina Panthers` | `Denver Broncos` | no | 0.00 | 0.00 |
| `f1.agree.8` | `Santa Clara` | `Levi's Stadium / Santa Clara, California` | no | 0.80 | 0.80 |
| `f1.agree.9` | `Levi's Stadium` | `Levi's Stadium / Santa Clara, California` | yes | 1.00 | 1.00 |
| `f1.agree.10` | `U.S.` | `US` | yes | 1.00 | 1.00 |
| `f1.agree.11` | `don't know` | `dont know` | yes | 1.00 | 1.00 |
| `f1.agree.12` | `1,000` | `1000` | yes | 1.00 | 1.00 |
| `f1.agree.13` | `(12)` | `12` | yes | 1.00 | 1.00 |
| `f1.agree.14` | `12.` | `12` | yes | 1.00 | 1.00 |
| `f1.agree.15` | `Paris France` | `Paris France` | yes | 1.00 | 1.00 |
| `f1.agree.16` | `1848` | `1849` | no | 0.00 | 0.00 |
| `f1.agree.17` | `Jean-Paul Sartre` | `Jean-Paul Sartre` | yes | 1.00 | 1.00 |
| `f1.number_value.1` | `3.0` | `3` | yes | 1.00 | 0.00 |
| `f1.number_value.2` | `3.50` | `3.5` | yes | 1.00 | 0.00 |
| `f1.number_value.3` | `0.1` | `0.10` | yes | 1.00 | 0.00 |
| `f1.number_value.4` | `.5` | `0.5` | yes | 1.00 | 0.00 |
| `f1.number_value.5` | `1e3` | `1000` | yes | 1.00 | 0.00 |
| `f1.number_value.6` | `About 3.0 million` | `about 3 million` | yes | 1.00 | 0.67 |
| `f1.minus_sign.1` | `-5` | `5` | no | 0.00 | 1.00 |
| `f1.minus_sign.2` | `5` | `-5` | no | 0.00 | 1.00 |
| `f1.minus_sign.3` | `-40 degrees` | `40 degrees` | no | 0.50 | 1.00 |
| `f1.hyphen_split.1` | `state-of-the-art` | `state of the art` | yes | 1.00 | 0.00 |
| `f1.hyphen_split.2` | `Jean-Paul Sartre` | `Sartre` | no | 0.50 | 0.67 |
| `f1.hyphen_split.3` | `1914-1918` | `1914 to 1918` | yes | 0.80 ⚠ | 0.00 |
| `f1.article_only.1` | `A` | `A` | yes | 1.00 | 0.00 |
| `f1.article_only.2` | `B` | `A` | no | 0.00 | 0.00 |
| `f1.article_only.3` | `The The` | `The The` | yes | 1.00 | 0.00 |
| `f1.float_precision.1` | `9007199254740993` | `9007199254740992` | no | 1.00 ⚠ | 0.00 |
| `f1.float_precision.2` | `12345678901234567` | `12345678901234568` | no | 1.00 ⚠ | 0.00 |
| `f1.float_precision.3` | `1.00000000000000001` | `1` | no | 1.00 ⚠ | 0.00 |
| `f1.thousands_decimal.1` | `1,234.50` | `1234.50` | yes | 0.00 ⚠ | 1.00 |
| `f1.thousands_decimal.2` | `1,234.50` | `123450` | no | 1.00 ⚠ | 1.00 |
| `f1.digit_join.1` | `1/2` | `12` | no | 1.00 ⚠ | 1.00 |
| `f1.digit_join.2` | `2:30` | `230` | no | 1.00 ⚠ | 1.00 |
| `f1.neg_exponent.1` | `1e-3` | `0.001` | yes | 0.00 ⚠ | 0.00 |
| `f1.neg_exponent.2` | `-1e-3` | `1e-3` | no | 1.00 ⚠ | 1.00 |
| `f1.neg_exponent_mag.1` | `1.6e-19` | `1.6e-18` | no | 0.50 | 0.00 |
| `f1.leading_dot.1` | `(.5)` | `0.5` | yes | 0.00 ⚠ | 0.00 |
| `f1.neg_currency.1` | `-$35` | `$35` | no | 1.00 ⚠ | 1.00 |
| `f1.neg_currency.2` | `-$35` | `-35` | yes | 0.00 ⚠ | 1.00 |
| `f1.neg_currency.3` | `$-35` | `-35` | yes | 0.00 ⚠ | 1.00 |
| `f1.unicode_punct.1` | `“Paris”` | `Paris` | yes | 0.00 ⚠ | 0.00 |
| `f1.unicode_punct.2` | `O’Neill` | `O'Neill` | yes | 0.00 ⚠ | 0.00 |
| `f1.unicode_punct.3` | `Paris…` | `Paris` | yes | 0.00 ⚠ | 0.00 |
| `f1.unicode_punct.4` | `1914–1918` | `1914-1918` | yes | 0.00 ⚠ | 0.00 |
| `f1.inner_article.1` | `Vitamin` | `Vitamin A` | no | 1.00 ⚠ | 1.00 |
| `f1.inner_article.2` | `Plan` | `Plan A` | no | 1.00 ⚠ | 1.00 |
| `f1.inner_article.3` | `Vitamin C` | `Vitamin A` | no | 0.67 | 0.67 |

⚠ marks a case where `f1()` full credit disagrees with the human label.
