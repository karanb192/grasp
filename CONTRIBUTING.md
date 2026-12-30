# Contributing to Grasp

Start with a task a learner wants to do. A useful bug report shows the
question, the learner's answer, what the tutor did next and what you expected.
Use a made-up example that reproduces the problem. Keep personal records,
private sources and chat transcripts out of issues and pull requests.

If the problem could expose data or let someone change files outside the
learning record, [report it privately](SECURITY.md).

## Find the right place to change

- [The learning model](skills/grasp/references/model.md) explains how the
  learner's goal determines what counts as success.
- [The tutor instructions](skills/grasp/SKILL.md) decide what to ask, how to
  help and when to grade an answer.
- [The item format](skills/grasp/references/items.md) describes what makes
  an answer checkable.
- [The Python script](skills/grasp/scripts/grasp.py) stores the record and
  calculates scores and review dates. It uses the standard library.
- The plugin manifests in `.claude-plugin`, `.codex-plugin` and
  `.agents/plugins` package that same skill folder for Claude Code and Codex.
  Keep their names and versions in step.

## Run the tests

From the repository root on macOS or Linux, use Python 3.9 or newer.

```sh
python3 -m unittest discover -s tests
```

The tests create temporary records. You can also try the script by hand in
an isolated folder. The parentheses keep the setting local to these commands.

```sh
(
  set -e
  GRASP_HOME=$(mktemp -d)
  export GRASP_HOME
  python3 skills/grasp/scripts/grasp.py home
  python3 skills/grasp/scripts/grasp.py validate
)
```

## Send a pull request

Work on a branch and describe the change from the learner's point of view.
For a script fix, include a regression test that fails before the fix. For a
teaching change, show a short fictional exchange and explain what the tutor
should learn from the answer. Label any illustrative output.

List the checks you ran and what remains untested. If a change affects stored
data, explain how existing records will work and how you checked that.
Update the README when the instructions a learner follows change.
