import json
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "grasp"
SCRIPT = SKILL / "scripts" / "grasp.py"


def example_set():
    """The example items in the reference, exactly as an agent would copy them."""
    block = (SKILL / "references" / "items.md").read_text().split("## An example set")[1].split("```")[1]
    return [json.loads(line) for line in block.splitlines() if line.strip()]


def item(idea, quality, **changes):
    row = {
        "idea": idea,
        "quality": quality,
        "technique": "practice-case",
        "question": "1,000 at 10% a year, interest added yearly. How much after 2 years?",
        "answer": "{value}",
        "rule": "Says {value}, or says more than 1,200 because the second year earns interest on 1,100.",
        "source": "worked out by the script",
        "check": {"kind": "computed", "expr": "round(1000 * 1.1 ** 2)", "expect": 1210},
    }
    row.update(changes)
    return row


class Base(unittest.TestCase):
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

    def add(self, *items, ok=True, subject="compound interest", met=False):
        args = ["add", subject] + (["--met"] if met else [])
        return self.run_cli(*args, stdin="\n".join(json.dumps(i) for i in items), ok=ok)

    def session(self, command="check", subject="compound interest"):
        return self.run_cli("start", command, subject).stdout.strip()

    def record(self, session, number, result, sure="yes", *more, ok=True):
        return self.run_cli("record", session, f"compound-interest-{number}", result, "--sure", sure, *more, ok=ok)

    def items_file(self, subject="compound-interest"):
        return Path(self.home.name) / "subjects" / subject / "items.jsonl"


class ExportTest(Base):
    def setUp(self):
        super().setUp()
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.deck = Path(output.name) / "review.html"

    def export(self, *scope, ok=True):
        return self.run_cli("export", *scope, "--output", str(self.deck), ok=ok)

    def saved_files(self):
        root = Path(self.home.name)
        return {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}

    def test_unfinished_session_uses_first_attempt_order_and_only_saved_keys(self):
        sid = self.session("learn")
        self.add(item("fees", "judgment", question="First saved?"),
                 item("growth", "application", question="First asked?"),
                 item("rates", "understanding", question="Never asked?"))
        self.record(sid, 2, "missed", "yes", "--note", "private note")
        self.record(sid, 1, "got")
        self.record(sid, 2, "got")
        before = self.saved_files()
        self.export("--session", sid)
        original = self.deck.read_bytes()
        page = original.decode("utf-8")
        self.assertLess(page.index("First asked?"), page.index("First saved?"))
        self.assertEqual(page.count("First asked?"), 1)
        self.assertEqual(page.count("1,210"), 2)
        for private in ("Never asked?", "private note", "worked out by the script", sid, self.home.name):
            self.assertNotIn(private, page)
        self.day = "2027-01-01"
        self.deck = self.deck.with_name("another.html")
        self.export("--session", sid)
        self.assertEqual(self.deck.read_bytes(), original)
        self.assertEqual(self.saved_files(), before)

    def test_subject_and_all_include_saved_items_without_attempts(self):
        self.add(item("rates", "recall", question="Interest?"), met=True)
        self.add(item("gears", "recall", question="Gear ratio?"), subject="Bikes")
        self.export("--subject", "Compound Interest")
        page = self.deck.read_text(encoding="utf-8")
        self.assertIn("Interest?", page)
        self.assertNotIn("Gear ratio?", page)
        self.deck = self.deck.with_name("all.html")
        self.export("--all")
        page = self.deck.read_text(encoding="utf-8")
        self.assertIn("Gear ratio?", page)
        self.assertIn("Interest?", page)

    def test_offline_deck_reveals_literal_text_then_links_to_next_question(self):
        self.add(item("one", "recall", question="π < 4 & 5?", answer="{value} </div><script>"),
                 item("two", "recall", question="Second?"))
        self.export("--all")
        page = self.deck.read_text(encoding="utf-8")
        self.assertIn("π &lt; 4 &amp; 5?", page)
        self.assertIn("1,210 &lt;/div&gt;&lt;script&gt;", page)
        self.assertIn('href="#answer-1">Reveal answer', page)
        self.assertIn('id="answer-1"', page)
        self.assertIn('href="#card-2">Next card', page)
        self.assertIn('href="#card-1">Start again', page)
        self.assertNotRegex(page, r"<script|https?://|src=")

    def test_no_cards_explains_what_to_save_without_creating_a_record_or_deck(self):
        empty = self.export("--all", ok=False)
        self.assertNotEqual(empty.returncode, 0)
        self.assertIn("question and answer", empty.stderr)
        self.assertEqual(list(Path(self.home.name).iterdir()), [])
        Path(self.home.name).rmdir()
        self.assertIn("question and answer", self.export("--all", ok=False).stderr)
        self.assertFalse(Path(self.home.name).exists())
        sid = self.session("learn")
        self.add(item("growth", "judgment"))
        before = self.saved_files()
        self.assertIn("attempt", self.export("--session", sid, ok=False).stderr)
        self.assertIn("question and answer", self.export("--subject", "missing", ok=False).stderr)
        self.assertEqual(self.saved_files(), before)
        self.assertFalse(self.deck.exists())

    def test_export_never_overwrites_a_file_or_writes_inside_the_record(self):
        self.add(item("fees", "judgment"))
        self.deck.write_text("mine")
        self.assertIn("already exists", self.export("--all", ok=False).stderr)
        self.assertEqual(self.deck.read_text(), "mine")
        self.deck = Path(self.home.name) / "review.html"
        self.assertIn("outside", self.export("--all", ok=False).stderr)
        self.assertFalse(self.deck.exists())

    def test_export_skips_incomplete_pairs_and_never_follows_linked_items(self):
        self.add(item("fees", "judgment", question="Missing key?"))
        row = json.loads(self.items_file().read_text())
        row["answer"] = "   "
        self.items_file().write_text("null\n" + json.dumps(row) + "\n")
        external = self.deck.with_name("external.jsonl")
        external.write_text(json.dumps(dict(row, answer="private", id="other-1", subject="other")))
        linked = self.items_file("other")
        linked.parent.mkdir()
        linked.symlink_to(external)
        self.assertIn("question and answer", self.export("--all", ok=False).stderr)
        self.assertFalse(self.deck.exists())


class GraspTest(Base):
    def test_reason_keeps_stated_confidence_unless_the_learner_updates_it(self):
        self.add(item("growth", "judgment"))
        sid = self.session()
        args = ("record", sid, "compound-interest-1", "missed", "--initial", "1200",
                "--initial-sure", "yes", "--reason", "same interest both years")
        self.run_cli(*args)
        self.assertIn("sure and wrong: 1", self.run_cli("card", sid).stdout)
        self.run_cli(*args, "--sure", "no")
        self.assertIn("you were sure of   1 of 2", self.run_cli("card", sid).stdout)

    def test_easier_miss_resets_the_goal_but_easier_pass_cannot_extend_it(self):
        self.add(item("growth", "application"), item("growth", "judgment"))
        def check():
            return self.run_cli("start", "check", "compound interest", "--target", "compare loans",
                                "--quality", "application").stdout.strip()
        def due():
            return json.loads(self.run_cli("due", "--all", "--json").stdout)["due"][0]
        self.record(check(), 1, "got")
        self.day = "2026-12-05"
        self.record(self.session("review"), 1, "got")
        self.day = "2026-12-06"
        sid = check()
        self.record(sid, 2, "got")
        self.assertEqual(due()["due"], "2026-12-12")
        self.record(sid, 2, "missed")
        self.assertEqual((due()["quality"], due()["due"]), ("application", "2026-12-08"))
        self.assertEqual(due()["last_item"], "compound-interest-2")
        self.assertIn("| retention | 1 of 1", self.run_cli("progress").stdout)

    def test_new_ability_does_not_inherit_delayed_passes(self):
        self.add(item("growth", "understanding"), item("growth", "application"))
        start = ("start", "learn", "compound interest")
        first = self.run_cli(*start, "--target", "predict", "--quality", "understanding").stdout.strip()
        self.record(first, 1, "got")
        self.day = "2026-12-05"
        self.record(self.session("review"), 1, "got")
        self.day = "2026-12-12"
        new = self.run_cli(*start, "--target", "compare", "--quality", "application").stdout.strip()
        self.record(new, 2, "got")
        due = json.loads(self.run_cli("due", "--all", "--json").stdout)["due"][0]
        self.assertEqual((due["passes_after_delay"], due["due"]), (0, "2026-12-14"))
        self.assertIn("not tested today: retention", self.run_cli("card", new).stdout)

    def test_completing_a_different_goal_keeps_the_original_task(self):
        self.add(item("growth", "understanding"), item("growth", "application"))
        start = ("start", "learn", "compound interest", "--target")
        first = self.run_cli(*start, "compare offers", "--quality", "application").stdout.strip()
        self.run_cli("finish", first, "--next", "include fees")
        second = self.run_cli(*start, "predict growth", "--quality", "understanding").stdout.strip()
        self.record(second, 1, "got")
        self.run_cli("finish", second, "--complete")
        pending, = json.loads(self.run_cli("resume", "compound interest").stdout)
        self.assertEqual((pending["next"], pending["quality"]), ("include fees", "application"))
        final = self.run_cli(*start, pending["target"], "--quality", pending["quality"]).stdout.strip()
        self.record(final, 2, "got")
        self.run_cli("finish", final, "--complete")
        self.assertEqual(json.loads(self.run_cli("resume").stdout), [])

    def test_a_neutral_request_for_a_reason_keeps_the_choice_unaided(self):
        self.add(item("growth", "application"))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        lesson = self.session("learn")
        args = ("--initial", "1210", "--reason", "interest on 1100")
        for bad in (("--reason", "why"), args + ("--prompted",), args + ("--final", "1200")):
            self.assertIn("--reason", self.record(lesson, 1, "got", "yes", *bad, ok=False).stderr)
        self.record(lesson, 1, "got", "yes", *args)
        self.run_cli("finish", lesson, "--complete")
        self.assertIn("without a prompt: 1 of 1 correct", self.run_cli("card", lesson, "--brief").stdout)
        self.assertIn("interest on 1100 (sure) reason without a hint", self.run_cli("card", lesson).stdout)
        self.assertIn("| retention | 1 of 1", self.run_cli("progress").stdout)
        self.run_cli("validate")

    def test_confirmed_miss_even_with_help_resets_spacing_without_testing_retention(self):
        self.add(item("growth", "application"))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        self.record(self.session("review"), 1, "got")
        self.day = "2026-12-06"
        self.record(self.session("review"), 1, "missed", "yes", "--prompted")
        due = json.loads(self.run_cli("due", "--all", "--json").stdout)["due"][0]
        self.assertEqual((due["passes_after_delay"], due["due"]), (0, "2026-12-08"))
        self.assertIn("| retention | 1 of 1", self.run_cli("progress").stdout)

    def test_goal_survives_simpler_practice_in_any_session(self):
        self.add(item("growth", "application"), item("growth", "understanding"))
        goal = ("compound interest", "--target", "compare loans", "--quality", "application")
        def queue():
            return json.loads(self.run_cli("due", "--all", "--json").stdout)["due"][0]
        start = self.run_cli("start", "check", *goal).stdout.strip()
        self.record(start, 2, "got")
        self.assertEqual(queue()["due"], "2026-12-05")
        self.assertEqual(queue()["unused_items"], ["compound-interest-1"])
        self.record(start, 1, "missed")
        self.record(start, 2, "got")
        self.assertEqual(queue()["quality"], "application")
        self.day = "2026-12-05"
        for command in ("check", "learn"):
            sid = self.run_cli("start", command, *goal).stdout.strip()
            self.record(sid, 2, "got")
            self.assertEqual(queue()["due"], "2026-12-05")
            self.day = "2026-12-06"
        self.assertIn("use --next", self.run_cli("finish", sid, "--complete", ok=False).stderr)
        self.assertIn("| retention | not tested", self.run_cli("progress").stdout)
        self.day = "2026-12-07"
        self.record(sid, 1, "got")
        self.run_cli("finish", sid, "--complete")
        self.assertEqual(queue()["passes_after_delay"], 1)
        self.assertIn("| retention | 1 of 1", self.run_cli("progress").stdout)
        self.run_cli("validate")

    def test_review_credits_an_explanation_without_claiming_application_retention(self):
        self.add(item("growth", "application"), item("growth", "articulation"),
                 item("growth", "application"))
        lesson = self.run_cli("start", "learn", "compound interest", "--target", "compare offers").stdout.strip()
        self.record(lesson, 1, "got")
        self.day = "2026-12-05"
        due = json.loads(self.run_cli("due", "--json").stdout)["due"][0]
        self.assertEqual(due["unused_items"], ["compound-interest-3"])
        review = self.session("review")
        self.record(review, 2, "got")
        self.assertIn("not tested today: retention", self.run_cli("card", review).stdout)
        gap = "outside retention: growth tested articulation instead of application"
        self.assertIn(gap, self.run_cli("card", review, "--brief").stdout)
        progress = self.run_cli("progress").stdout
        self.assertIn("| articulation | without a prompt: 1 of 1 correct", progress)
        self.assertIn("| retention | not tested", progress)
        self.day = "2026-12-06"
        self.record(self.session("review"), 3, "got")
        self.assertIn("| retention | 1 of 1 after a delay |", self.run_cli("progress").stdout)
        self.assertIn(gap, self.run_cli("card", review, "--brief").stdout)

    def test_a_warm_up_cannot_substitute_for_the_final_task(self):
        self.add(item("growth", "understanding"), item("fees", "application"))
        lesson = self.session("learn")
        self.record(lesson, 1, "got")
        self.record(lesson, 2, "got", "yes", "--prompted")
        self.assertIn("use --next", self.run_cli("finish", lesson, "--complete", ok=False).stderr)
        self.record(lesson, 2, "got")
        self.run_cli("finish", lesson, "--complete")
        self.assertIn("target met", self.run_cli("card", lesson, "--brief").stdout)
        self.run_cli("dispute", lesson, "compound-interest-2", "--note", "missing fee")
        self.assertNotIn("target met", self.run_cli("card", lesson, "--brief").stdout)
        self.assertTrue(json.loads(self.run_cli("resume").stdout))

    def test_brief_card_keeps_evidence_and_resume_separate(self):
        self.add(item("growth", "application"), item("rates", "judgment", check={"kind": "none"}))
        session = self.session("learn")
        self.record(session, 1, "got", "yes", "--initial", "1200", "--final", "1210")
        self.record(session, 2, "missed")
        self.record(session, 1, "unresolved", "no", "--note", "unclear")
        self.run_cli("finish", session, "--next", "compare two new offers")
        self.session("review")
        short = self.run_cli("card", session, "--brief").stdout
        self.assertEqual(short.splitlines(), [
            "without a prompt: no confirmed attempts · after a prompt: 1 of 1 correct",
            "outside scores: 1 provisional, 1 unresolved",
            "continue: compare two new offers",
            "review: 5 Dec 2026",
        ])
        self.assertEqual(self.run_cli("card", "--brief").stdout, short)
        self.assertIn("1200 (unstated) -> 1210 (sure)", self.run_cli("card").stdout)

    def test_brief_card_with_no_score_does_not_claim_a_miss(self):
        self.assertIn("no recorded attempts", self.run_cli("card", "--brief", ok=False).stderr)
        self.add(item("growth", "application", check={"kind": "none"}))
        self.record(self.session(), 1, "missed")
        self.assertEqual(self.run_cli("card", "--brief").stdout.splitlines(), [
            "without a prompt: no confirmed attempts",
            "outside scores: 1 provisional, 0 unresolved",
            "review: 5 Dec 2026",
        ])

    def test_saved_question_hides_the_key_until_reveal(self):
        first = item("growth", "application")
        self.add(first, item("fees", "judgment", question="Second question"), met=True)
        args = ("item", "compound-interest-1")
        self.assertEqual(self.run_cli(*args).stdout, first["question"] + "\n")
        revealed = json.loads(self.run_cli(*args, "--reveal").stdout)
        self.assertEqual(revealed["answer"], "1,210")
        self.assertEqual(revealed["id"], args[1])
        self.assertIn("no item", self.run_cli("item", "absent", ok=False).stderr)
        self.assertIn("0 attempts", self.run_cli("validate").stdout)

    def test_review_follows_the_latest_practice_until_a_checked_case_sets_the_task(self):
        self.add(item("growth", "articulation", check={"kind": "none"}),
                 item("growth", "application", check={"kind": "none"}), item("growth", "application"))
        session = self.run_cli("start", "learn", "compound interest", "--target", "choose a loan").stdout.strip()
        self.record(session, 1, "got")
        self.record(session, 2, "got")
        def due():
            return json.loads(self.run_cli("due", "--all", "--json").stdout)["due"][0]
        self.assertEqual(due()["quality"], "application")
        self.record(session, 3, "got")
        self.record(session, 1, "got")
        self.assertEqual(due()["quality"], "application")

    def test_an_unconfirmed_grade_cannot_close_a_lesson(self):
        self.add(item("growth", "application", check={"kind": "none"}), item("growth", "application"))
        session = self.session("learn")
        self.record(session, 1, "got")
        self.assertIn("use --next", self.run_cli("finish", session, "--complete", ok=False).stderr)
        self.record(session, 2, "got")
        self.run_cli("finish", session, "--complete")
        self.run_cli("dispute", session, "compound-interest-2", "--note", "units unclear")
        card = self.run_cli("card", session).stdout
        self.assertNotIn("target met", card)
        self.assertIn("attempts: 2   confirmed grades: 0", card)
        self.assertTrue(json.loads(self.run_cli("resume").stdout))
        self.assertIn("already", self.run_cli("finish", session, "--next", "retry", ok=False).stderr)
        self.run_cli("validate")

    def test_self_correction_counts_once_without_proving_retention(self):
        self.add(item("growth", "application"))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        session = self.session("review")
        self.run_cli("record", session, "compound-interest-1", "got", "--initial", "1200",
                     "--initial-sure", "yes", "--final", "1210", "--sure", "no")
        card = self.run_cli("card", session).stdout
        self.assertIn("1200 (sure) -> 1210 (unsure) after a prompt", card)
        self.assertIn("after a prompt: 1 of 1 correct", card)
        self.assertIn("retention needs a later unaided try", card)
        self.assertNotIn("sure and wrong", card)
        self.assertIn("2 attempts", self.run_cli("validate").stdout)
        self.assertIn("passes_after_delay", self.run_cli("due", "--json").stdout)
        self.assertIn("| retention | not tested", self.run_cli("progress").stdout)

    def test_hint_before_any_answer_cannot_close_a_goal_or_count_for_retention(self):
        self.add(item("growth", "application"))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        session = self.session("learn")
        self.record(session, 1, "got", "yes", "--prompted")
        self.assertIn("use --next", self.run_cli("finish", session, "--complete", ok=False).stderr)
        self.assertIn("without a prompt: no confirmed attempts", self.run_cli("card", session).stdout)
        self.assertTrue(json.loads(self.run_cli("due", "--json").stdout)["due"][0]["needs_check"])
        self.assertIn("| retention | not tested", self.run_cli("progress").stdout)
        self.run_cli("validate")

    def test_separate_prompted_and_unaided_scores_across_views(self):
        self.add(item("growth", "application"))
        session = self.session("learn")
        self.record(session, 1, "missed")
        self.record(session, 1, "got", "yes", "--initial", "1200", "--final", "1210")
        expected = "without a prompt: 0 of 1 correct · after a prompt: 1 of 1 correct"
        self.assertIn(expected, self.run_cli("card", session).stdout)
        progress = self.run_cli("progress").stdout
        self.assertIn(f"| application | {expected} | got it after a prompt", progress)
        self.assertIn("When you were sure, " + expected, progress)
        self.assertIn("use --next", self.run_cli("finish", session, "--complete", ok=False).stderr)
        self.run_cli("dispute", session, "compound-interest-1", "--note", "unclear")
        self.assertNotIn("after a prompt:", self.run_cli("progress").stdout)

    def test_follow_up_needs_both_stages_and_never_inherits_confidence(self):
        self.add(item("growth", "application"))
        session = self.session("learn")
        args = ("record", session, "compound-interest-1", "got", "--initial-sure", "yes")
        for extra in ([], ["--initial", "1200"], ["--final", "1210"]):
            self.assertIn("both", self.run_cli(*args, *extra, ok=False).stderr)
        self.run_cli(*args, "--initial", "1200", "--final", "1210")
        self.assertIn("1210 (unstated)", self.run_cli("card", session).stdout)
        self.assertIn("1 attempts", self.run_cli("validate").stdout)

    def test_continue_a_lesson_and_review_its_practice_separately(self):
        self.add(item("growth", "application"), item("growth", "articulation"))
        start = ("start", "learn", "compound interest", "--target", "compare offers")
        lesson = self.run_cli(*start).stdout.strip()
        self.record(lesson, 1, "got")
        self.run_cli("finish", lesson, "--next", "choose a loan with fees")
        pending = json.loads(self.run_cli("resume", "Compound Interest").stdout)
        self.assertEqual(pending, [{"subject": "compound interest", "target": "compare offers",
                                    "next": "choose a loan with fees"}])
        card = self.run_cli("card", lesson).stdout
        self.assertIn("continue compound interest: choose a loan with fees", card)
        self.assertIn("review practice: growth", card)
        self.day = "2026-12-05"
        review = self.session("review")
        self.record(review, 2, "got")
        due = json.loads(self.run_cli("due", "--json").stdout)["due"][0]
        self.assertEqual((due["quality"], due["target"]), ("application", "compare offers"))
        self.assertEqual(json.loads(self.run_cli("resume").stdout), pending)
        new = self.run_cli(*start).stdout.strip()
        self.record(new, 1, "got")
        self.run_cli("finish", new, "--complete")
        self.assertEqual(json.loads(self.run_cli("resume").stdout), [])
        self.assertIn("target met", self.run_cli("card", new).stdout)
        self.run_cli("validate")

    def test_older_goals_and_early_stops(self):
        sid = self.run_cli("start", "learn", "C++", "--target", "write a loop").stdout.strip()
        self.assertEqual(json.loads(self.run_cli("resume", "C++").stdout),
                         [{"subject": "C++", "target": "write a loop"}])
        self.assertEqual(json.loads(self.run_cli("resume", "C").stdout), [])
        self.assertNotEqual(self.run_cli("finish", sid, "--complete", ok=False).returncode, 0)
        self.run_cli("finish", sid, "--next", "count upward")
        self.assertNotEqual(self.run_cli("finish", sid, "--next", "replace", ok=False).returncode, 0)
        self.assertNotEqual(self.run_cli("finish", self.session(), "--next", "task", ok=False).returncode, 0)
        self.run_cli("validate")

    def test_silence_is_neither_sure_nor_unsure(self):
        self.add(item("growth", "application"))
        session = self.session()
        self.run_cli("record", session, "compound-interest-1", "got")
        self.record(session, 1, "missed", "unstated")
        card = self.run_cli("card", session).stdout
        self.assertIn("confidence unstated on 2", card)
        self.assertIn("without a prompt: 1 of 2 correct", card)
        self.assertNotIn("sure", card)
        self.record(session, 1, "missed", "yes")
        self.record(session, 1, "got", "no")
        card = self.run_cli("card", session).stdout
        self.assertIn("you were sure of   1 of 2", card)
        self.assertIn("without a prompt: 2 of 4 correct", card)
        progress = self.run_cli("progress").stdout
        self.assertIn("When you were sure, without a prompt: 0 of 1 correct.", progress)
        self.assertIn("When you were not sure, without a prompt: 1 of 1 correct.", progress)
        self.run_cli("validate")

    def test_doubtful_grades_leave_an_existing_review_alone(self):
        self.add(item("growth", "application"), item("growth", "application", check={"kind": "none"}))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        self.record(self.session("review"), 1, "got")
        self.day = "2026-12-12"
        session = self.session("review")
        self.record(session, 2, "missed")
        self.record(session, 1, "unresolved", "yes", "--note", "ambiguous units")
        due = json.loads(self.run_cli("due", "--json").stdout)["due"][0]
        self.assertEqual((due["due"], due["passes_after_delay"], due["needs_check"]), (self.day, 1, True))
        card = self.run_cli("card", session).stdout
        self.assertIn("unresolved", card)
        self.assertNotIn("sure and wrong", card)
        self.assertIn("When you were sure, without a prompt: 2 of 2 correct.", self.run_cli("progress").stdout)
        self.run_cli("validate")

    def test_dispute_retracts_a_grade_without_adding_an_attempt(self):
        self.add(item("growth", "application"))
        session = self.session()
        self.record(session, 1, "missed")
        self.run_cli("dispute", session, "compound-interest-1", "--note", "two readings")
        card = self.run_cli("card", session).stdout
        self.assertIn("two readings", card)
        self.assertNotIn("missed", card)
        self.assertIn("1 attempts", self.run_cli("validate").stdout)
        self.assertIn("5 Dec 2026", card)

    def test_first_check_gives_a_card_and_a_later_date(self):
        self.add(item("growth on growth", "understanding"), item("monthly versus yearly", "application"),
                 item("monthly versus yearly", "judgment"))
        session = self.session()
        self.record(session, 1, "got", "yes", "--note", "1,210")
        self.record(session, 2, "missed")
        self.record(session, 3, "got", "no")
        card = self.run_cli("card", session).stdout
        self.assertIn("you were sure of   2 of 3", card)
        self.assertIn("without a prompt: 2 of 3 correct", card)
        self.assertIn("sure and wrong: 1", card)
        self.assertIn("right but not sure: 1", card)
        self.assertIn("not tested today: retention", card)
        self.assertIn("next test: 5 Dec 2026", card)
        self.assertIn("Nothing is due today", self.run_cli("due").stdout)
        self.assertTrue((Path(self.home.name) / "PROGRESS.md").exists())

    def test_the_reference_example_set_is_accepted_and_opens_with_a_judgment_pair(self):
        rows = example_set()
        self.add(*rows)
        first, second, third = rows[:3]
        # The model's judgment test is two similar cases; a changed detail is not a new surface.
        self.assertEqual((first["quality"], second["quality"]), ("judgment", "judgment"))
        self.assertEqual(first["idea"], second["idea"])
        self.assertEqual(third["quality"], "application")
        for row in rows:
            if "says" in row["rule"].lower():
                self.assertRegex(row["question"].lower(), r"what decides|why|how do you know|tell")

    def test_the_readme_card_is_what_the_script_prints_for_that_session(self):
        rows = example_set()
        check = self.run_cli("start", "check", "compound interest", "--target", "compare two loan offers").stdout.strip()
        self.add(*rows[:2])
        self.record(check, 1, "got", "yes", "--note", "picked B, gave the reason")
        self.record(check, 2, "missed", "yes", "--note", "picked B again")
        self.add(*rows[2:])
        self.record(check, 3, "got", "no", "--note", "picked A, worked out 11,268")
        self.record(check, 4, "got", "yes", "--note", "said 1,210")
        self.record(check, 5, "got", "yes", "--note", "clear, no jargon")
        readme = (SKILL.parents[1] / "README.md").read_text()
        shown = readme.split("```\ncompound interest")[1].split("```")[0]
        self.assertEqual("compound interest" + shown, self.run_cli("card", check).stdout)

    def test_a_check_that_stops_after_the_opening_pair_still_gives_a_card(self):
        self.add(*example_set())
        check = self.session()
        self.record(check, 1, "got", "yes", "--note", "picked B, gave the reason")
        self.record(check, 2, "missed", "yes", "--note", "picked B again")
        card = self.run_cli("card", check).stdout
        self.assertIn("without a prompt: 1 of 2 correct", card)
        self.assertIn("sure and wrong: 1", card)
        self.assertIn("application", card.split("not tested today:")[1])
        learn = self.session("learn")
        self.record(learn, 3, "got", "no")
        progress = self.run_cli("progress").stdout
        self.assertIn("| judgment | without a prompt: 1 of 2 correct | missed on 2026-12-03 |", progress)
        self.assertIn("| application | without a prompt: 1 of 1 correct | got it on 2026-12-03 |", progress)

    def test_a_pass_after_a_delay_widens_the_gap_and_a_miss_resets_it(self):
        self.add(item("growth on growth", "understanding"), item("growth on growth", "application"))
        first = self.session()
        self.record(first, 1, "got")
        self.day = "2026-12-05"
        due = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual([row["idea"] for row in due["due"]], ["growth-on-growth"])
        self.assertEqual(due["due"][0]["unused_items"], ["compound-interest-2"])
        second = self.session("review")
        self.assertIn("2026-12-12", self.record(second, 2, "got").stdout)
        self.assertNotIn("not tested today: retention", self.run_cli("card", second).stdout)
        self.day = "2026-12-12"
        third = self.session("review")
        self.assertIn("2026-12-14", self.record(third, 1, "missed").stdout)
        progress = self.run_cli("progress").stdout
        self.assertIn("| retention | 1 of 2 after a delay |", progress)
        self.assertIn("When you were sure, without a prompt: 2 of 3 correct.", progress)

    def test_a_miss_on_the_same_day_as_a_delayed_pass_takes_the_longer_gap_back(self):
        self.add(item("growth on growth", "understanding"))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        review = self.session("review")
        self.assertIn("2026-12-12", self.record(review, 1, "got").stdout)
        self.assertIn("2026-12-07", self.record(review, 1, "missed").stdout)

    def test_practice_on_the_same_day_is_not_a_delayed_test(self):
        self.add(item("growth on growth", "understanding"))
        session = self.session("learn")
        self.record(session, 1, "missed", "no")
        self.record(session, 1, "got")
        self.assertIn("| retention | not tested: needs a delayed, unaided try at the goal |", self.run_cli("progress").stdout)

    def test_a_question_that_was_prepared_but_never_asked_earns_no_retention(self):
        self.add(item("growth on growth", "understanding"), item("rule of 72", "recall", technique="retrieval"))
        self.record(self.session(), 1, "got")
        self.day = "2026-12-05"
        due = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual([row["idea"] for row in due["due"]], ["growth-on-growth"])
        review = self.session("review")
        self.record(review, 2, "got")
        self.assertIn("| retention | not tested: needs a delayed, unaided try at the goal |", self.run_cli("progress").stdout)

    def test_material_the_learner_kept_comes_due_after_the_first_gap(self):
        out = self.add(item("rule of 72", "recall", technique="retrieval"), met=True).stdout
        self.assertIn("next test of this material: 5 Dec 2026", out)
        self.assertTrue((Path(self.home.name) / "PROGRESS.md").exists())
        early = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual(early["due"], [])
        self.assertEqual(early["next_due"], "2026-12-05")
        self.assertIn("1 saved idea waiting for a first test.", self.run_cli("progress").stdout)
        self.day = "2026-12-05"
        due = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual(due["due"][0]["unused_items"], ["compound-interest-1"])
        self.assertIn("2026-12-12", self.record(self.session("review"), 1, "got", "no").stdout)
        self.assertIn("| retention | 1 of 1 after a delay |", self.run_cli("progress").stdout)

    def test_rereading_on_the_due_day_is_not_a_retention_test(self):
        self.add(item("rule of 72", "recall", technique="retrieval"), met=True)
        self.day = "2026-12-05"
        out = self.add(item("rule of 72", "understanding"), met=True).stdout
        self.assertIn("next test of this material: 7 Dec 2026", out)
        self.assertEqual(json.loads(self.run_cli("due", "--json").stdout)["due"], [])
        self.record(self.session("review"), 1, "got")
        self.assertIn("| retention | not tested: needs a delayed, unaided try at the goal |", self.run_cli("progress").stdout)

    def test_the_target_is_kept_and_shown_on_the_card(self):
        self.add(item("growth on growth", "understanding"))
        session = self.run_cli("start", "check", "compound interest", "--target", "compare two loan offers").stdout.strip()
        self.record(session, 1, "got")
        card = self.run_cli("card", session).stdout
        self.assertIn("target: compare two loan offers", card)
        self.assertIn("To take it, say: review", card)

    def test_an_item_without_a_rule_is_refused_and_nothing_is_stored(self):
        done = self.add(item("growth on growth", "understanding"), item("x", "understanding", rule=" "), ok=False)
        self.assertEqual(done.returncode, 2)
        self.assertIn("missing rule", done.stderr)
        self.assertFalse(self.items_file().exists())

    def test_a_batch_with_an_unusable_idea_name_stores_nothing(self):
        done = self.add(item("growth on growth", "understanding"), item("!!!", "understanding"), ok=False)
        self.assertIn("cannot make a name", done.stderr)
        self.assertFalse(self.items_file().exists())

    def test_a_wrong_answer_key_is_caught_by_working_it_out(self):
        bad = item("growth on growth", "understanding", check={"kind": "computed", "expr": "1000 * 1.1 ** 2", "expect": 1200})
        self.assertIn("computed check failed", self.add(bad, ok=False).stderr)

    def test_the_script_writes_the_computed_number_into_the_answer_and_the_rule(self):
        self.add(item("growth on growth", "understanding"))
        stored = json.loads(self.items_file().read_text())
        self.assertEqual(stored["answer"], "1,210")
        self.assertTrue(stored["rule"].startswith("Says 1,210,"))

    def test_a_computed_answer_written_by_hand_is_refused(self):
        bad = item("growth on growth", "understanding", answer="1,200")
        self.assertIn("must contain {value}", self.add(bad, ok=False).stderr)
        self.assertFalse(self.items_file().exists())

    def test_a_negative_result_keeps_its_sign(self):
        debt = {"kind": "computed", "expr": "2 - 5", "expect": -3}
        self.add(item("owing", "understanding", check=debt))
        self.assertEqual(json.loads(self.items_file().read_text())["answer"], "-3")
        self.assertIn("ok: 1 items", self.run_cli("validate").stdout)
        row = json.loads(self.items_file().read_text())
        row["check"] = {"kind": "computed", "expr": "5 - 2", "expect": 3}
        self.items_file().write_text(json.dumps(row) + "\n")
        self.assertIn("does not state the computed value 3", self.run_cli("validate", ok=False).stdout)

    def test_a_check_cannot_run_code(self):
        bad = item("x", "understanding", check={"kind": "computed", "expr": "__import__('os').getcwd()", "expect": 1})
        self.assertIn("only numbers", self.add(bad, ok=False).stderr)

    def test_retention_cannot_be_tagged_on_an_item(self):
        self.assertIn("read from the log", self.add(item("x", "retention"), ok=False).stderr)

    def test_an_unchecked_key_is_stored_and_flagged_on_the_card(self):
        self.add(item("why start early", "articulation", technique="teach-back", check={"kind": "none"}))
        session = self.session()
        self.record(session, 1, "got")
        self.assertIn("1 of 1 answer keys had no independent check", self.run_cli("card", session).stdout)

    def test_an_observable_check_counts_only_once_the_learner_has_looked(self):
        look = {"kind": "observable", "how": "Open a calculator and work out 1000 x 1.1 x 1.1."}
        self.add(item("growth on growth", "understanding", check=look), item("growth on growth", "application", check=look))
        session = self.session()
        self.record(session, 1, "got")
        self.record(session, 2, "got", "yes", "--observed")
        self.assertIn("1 of 2 answer keys had no independent check", self.run_cli("card", session).stdout)

    def test_a_passage_from_a_local_file_or_a_note_is_a_valid_source(self):
        quoted = {"kind": "source", "where": "notes/interest.md", "quote": "Interest earns interest."}
        self.add(item("growth on growth", "understanding", check=quoted), met=True)
        missing = {"kind": "source", "where": "notes/interest.md"}
        self.assertIn("a source check needs", self.add(item("x", "understanding", check=missing), ok=False).stderr)

    def test_two_sessions_started_together_get_different_ids(self):
        ids = {self.session("learn", "compound interest") for _ in range(5)}
        self.assertEqual(len(ids), 5)

    def test_an_item_from_another_subject_is_refused_outside_a_review(self):
        self.add(item("growth on growth", "understanding"))
        other = self.session("learn", "bicycles")
        done = self.record(other, 1, "got", ok=False)
        self.assertIn("belongs to compound-interest", done.stderr)
        self.record(self.session("review", "review"), 1, "got")

    def test_c_and_its_relatives_stay_separate_subjects(self):
        for subject in ("C", "C++", "C#"):
            self.add(item("pointers", "understanding"), subject=subject)
        self.assertEqual(sorted(p.name for p in (Path(self.home.name) / "subjects").iterdir()), ["c", "c-plus-plus", "c-sharp"])
        session = self.session("check", "C++")
        self.run_cli("record", session, "c-plus-plus-1", "got", "--sure", "yes")
        self.assertTrue(self.run_cli("card", session).stdout.startswith("C++"))
        self.assertIn("## C++", self.run_cli("progress").stdout)

    def test_words_that_differ_only_by_a_vowel_mark_stay_separate(self):
        self.add(item("बचत", "understanding"), subject="दिन")
        self.add(item("बचत", "understanding"), subject="दीन")
        self.assertEqual(len(list((Path(self.home.name) / "subjects").iterdir())), 2)
        self.assertIn("ok: 2 items", self.run_cli("validate").stdout)

    def test_validate_reports_a_log_line_for_an_unknown_item(self):
        self.add(item("growth on growth", "understanding"))
        session = self.session()
        self.record(session, 1, "got")
        self.assertIn("ok: 1 items, 1 attempts", self.run_cli("validate").stdout)
        with (Path(self.home.name) / "log.jsonl").open("a") as handle:
            handle.write(json.dumps({"type": "attempt", "session": session, "item": "nope", "result": "got"}) + "\n")
        done = self.run_cli("validate", ok=False)
        self.assertEqual(done.returncode, 1)
        self.assertIn("unknown item 'nope'", done.stdout)

    def test_a_folder_that_already_holds_other_files_is_never_written_to(self):
        notes = Path(self.home.name) / "PROGRESS.md"
        notes.write_text("my own notes")
        done = self.add(item("growth on growth", "understanding"), met=True, ok=False)
        self.assertIn("was not made by grasp", done.stderr)
        self.assertEqual(notes.read_text(), "my own notes")
        self.assertEqual(sorted(p.name for p in Path(self.home.name).iterdir()), ["PROGRESS.md"])

    def test_a_stray_file_with_the_markers_name_does_not_make_a_folder_ours(self):
        notes = Path(self.home.name) / "PROGRESS.md"
        notes.write_text("my own notes")
        (Path(self.home.name) / ".grasp").mkdir()
        self.assertIn("was not made by grasp", self.run_cli("progress", ok=False).stderr)
        (Path(self.home.name) / ".grasp").rmdir()
        (Path(self.home.name) / ".grasp").write_text("something else")
        self.assertIn("was not made by grasp", self.run_cli("progress", ok=False).stderr)
        self.assertEqual(notes.read_text(), "my own notes")

    def test_the_subject_map_is_saved_through_the_script(self):
        out = self.run_cli("map", "C++", stdin="# C++\n\nWhere it fits: compiled languages.").stdout.strip()
        saved = Path(self.home.name) / "subjects" / "c-plus-plus" / "map.md"
        self.assertEqual(Path(out).resolve(), saved.resolve())
        self.assertTrue(saved.read_text().startswith("# C++"))
        self.assertIn("the map is empty", self.run_cli("map", "C++", stdin="  ", ok=False).stderr)

    def test_a_second_map_cannot_wipe_the_first_without_reading_it(self):
        self.run_cli("map", "bicycles", stdin="Gears: a bigger rear cog is easier to pedal.")
        done = self.run_cli("map", "bicycles", stdin="Brakes: the front brake does most of the stopping.", ok=False)
        self.assertIn("already has a map", done.stderr)
        self.assertIn("Gears:", self.run_cli("map", "bicycles", "--show").stdout)
        self.run_cli("map", "bicycles", "--replace", stdin="Gears: a bigger rear cog is easier.\nBrakes: front does most.")
        shown = self.run_cli("map", "bicycles", "--show").stdout
        self.assertIn("Gears:", shown)
        self.assertIn("Brakes:", shown)
        self.assertIn("No map saved", self.run_cli("map", "trains", "--show").stdout)

    def test_a_learners_file_named_like_a_scratch_file_is_left_alone(self):
        self.add(item("growth on growth", "understanding"))
        draft = Path(self.home.name) / "PROGRESS.md.tmp"
        draft.write_text("my draft")
        self.run_cli("progress")
        self.assertEqual(draft.read_text(), "my draft")
        self.assertEqual([p.name for p in Path(self.home.name).iterdir() if p.name.startswith(".grasp-")], [])

    def test_concurrent_batches_keep_every_item_with_unique_ids(self):
        def save(batch):
            rows = [item(f"batch {batch} idea {i}", "understanding") for i in range(50)]
            return self.add(*rows, met=True).stdout

        with ThreadPoolExecutor(max_workers=6) as pool:
            outputs = list(pool.map(save, range(6)))

        rows = [json.loads(line) for line in self.items_file().read_text().splitlines()]
        self.assertEqual(len(rows), 300)
        self.assertEqual(len({row["idea"] for row in rows}), 300)
        self.assertEqual({row["id"] for row in rows}, {f"compound-interest-{i}" for i in range(1, 301)})
        for output in outputs:
            self.assertIn("next test of this material", output)
        self.run_cli("validate")
        page = (Path(self.home.name) / "PROGRESS.md").read_text()
        self.assertEqual(page.strip(), self.run_cli("progress").stdout.strip())

    def test_keep_reports_a_saved_batch_when_the_log_is_damaged(self):
        self.run_cli("home")
        log = Path(self.home.name) / "log.jsonl"
        log.write_text('{"incomplete":')
        done = self.add(item("rates", "understanding"), item("growth", "application"), met=True)
        self.assertIn("compound-interest-1", done.stdout)
        self.assertIn("compound-interest-2", done.stdout)
        self.assertIn("Saved, but could not refresh progress", done.stdout)
        self.assertIn("Do not repeat the save", done.stdout)
        self.assertIn("line 1 is not valid JSON", done.stdout)
        self.assertNotIn("next test of", done.stdout)
        log.write_text("")
        self.run_cli("progress")
        self.assertIn("ok: 2 items, 0 attempts", self.run_cli("validate").stdout)

    def test_record_reports_success_when_the_review_date_cannot_be_computed(self):
        self.add(item("growth", "understanding"))
        session = self.session()
        self.day = "9999-12-31"
        done = self.record(session, 1, "got")
        self.assertIn("recorded compound-interest-1", done.stdout)
        self.assertIn("Do not repeat the save", done.stdout)
        self.assertNotIn("next test of", done.stdout)
        self.assertIn("ok: 1 items, 1 attempts", self.run_cli("validate").stdout)

    def test_an_attempt_is_reported_saved_even_when_the_progress_page_cannot_be_rebuilt(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        self.add(item("growth on growth", "understanding"))
        session = self.session()
        page = Path(self.home.name) / "PROGRESS.md"
        page.unlink()
        page.symlink_to(Path(outside.name) / "elsewhere.md")
        done = self.record(session, 1, "got")
        self.assertIn("recorded compound-interest-1", done.stdout)
        self.assertIn("Do not repeat the save", done.stdout)
        page.unlink()
        self.assertIn("ok: 1 items, 1 attempts", self.run_cli("validate").stdout)

    def test_nothing_is_written_through_a_link(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        notes = Path(outside.name) / "notes.md"
        notes.write_text("my own notes")
        self.add(item("growth on growth", "understanding"))
        root = Path(self.home.name)
        (root / "PROGRESS.md").unlink()
        (root / "PROGRESS.md").symlink_to(notes)
        self.assertIn("is a link", self.run_cli("progress", ok=False).stderr)
        (root / "subjects" / "bicycles").symlink_to(outside.name, target_is_directory=True)
        self.assertIn("is a link or leads outside", self.run_cli("map", "bicycles", stdin="Gears", ok=False).stderr)
        self.assertIn("is a link or leads outside", self.add(item("gears", "understanding"), subject="bicycles", ok=False).stderr)
        self.assertEqual(notes.read_text(), "my own notes")
        self.assertEqual(sorted(p.name for p in Path(outside.name).iterdir()), ["notes.md"])

    def test_a_folder_grasp_made_keeps_working_after_other_files_appear(self):
        self.add(item("growth on growth", "understanding"))
        (Path(self.home.name) / "private.txt").write_text("mine")
        self.assertIn("ok: 1 items", self.run_cli("validate").stdout)
        self.assertEqual((Path(self.home.name) / "private.txt").read_text(), "mine")

    def test_an_empty_schedule_is_not_called_an_empty_record(self):
        self.assertIn("Nothing recorded yet.", self.run_cli("due").stdout)
        lesson = self.run_cli("start", "learn", "seasons", "--target", "explain seasons to a child").stdout.strip()
        self.run_cli("finish", lesson, "--next", "explain the tilt without a diagram")
        waiting = json.loads(self.run_cli("due", "--json").stdout)
        self.assertEqual((waiting["due"], waiting["next_due"]), ([], None))
        self.assertEqual(len(json.loads(self.run_cli("resume").stdout)), 1)
        self.assertEqual(self.run_cli("due").stdout.strip(), "Nothing is scheduled for review.")


if __name__ == "__main__":
    unittest.main()
