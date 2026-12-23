# grasp

A learning skill for coding agents. It questions you on something you think you know, shows
which kind of knowing is missing, and brings each idea back days later to see what lasted.

It works in any agent that reads skills, such as Claude Code or Codex.

## What a first session looks like

You type `check compound interest, I want to compare two loan offers`. With a clear
goal the tutor starts with a decision. It saves the session after your first try.
For a lesson, it looks up unfinished tasks first. Finishing a different goal on the
same subject leaves those tasks open.

1. **Two decisions.** It asks you to make a decision, then the same decision with one detail
   changed. Say what decides it. You can add “sure” or “unsure” if you like. It tells you
   nothing yet.
2. **You find the detail.** Before it reveals anything, it asks which detail differs
   between the two cases and why that changes the answer, or does not.
3. **The reveal.** Both answers, each with how it was checked. Here a script worked out the
   number, so you are not taking the agent's word.
4. **Your own case.** The next question is set in what you said you want to do. If you were
   sure and wrong in step 1, it first offers to work on that now.
5. **A short recap.** You see what you did on your own, what took help and one thing
   to try next. Ask for the full card to inspect each answer.

For example, the full card for a sample session looks like this.

```
compound interest                       check · 3 Dec 2026

  target: compare two loan offers

  attempts: 5   confirmed grades: 4
  without a prompt: 3 of 4 correct
  you were sure of   3 of 4

  judgment       got it  picked B, gave the reason
  judgment       missed  picked B again  (you were sure)
  application    got it  picked A, worked out 11,268  (you were not sure)
  understanding  got it  said 1,210
  articulation   got it  clear, no jargon  (provisional)

  one question per row: a first reading, not a verdict.

  sure and wrong: 1. These are the ones to revisit first.
  right but not sure: 1. Worth one more look.
  not confirmed today: retention, connection, recall, fluent-performance, articulation
  retention can only be tested after a delay.
  1 of 5 answer keys had no independent check.
  Scores use confirmed grades only. Try a fresh case for the rest.
  next test: 5 Dec 2026. To take it, say: review
```

This card is the script's real output for a hand-entered session, not a transcript of a
person learning.

## What you can ask

| Say | When |
|---|---|
| `check <topic>` | You want to know where you stand |
| `learn <topic>` | You want to be taught |
| `continue my lesson` | Resume learning from the next unfinished task |
| `show my map` | Expand the short map from a lesson without starting a quiz |
| `keep <link, file or note>` | You just read or watched something and want it to stick |
| `review` | You want whatever is due today |
| `show my full card` | Inspect the latest session with recorded answers |
| `progress` | Get a short update, or ask for the full record across sessions |

Ordinary sentences work too: "quiz me on what I saved" is a review.

The tutor shows a few lines about where the topic fits, what sits beside it and what
it depends on. It updates the saved map as the lesson uncovers new connections.

If your goal is to compare two loans and you only practised calculating interest,
the lesson card can offer both paths. Say `review` to revisit the calculation when
it's due. Say `continue my lesson` to compare two offers with the tools you agreed on.

## Learning with or without a reference

You can start with a topic alone. The tutor draws on its own knowledge and looks things
up as needed. If you share an article, it can also explain a missing prerequisite or
compare approaches the article leaves out. Ask it to stick to the article for a close
reading. Use `keep` to practise specific ideas from it later.

## What is different about it

- **You can challenge a grade.** In a lesson, the tutor asks a focused follow-up on a
  partial answer. If your example breaks the answer key, the tutor revisits it. An
  unresolved objection or provisional grade stays visible without changing your score
  or an existing review date.
- **It checks its own answer keys.** The tutor plans the rule before asking. To keep
  answers out of visible commands, it saves new keys at the reveal. The record cannot
  prove when the tutor decided on the key. The script checks
  arithmetic before grading. A question from a text, a file or your own note carries the
  quoted passage. When no independent check exists, the card says the result is provisional.
- **Confidence is optional.** The tutor invites it once and keeps going if you leave it
  out. Only answers with stated confidence and a confirmed grade enter confidence statistics.
- **You can change your mind.** If a follow-up leads you to correct your answer before
  feedback, the card shows both choices. Scores separate answers you gave on your own
  from those you reached with help. Explaining the same choice without a hint counts
  as independent work. A confirmed miss even with help resets the review interval.
  To finish a lesson, try a fresh case without a hint that tests the stated goal.
  To demonstrate retention, do that again after a delay.
- **It tests after a delay.** Getting something right five minutes after reading it says
  little. Every idea comes back on a later day, in a new setting when possible.
  If your goal is to apply a rule, explaining it earns credit for the explanation.
  That success leaves the application task due. A confirmed miss resets the interval,
  even on a simpler question. Changing the target ability starts a fresh review streak.
  Only a delayed, unaided try at the target task tests retention.
- **It picks the technique from the gap.** Not following how something works and not being
  able to use it need different practice.
- **Scripts own the numbers.** The agent teaches and grades. Dates, counts and the progress
  page come from a script and a plain log you can read.

## Install

Copy or link the `skills/grasp` folder into your agent's skills folder:

```
git clone https://github.com/karanb192/grasp
ln -s "$PWD/grasp/skills/grasp" ~/.claude/skills/grasp     # Claude Code
ln -s "$PWD/grasp/skills/grasp" ~/.codex/skills/grasp      # Codex
```

It needs Python 3.9 or newer and nothing else. There is no setup step: the first command
creates the learning folder.

## Your record

Everything is in one folder of plain files, `~/grasp-record` unless you set `GRASP_HOME`:

```
subjects/<subject>/map.md       where the subject fits, what it is, what it depends on
subjects/<subject>/items.jsonl  practice items: question, answer, grading rule, check
log.jsonl                       sessions, attempts, objections and next tasks
PROGRESS.md                     rebuilt after each session
config.json                     the gaps between tests, in days
```

The record stays on your machine. The skill never uploads it and never runs `git` in it.
If you stop early, tell the tutor so it can record your answers. Closing the chat before
the reveal can lose the answers still waiting for feedback.
The script rebuilds scores and review dates from the log. Earlier attempts stay in the
log even when their provisional grades no longer count toward scores or change intervals.
If the last answer before a lesson closed needed a prompt or its grade no longer holds,
the lesson can reappear when you ask to continue.
It is an ordinary folder, so you can copy it or keep it in a private repository yourself.
The script only writes into a folder it created: it refuses one that already holds other
files.

## The model behind it

The skill runs a model of learning with three sides: the learner, the subject and the
source. A short copy is in
[skills/grasp/references/model.md](skills/grasp/references/model.md).

## What is not proven

- No one has used it for three weeks yet, so the claim that it keeps helping is untested.
- How reliably an agent grades open answers against a written rule has not been measured.
- The gaps between tests (2, 7, 21 and 60 days) are starting values, not findings.
- Backing the record up to a private repository is not built. An earlier attempt was
  removed because it could not yet guarantee what was sent and where.

## Develop

```
python3 -m unittest discover -s tests
```
