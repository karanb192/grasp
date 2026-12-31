# Grasp

How do you tell when you've actually learned something?

You can understand compound interest and still pick the more expensive loan.
You can follow an explanation today and struggle to explain it to a friend
next week.

**Grasp is a tutor that finds out what you actually know and teaches what's
missing.**

Tell it what you want to be able to do. It asks you to make a prediction,
uses your reasoning to decide what to teach and keeps track of what you did
on your own and what took help. Come back days later to try a fresh problem.

It runs inside an AI agent that reads skills, such as Claude Code or Codex.
[Install Grasp](#install), or [try the coin game](#which-would-you-bet-on)
on this page first.

## Nine ways to tell what you know

**Learning is a lasting change in what you understand or can do.**

That change can show up in nine ways. Think of something you believe you
know well, then ask yourself each question.

<table>
<thead>
<tr><th></th><th>Quality</th><th>Ask yourself</th></tr>
</thead>
<tbody>
<tr><th rowspan="2" scope="rowgroup">Know it</th><td>Understanding</td><td>Do I get it?</td></tr>
<tr><td>Connection</td><td>How does this relate to what I know?</td></tr>
</tbody>
<tbody>
<tr><th rowspan="2" scope="rowgroup">Keep it</th><td>Retention</td><td>Will I still know it in six months?</td></tr>
<tr><td>Recall</td><td>Can I bring it up on the spot?</td></tr>
</tbody>
<tbody>
<tr><th rowspan="3" scope="rowgroup">Use it</th><td>Fluent performance</td><td>Can I do it cleanly, every time?</td></tr>
<tr><td>Application</td><td>Can I use it on a problem I have not seen?</td></tr>
<tr><td>Judgment</td><td>Can I spot what is wrong with this?</td></tr>
</tbody>
<tbody>
<tr><th rowspan="1" scope="rowgroup">Share it</th><td>Articulation</td><td>Can I teach it?</td></tr>
</tbody>
<tbody>
<tr><th rowspan="1" scope="rowgroup">Monitor it</th><td>Metacognition</td><td>Where are my gaps?</td></tr>
</tbody>
</table>

You rarely need all nine. What you want to be able to do decides which ones
Grasp works on with you. If your goal is to compare two loans, explaining
compound interest is progress and the comparison is still left to do.

## Which would you bet on?

Your goal is to explain the second game to a friend next week without notes.

**Game 1.** Flip a fair coin exactly three times. Which result is more likely,
or are they equally likely?

- `HHH` (heads, heads, heads)
- `THH` (tails, heads, heads)

Pick an answer and give a reason. Add “sure” or “unsure” to either bet if you like.

**Game 2.** Start fresh with the same coin. Keep flipping. After each flip
from the third onwards, look at the last three results. As soon as you see
either pattern, stop.

Which is more likely to appear first, `HHH` or `THH`, or is it a tie? Why?

Once you've made both bets, **what one detail changed between the games?**
Why would that change your answer or leave it the same?

<details>
<summary>Stuck on the difference? Try following these flips</summary>

Look at the first three flips in `H T H T H H H`. Slide that window
one flip at a time.
On which flip should you stop? Which flip would you never get to see?

</details>

<details>
<summary>Check both bets</summary>

In the first game, there are eight equally likely outcomes.
Each pattern has a **1 in 8** chance.

In the race, **THH wins 7 times out of 8** on average.

Imagine the first flip came up tails. Now try to make HHH win.

`T H H H`

Too late. THH won a flip ago.

The same thing happens whenever a tail comes up before anyone has won.
The next run of three heads would have to start right after a tail.
That tail and the first two heads win the race before the third head arrives.

So HHH can only win on the very first three flips. That's one game in
eight. THH wins the other seven.

You can [check the argument for Penney's game](https://theory.stanford.edu/~blynn/pr/penney.html).

If you called it a tie twice because there are eight possible outcomes,
you did a perfectly good calculation. You answered the first question twice.

Grasp grades the two bets you made before the clue. It tells you separately
what you figured out with help.

</details>

## What should a tutor ask next?

**“I was sure, and I got it wrong.”** Grasp offers to work on that first.
Try a shorter race. If the patterns were `HH` and `TH`, what would have to
happen for `HH` to win?

<details>
<summary>Check the shorter race</summary>

You need two heads right at the start. After a tail, the first head
completes `TH`. So `HH` wins one time in four.

</details>

Now imagine two people who both picked the winner. They made the same bet.
Would you give them the same lesson?

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/same-answer-dark.svg">
  <img src="assets/same-answer-light.svg" width="560" alt="Same answer, different lessons. A coin game. Keep flipping a fair coin and stop when the last three flips match HHH or THH. Which is more likely to appear first? Two people make the same bet and both pick the winner. The one who guessed is asked whether three heads in a row can still appear first once the first flip is tails. That builds understanding. The one who can explain why is asked about a test that passes independently on 80% of runs, and whether three passes in a row or a failure followed by two passes is more likely to come first. That builds application. Days later, each tries a fresh problem.">
</picture>

Take either path yourself.

- **“I guessed.”** Return to Game 2 and the flips `H T H T H H H`. Where did
  that race end? What came just before the two heads that ended it?
- **“I can explain why.”** Try your argument on a problem that looks different.

<details>
<summary>Try the same idea on a software test</summary>

A test passes independently on 80% of runs. Keep running it.
Which is more likely to happen first, three passes in a row or a failure
immediately followed by two passes? How close is it?

<details>
<summary>Check your reasoning</summary>

Three passes can only win at the start. Their chance is
0.8 × 0.8 × 0.8 = **51.2%**. The other pattern wins **48.8%** of the time.

The same reasoning works even though the favourite changes.

</details>
</details>

Want this for something you're learning? [Install Grasp](#install), then
[try it on your own subject](#try-it-on-your-own-subject).

## How Grasp decides what to teach you

A quiz can tell you which bet you lost. To decide what to teach you next,
Grasp considers three things.

**The learner.** Can you predict the winner? Explain why? Recognise the
same problem in a different setting? Each calls for different practice.
If you're stuck, Grasp can work through an example with you. It records
what took a hint separately from what you did on your own.

**The subject.** Both games use the same coin and the same patterns. One
asks what happens in a fixed number of flips. The other asks which pattern
arrives first. Grasp maps where ideas fit together and what they depend on.
In this case, the first thing to check is what counts as a win. More practice
with fractions might miss the point.

**The source.** Grasp can teach from its own knowledge, look things up or
work from a text you give it. The same AI can make the same mistake when
writing a question, answering it and grading you. So Grasp looks for an
independent check, such as a calculation or a passage you can inspect.
If it has only its own judgment to go on, the grade stays provisional.
You can challenge it.

[Read the short version of the learning model](skills/grasp/references/model.md)
for the strictest test of each quality and how Grasp chooses what to practise.

## Try the test you set out to pass

Send a friend the [two bets](#which-would-you-bet-on) with the answers folded away. Next
week, close this page and explain the second game. If they ask “But isn't every
set of three flips equally likely?”, can you show them how that can be
true and one player still has an advantage?

## Install

Grasp is a skill folder and one Python script. It is built for any agent
that reads skills, can run Python 3.9 or newer on macOS or Linux and keeps
files between chats. So far it has been tried in Claude Code and Codex,
which install it as a plugin.

The script uses only Python's standard library. It makes no network calls
and writes only inside your record folder.

If you already linked a clone of Grasp for an agent, remove that link first
so the skill isn't listed twice.

[Claude Code](https://code.claude.com/docs/en/discover-plugins)

```sh
claude plugin marketplace add karanb192/grasp
claude plugin install grasp@grasp
```

[Codex](https://developers.openai.com/codex/plugins/)

```sh
codex plugin marketplace add karanb192/grasp
codex plugin add grasp@grasp
```

To check the install, open a new chat and type `/grasp` in Claude Code or
`$grasp` in Codex. Grasp should appear in the list.

<details>
<summary>Update the plugin</summary>

Claude Code

```sh
claude plugin marketplace update grasp
claude plugin update grasp@grasp
```

Codex

```sh
codex plugin marketplace upgrade grasp
codex plugin add grasp@grasp
```

Start a new chat after an update. Your record in `~/grasp-record` stays
where it is.

</details>

<details>
<summary>Remove the plugin</summary>

Claude Code

```sh
claude plugin uninstall grasp@grasp
```

Codex

```sh
codex plugin remove grasp@grasp
```

Removing the plugin leaves your record in `~/grasp-record`.

</details>

<details>
<summary>Install from a clone, or in another agent</summary>

Use one route per agent, the plugin or the link. Link the whole
[skill folder](skills/grasp). The tutor uses the references
to plan lessons and the script to keep your record.

Clone the repo once in a directory you want to keep.

```sh
git clone https://github.com/karanb192/grasp.git
```

From the same directory, run the line for your agent.

Claude Code

```sh
mkdir -p ~/.claude/skills && ln -s "$PWD/grasp/skills/grasp" ~/.claude/skills/
```

Codex

```sh
mkdir -p ~/.agents/skills && ln -s "$PWD/grasp/skills/grasp" ~/.agents/skills/
```

For any other agent, link the same folder into the place where that agent
looks for skills. To check, ask the agent which skills it has and look for
Grasp.

If Grasp doesn't appear in the list, check that the link points to
`skills/grasp` inside your clone.

</details>

## Try it on your own subject

In that chat, ask Grasp to check something you think you know. In Codex,
type `$` and pick Grasp from the list first. Codex chooses a skill by its
name, so a plain request may not load it.

> Check my understanding of Git. I want to undo a change on a shared branch
> without losing anyone else's work.

A check starts with two decisions, one at a time. Grasp changes one detail
and waits for both answers before giving feedback. Sometimes the same answer
still holds. You can add “sure” or “unsure” to any answer.

If you're starting from scratch, ask for a lesson instead.

> Teach me why we have seasons. I want to explain it to a curious kid
> without a diagram next month.

Just read or watched something you want to hold on to? Ask Grasp to keep it.

> Keep this article. I want to still know its main ideas next month.

Grasp reads it, agrees a few ideas worth keeping with you and tells you the
date of your first test. It won't quiz you straight away. Easy recall right
after reading feels like learning and isn't.

After a check or a lesson, tell the tutor when you're done. It recaps what
you did on your own, what took help and one thing to try next. Closing the
chat before the reveal can lose answers still waiting for feedback.

Here are the figures behind a recap. This is the script's output for a
hand-entered example. The learner made both bets on 3 December, got one
right and stopped after the reveal.

```
without a prompt: 1 of 2 correct
review: 5 Dec 2026
```

## Pick up where you left off

Open a fresh chat on the same machine and choose what you want to do. Call
Grasp with nothing after it to see what you can ask and what is due. That
is `/grasp` in Claude Code. In Codex, type `$` and pick Grasp.

- **`continue my lesson`** picks up the unfinished task. If you've worked
  out why we have seasons but haven't explained it to a child yet, that's
  the part left to practise.
- **`review`** asks about ideas due for another try. You decide when to
  come back. Grasp keeps the dates locally and sends no reminders.

<details>
<summary>All requests and what they do</summary>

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
| `help` | In a Grasp chat, see this list with anything due or unfinished |

Ordinary sentences work too. Ask “quiz me on what I saved” for a review.
For a close reading, tell the tutor to stick to your text. Use `keep` to
save specific ideas for practice later.

</details>

<details>
<summary>How grading and review work</summary>

- **Confidence is optional.** Only confirmed grades with stated confidence
  enter confidence statistics. A confident miss is the first thing Grasp
  offers to work on.
- **You can change your mind.** If a follow-up leads you to correct your
  answer before feedback, the card shows both choices. Explaining the same
  choice without a hint counts as independent work.
- **You can challenge the key.** The tutor plans a rule before asking and
  saves new keys at the reveal to keep them out of visible commands. The
  record can't prove when it decided on the rule. The script checks
  arithmetic for computed questions. For questions based on a text, the
  tutor saves the relevant passage. An unresolved objection or provisional
  grade stays visible without changing your score or an existing review date.
- **The goal sets the test.** To finish a lesson, try a fresh case without a
  hint using the tools you agreed on. If the goal is to apply a rule, merely
  explaining it leaves the application task due. Only a delayed, unaided try
  at the target task tests retention. A confirmed miss even on an easier
  question or after a hint resets the review interval. Changing the target
  ability starts a fresh review streak.

</details>

<details>
<summary>A full session card</summary>

Ask for `show my full card`. This is the script's output for a hand-entered
example about comparing two loan offers.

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

</details>

## Your record

The tutor asks questions and grades answers. A Python script calculates
scores and review dates from a log you can read. It creates `~/grasp-record`
on first use. Set `GRASP_HOME` to choose another new or empty folder.

Grasp doesn't upload the folder or run Git in it. Your agent handles the
conversation and any material you give it. Read [Security](SECURITY.md)
for what the files contain and how to report a problem privately.

<details>
<summary>Files and review history</summary>

```
subjects/<subject>/map.md       where the subject fits, what it is, what it depends on
subjects/<subject>/items.jsonl  practice items: question, answer, grading rule, check
log.jsonl                       sessions, attempts, objections and next tasks
PROGRESS.md                     rebuilt after each session
config.json                     the gaps between tests, in days
```

If the final answer in a lesson needed a prompt or its grade no longer
holds, the lesson can reappear when you ask to continue. The earlier attempts
stay in the log. You can back up the folder yourself.

On the same machine, Grasp runs one record command at a time per folder.
Two sessions can add questions without reusing an item ID. If Grasp confirms
a save but warns that it couldn't refresh progress, the data is already on
disk. Avoid repeating the save. Ask your agent to validate the record and
rebuild progress after resolving the warning.

</details>

## Limits

- We haven't established how well people retain what they learn with Grasp
  over several weeks. The review gaps of 2, 7, 21 and 60 days are starting values.
- The tutor can misjudge an open answer or how much help it gave. Check
  the recorded attempts if a grade surprises you.
- There is no automatic backup or sync between machines.

## Related work

[Jane Street's Socratic Tutor](https://github.com/janestreet/agent_skills/tree/master/socratic-tutor)
also teaches by asking questions. It places you with a short diagnostic,
tracks each subskill on levels 0 to 5 and re-tests earlier ones during a
course. To carry on in a new chat, you paste a summary it gives you. Grasp
keeps a dated record on your machine, so a fresh chat days later knows what
is due.

A single instruction such as “quiz me and don't give me the answer” also
works for one sitting. Grasp adds a record that outlives the chat, review
dates set by a script and a check on the answer key.

## Development

Grasp uses the [MIT license](LICENSE). See [Contributing](CONTRIBUTING.md)
for how to report a bug, try changes in a temporary record and send a pull request.

```sh
python3 -m unittest discover -s tests
```
