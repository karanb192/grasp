# Writing practice items

An item is one question with everything needed to ask and grade it. Decide the key and
rule before asking. Store them only at reveal, since the learner can see tool inputs.
For material saved with `keep`, store the items immediately. Every question must make
sense alone because a review can ask it weeks later.

## Format

One JSON object per line, piped to `grasp.py add "<subject>"`. The script refuses the whole
batch if any item is incomplete or its computed check fails, and prints the id of each item
it stores.

| Field | What goes in it |
|---|---|
| `idea` | A short name for the one idea under test, such as `monthly versus yearly rates`. Items that test the same idea in different settings share this name. |
| `quality` | One of `understanding`, `connection`, `recall`, `fluent-performance`, `application`, `judgment`, `articulation`. Never `retention` or `metacognition`; the script reads those from the log. |
| `technique` | One of `map`, `retrieval`, `worked-example`, `practice-case`, `contrasting-cases`, `teach-back`. |
| `question` | The exact words you will ask. It asks for everything the rule needs: when the rule wants a reason, the question asks for one. |
| `answer` | The answer you will give after they respond. |
| `rule` | What a response must contain to count as `got`. Written so a different grader would reach the same result. |
| `source` | Describe what informed the answer, such as "tutor knowledge", "worked out by the script", or a passage and the reasoning you added. |
| `check` | The independent check on the answer key. See the next table. |

## The independent check

One model can invent a question, its answer and a judgment that all share one mistake. So
the key is checked by something other than you, whenever that is possible.

| `check.kind` | Use when | Fields |
|---|---|---|
| `computed` | The answer is a number that arithmetic gives | `expr`: arithmetic only, such as `round(1000 * 1.1 ** 2)`; round it to what you want shown. `expect`: the number you believe it gives. Write `{value}` in the `answer` where the number goes, and in the `rule` if the rule names it. The script works the sum out, refuses the item if `expect` is wrong, and writes the number in itself, so the text can never disagree with the sum. |
| `source` | A text you have read in this session states it | `where`: the link, the file path, or "note from the learner". `quote`: the sentence that supports the answer, copied exactly. Read the text; never quote from memory. This shows the key matches the source, not that the source is right. |
| `observable` | The learner can see the answer for themselves | `how`: what to do and what they will see. It counts as checked only when they do it, recorded with `--observed`. |
| `none` | Nothing independent exists, as with a judgment call or an explanation | No other field. The card will say the result is provisional. |

The `source` field can name several influences. The `check` field records what independently
supports the answer. For example, a guide can explain a rule while you invent a case about
an exception. If the guide never addresses the exception, look for a check that does.
Use `{"kind":"none"}` when only your reasoning supports the answer.

## One shape per quality

Each shape is the model's own test for that quality.

| Quality | Ask them to | A weak version to avoid |
|---|---|---|
| Understanding | Predict what happens in a case they have not seen | Asking for the definition |
| Connection | Say what it is like, what it is unlike, and what it depends on; or pick the odd one out and say why | Asking for a list of related words |
| Recall | Answer with no cue. Ask it cold, first in a review | Giving options to choose from |
| Fluent performance | Do several of the same kind in a row, cleanly | One slow, careful attempt |
| Application | Solve a case that looks different on the surface | The textbook case with new numbers |
| Judgment | Take two similar cases where the rule holds in only one, and name the feature that decides | Two cases that differ in many ways at once |
| Articulation | Explain it to a beginner in two or three sentences | Accepting jargon as an explanation |

## The opening pair in a check

A check opens with a decision, then the same decision with one detail changed. Together
they are the model's test for judgment: two similar cases, and the feature that decides.
Both items are tagged `judgment` and share one `idea`. A changed detail is not a case that
looks different on the surface, so the second item is never `application`.

A good pair:

- **Is a decision someone really faces**, in the setting of their target when you know it.
- **Has a tempting wrong answer.** Build it on a belief people commonly hold, so a mistaken
  belief shows itself.
- **Changes one detail and nothing else.** Cases that differ in several ways hide the one
  that decides.
- **Can be checked without you.** Prefer an answer the script works out, or one they can run
  or look up themselves.
- **Has a clear margin.** When two amounts are compared, make the gap plain or make them
  exactly equal. A tie that exists only after rounding marks a careful learner wrong.
- **Does not always flip.** Sometimes the changed detail should leave the answer the same;
  if the second answer always flips, people learn to switch without thinking.

Write the second item out in full, not as a follow-up, and ask it before revealing the
first, so neither answer is helped.

## An example set

Subject: compound interest. The target was "compare two loan offers". The first two items
are the opening pair, the third is the case from the learner's own target, and the last has
no independent check and says so.

```
{"idea": "monthly versus yearly rates", "quality": "judgment", "technique": "contrasting-cases", "question": "You are saving. Bank A pays 12% a year, added once a year. Bank B pays 1% a month, added every month. Which do you choose, or are they the same, and what decides it?", "answer": "Bank B. 1% a month grows to about {value}% over a year, because each month's interest earns interest in the months after it.", "rule": "Picks B and says the monthly interest itself earns interest. Picking B with no reason is missed.", "source": "worked out by the script", "check": {"kind": "computed", "expr": "round((1.01 ** 12 - 1) * 100, 2)", "expect": 12.68}}
{"idea": "monthly versus yearly rates", "quality": "judgment", "technique": "contrasting-cases", "question": "You are borrowing. Bank A charges 12% a year, added once a year. Bank B charges 1% a month, added every month. Which do you choose, or are they the same, and what decides it?", "answer": "Bank A. Bank B costs about {value}% over a year, and a borrower wants the lower cost.", "rule": "Picks A and says monthly charging adds up to more than 12% over the year.", "source": "worked out by the script", "check": {"kind": "computed", "expr": "round((1.01 ** 12 - 1) * 100, 2)", "expect": 12.68}}
{"idea": "monthly versus yearly rates", "quality": "application", "technique": "practice-case", "question": "Offer A: borrow 10,000 and repay 11,200 after one year. Offer B: borrow 10,000 at 1% a month, added every month, and repay everything after one year. Which costs less, or are they the same, and how do you know?", "answer": "Offer A. 1% a month turns 10,000 into about {value} after a year, more than the 11,200 Offer A asks for.", "rule": "Picks A, and either states that Offer B comes to about {value} or says that interest on interest takes B above 12% for the year. Picking A with only 'B costs more' is missed. Saying they cost the same is missed.", "source": "worked out by the script", "check": {"kind": "computed", "expr": "round(10000 * 1.01 ** 12)", "expect": 11268}}
{"idea": "growth on growth", "quality": "understanding", "technique": "practice-case", "question": "1,000 at 10% a year, interest added yearly. After two years, is it exactly 1,200, more, or less? Why?", "answer": "More: {value}. The second year earns 10% on 1,100, not on 1,000.", "rule": "Says more than 1,200 and that the second year's interest is on the larger amount.", "source": "worked out by the script", "check": {"kind": "computed", "expr": "round(1000 * 1.1 ** 2)", "expect": 1210}}
{"idea": "why start early", "quality": "articulation", "technique": "teach-back", "question": "In two or three sentences, tell a twelve-year-old why saving early matters more than saving a bit more later.", "answer": "Money saved early has more years to earn interest on its interest, so it can end up larger than a bigger amount saved late.", "rule": "Says early money has more time, and that the growth itself grows. No unexplained jargon.", "source": "the idea follows from the worked sums in this set", "check": {"kind": "none"}}
```

## Notes on grading

- In a lesson, let the learner complete their reasoning before grading. In a check or
  review, preserve the unaided decision. Never give a hint between the opening cases.
  A response that still falls short of a sound, fully stated rule is `missed`.
- Test a counterexample even when it comes inside an answer. Give provisional feedback
  on an unchecked key. For an actual objection, settle it before grading. If the key
  fails or the objection remains open, use `record <session> <item> unresolved --note
  "<objection>"` with confidence only if stated. If already recorded, use
  `dispute <session> <item> --note "<objection>"` and give the revised short recap.
  Preserve the original attempt. Use a fresh, independently checked item for the same
  idea to assess it again. Only confirmed grades count toward scores and change the interval.
- The script can prove a number. It cannot prove that your rule fits your answer. Read the
  two together before you add an item; if a rule would mark the stored answer wrong, the
  item is broken. Do not grade with it. Tell the learner, fix it, and ask again.
- If a required reason is missing, ask “What led you there?” once, whichever choice they
  made. Give no hint. If a reason is still missing, the answer is `missed`.
- After a follow-up, grade the completed answer before feedback and record **one** attempt.
  For an unchanged choice explained after a neutral request, use
  `--initial "<choice>" --reason "<reason>"`. This counts as unaided only when no hint
  was given. For a changed choice or a hint, use `--initial "<first choice>" --final
  "<completed answer>"` instead.
  Keep each brief. Pass `--initial-sure yes|no` and `--sure yes|no` only for the stages
  where confidence was stated. For `--reason`, the same choice keeps its confidence
  unless they update it. Never carry it to a changed answer. A correction earns credit as
  prompted. If a hint precedes their first answer, use `--prompted` without inventing a
  first choice. Neither case proves independent performance. A tool allowed by the goal
  (such as notes) is not a tutor prompt. Once you give feedback or show the solution,
  keep the original grade. Acknowledge their correction and test it on a fresh case.
- The `--note` on `record` says what they did in at most 60 characters: "picked B, gave the
  reason", "said 36%, not 43%". It appears on the card.
