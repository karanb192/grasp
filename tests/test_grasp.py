import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "grasp" / "scripts" / "grasp.py"


def item(idea, quality, **changes):
    row = {
        "idea": idea,
        "quality": quality,
        "technique": "practice-case",
        "question": "1,000 at 10% a year, interest added yearly. How much after 2 years?",
        "answer": "1,210",
        "rule": "Says 1,210, or says more than 1,200 because the second year earns interest on 1,100.",
        "source": "worked out by the script",
        "check": {"kind": "computed", "expr": "round(1000 * 1.1 ** 2)", "expect": 1210},
    }
    row.update(changes)
    return row


class GraspTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.day = "2026-12-03"

    def run_cli(self, *args, stdin=None, ok=True):
        env = dict(os.environ, GRASP_HOME=self.home.name, GRASP_TODAY=self.day)
        done = subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True, env=env)
        if ok:
            self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        return done

    def add(self, *items, ok=True):
        return self.run_cli("add", "compound interest", stdin="\n".join(json.dumps(i) for i in items), ok=ok)

    def session(self, command="check"):
        return self.run_cli("start", command, "compound interest").stdout.strip()

    def test_first_check_gives_a_card_and_a_later_date(self):
        self.add(item("growth on growth", "understanding"), item("monthly versus yearly", "application"),
                 item("monthly versus yearly", "judgment"))
        session = self.session()
        self.run_cli("record", session, "compound-interest-1", "got", "--sure", "yes", "--note", "1,210")
        self.run_cli("record", session, "compound-interest-2", "missed", "--sure", "yes")
        self.run_cli("record", session, "compound-interest-3", "got", "--sure", "no")
        card = self.run_cli("card", session).stdout
        self.assertIn("you were sure of   2 of 3", card)
        self.assertIn("you got            2 of 3", card)
        self.assertIn("sure and wrong: 1", card)
        self.assertIn("right but not sure: 1", card)
        self.assertIn("not tested today: retention", card)
        self.assertIn("next test: 5 Dec 2026", card)
        self.assertIn("Nothing is due today", self.run_cli("due").stdout)
        self.assertTrue((Path(self.home.name) / "PROGRESS.md").exists())

    def test_a_pass_after_a_delay_widens_the_gap_and_a_miss_resets_it(self):
        self.add(item("growth on growth", "understanding"), item("growth on growth", "application"))
        first = self.session()
        self.run_cli("record", first, "compound-interest-1", "got", "--sure", "yes")
        self.day = "2026-12-05"
        due = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual([row["idea"] for row in due], ["growth-on-growth"])
        self.assertEqual(due[0]["unused_items"], ["compound-interest-2"])
        second = self.session("review")
        out = self.run_cli("record", second, "compound-interest-2", "got", "--sure", "yes").stdout
        self.assertIn("2026-12-12", out)
        self.assertNotIn("not tested today: retention", self.run_cli("card", second).stdout)
        self.day = "2026-12-12"
        third = self.session("review")
        out = self.run_cli("record", third, "compound-interest-1", "missed", "--sure", "yes").stdout
        self.assertIn("2026-12-14", out)
        progress = self.run_cli("progress").stdout
        self.assertIn("| retention | 1 of 2 after a delay |", progress)
        self.assertIn("When you were sure: right 2 of 3.", progress)

    def test_practice_on_the_same_day_is_not_a_delayed_test(self):
        self.add(item("growth on growth", "understanding"))
        session = self.session("learn")
        self.run_cli("record", session, "compound-interest-1", "missed", "--sure", "no")
        self.run_cli("record", session, "compound-interest-1", "got", "--sure", "yes")
        self.assertIn("| retention | not tested: needs a delay |", self.run_cli("progress").stdout)

    def test_an_item_without_a_rule_is_refused_and_nothing_is_stored(self):
        done = self.add(item("growth on growth", "understanding"), item("x", "understanding", rule=" "), ok=False)
        self.assertEqual(done.returncode, 2)
        self.assertIn("missing rule", done.stderr)
        self.assertFalse((Path(self.home.name) / "subjects" / "compound-interest" / "items.jsonl").exists())

    def test_a_wrong_answer_key_is_caught_by_working_it_out(self):
        bad = item("growth on growth", "understanding", check={"kind": "computed", "expr": "1000 * 1.1 ** 2", "expect": 1200})
        done = self.add(bad, ok=False)
        self.assertIn("computed check failed", done.stderr)

    def test_a_check_cannot_run_code(self):
        bad = item("x", "understanding", check={"kind": "computed", "expr": "__import__('os').getcwd()", "expect": 1})
        self.assertIn("only numbers", self.add(bad, ok=False).stderr)

    def test_retention_cannot_be_tagged_on_an_item(self):
        done = self.add(item("x", "retention"), ok=False)
        self.assertIn("read from the log", done.stderr)

    def test_an_unchecked_key_is_stored_and_flagged_on_the_card(self):
        self.add(item("why start early", "articulation", technique="teach-back", check={"kind": "none"}))
        session = self.session()
        self.run_cli("record", session, "compound-interest-1", "got", "--sure", "yes")
        self.assertIn("1 of 1 answer keys had no independent check", self.run_cli("card", session).stdout)

    def test_a_saved_idea_with_no_attempt_comes_due_after_the_first_gap(self):
        self.add(item("rule of 72", "recall", technique="retrieval"))
        self.assertIn("Nothing is due today. Next test: 5 Dec 2026.", self.run_cli("due").stdout)
        self.assertIn("1 saved idea waiting for a first test.", self.run_cli("progress").stdout)
        self.day = "2026-12-05"
        due = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual(due[0]["unused_items"], ["compound-interest-1"])
        session = self.session("review")
        out = self.run_cli("record", session, "compound-interest-1", "got", "--sure", "no").stdout
        self.assertIn("2026-12-12", out)
        self.assertIn("| retention | 1 of 1 after a delay |", self.run_cli("progress").stdout)

    def test_the_target_is_kept_and_shown_on_the_card(self):
        self.add(item("growth on growth", "understanding"))
        session = self.run_cli("start", "check", "compound interest", "--target", "compare two loan offers").stdout.strip()
        self.run_cli("record", session, "compound-interest-1", "got", "--sure", "yes")
        card = self.run_cli("card", session).stdout
        self.assertIn("target: compare two loan offers", card)
        self.assertIn("To take it, say: review", card)

    def test_validate_reports_a_log_line_for_an_unknown_item(self):
        self.add(item("growth on growth", "understanding"))
        session = self.session()
        self.run_cli("record", session, "compound-interest-1", "got", "--sure", "yes")
        self.assertIn("ok: 1 items, 1 attempts", self.run_cli("validate").stdout)
        with (Path(self.home.name) / "log.jsonl").open("a") as handle:
            handle.write(json.dumps({"type": "attempt", "session": session, "item": "nope", "result": "got"}) + "\n")
        done = self.run_cli("validate", ok=False)
        self.assertEqual(done.returncode, 1)
        self.assertIn("unknown item 'nope'", done.stdout)


if __name__ == "__main__":
    unittest.main()
