#!/usr/bin/env python3
"""The record keeper for the grasp skill.

The agent teaches and grades. This script owns every date and every number:
what is due, what was attempted, and what the progress page says.
Standard library only.
"""
import argparse
import ast
import datetime as dt
import fcntl
import json
import operator
import os
import re
import secrets
import sys
import tempfile
import unicodedata
from contextlib import contextmanager
from html import escape
from pathlib import Path

# A quality an item can test directly. Retention and metacognition are never
# tagged on an item: retention is read from attempts made after a delay, and
# metacognition from how sure the learner was against the result.
QUALITIES = [
    "understanding",
    "connection",
    "recall",
    "fluent-performance",
    "application",
    "judgment",
    "articulation",
]
DERIVED = ["retention", "metacognition"]
TECHNIQUES = [
    "map",
    "retrieval",
    "worked-example",
    "practice-case",
    "contrasting-cases",
    "teach-back",
]
CHECK_KINDS = ["computed", "source", "observable", "none"]
CONFIDENCE = {"yes": True, "no": False, "unstated": None}
COMMANDS = ["check", "learn", "keep", "review"]
DEFAULT_GAPS = [2, 7, 21, 60]
REQUIRED = ["idea", "quality", "technique", "question", "answer", "rule", "source", "check"]
PLACEHOLDER = "{value}"
NO_CARDS = "No cards to export. Save a question and answer for this selection first."
MARKER = ".grasp"
MARKER_TEXT = "This folder is a grasp learning record. The grasp skill rebuilds PROGRESS.md and appends to log.jsonl.\n"


class Problem(Exception):
    pass


def home():
    return Path(os.environ.get("GRASP_HOME") or Path.home() / "grasp-record")


def today():
    forced = os.environ.get("GRASP_TODAY")
    return dt.date.fromisoformat(forced) if forced else dt.date.today()


def slug(text):
    """A file-safe name. C, C++ and C# must stay three different subjects."""
    spelled = unicodedata.normalize("NFC", text).lower().replace("+", " plus ").replace("#", " sharp ")
    # Combining marks are kept: in many scripts they are the vowels, and dropping them merges different words.
    kept = "".join(char if char.isalnum() or unicodedata.category(char).startswith("M") else "-" for char in spelled)
    out = re.sub(r"-+", "-", kept).strip("-")
    if not out:
        raise Problem(f"cannot make a name from {text!r}")
    return out


def guard(path):
    """Refuse to write through a link or outside the record folder."""
    root = home().resolve()
    if path.is_symlink() or root not in path.parent.resolve().parents and path.parent.resolve() != root:
        raise Problem(f"{path} is a link or leads outside the record folder. Nothing was written.")
    return path


def put(path, text):
    """Replace a record file in one step, so a stopped run never leaves half a file."""
    guard(path)
    # A fresh, uniquely named scratch file: never one a learner could already have in the folder.
    handle, scratch = tempfile.mkstemp(dir=str(path.parent), prefix=".grasp-", suffix=".tmp")
    try:
        with os.fdopen(handle, "w") as out:
            out.write(text)
        os.replace(scratch, path)
    except BaseException:
        if os.path.exists(scratch):
            os.unlink(scratch)
        raise


def owns(root):
    """True only for a folder this script marked: a plain file with exactly our text, not a link or a folder."""
    marker = root / MARKER
    try:
        return marker.is_file() and not marker.is_symlink() and marker.read_text() == MARKER_TEXT
    except (OSError, UnicodeDecodeError):
        return False


@contextmanager
def record_lock(*, create=True):
    # Lock the directory itself, before first use can race to create the marker or log.
    # This leaves no lock file in a folder that might belong to someone else.
    root = home()
    try:
        if create:
            root.mkdir(parents=True, exist_ok=True)
        elif not root.is_dir():
            raise Problem(NO_CARDS)
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except OSError as error:
        raise Problem(f"cannot open record folder {root}: {error}") from error
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def ensure_home():
    """Use the record folder only if this script made it. It never writes into a folder it does not own."""
    root = home()
    if not owns(root):
        if root.is_symlink() or any(root.iterdir()):
            raise Problem(f"{root} already holds other files and was not made by grasp. "
                          "Nothing was written. Set GRASP_HOME to an empty or new folder.")
        (root / MARKER).write_text(MARKER_TEXT)
    if (root / "subjects").is_symlink():
        raise Problem(f"{root / 'subjects'} is a link. Nothing was written.")
    (root / "subjects").mkdir(exist_ok=True)
    if not (root / "config.json").exists():
        write_config({"version": 1, "gaps_days": DEFAULT_GAPS})
    log = root / "log.jsonl"
    if not log.exists():
        put(log, "")
    return root


def read_config():
    try:
        found = json.loads((home() / "config.json").read_text())
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def write_config(config):
    put(home() / "config.json", json.dumps(config, indent=2) + "\n")


def gaps():
    found = read_config().get("gaps_days")
    if isinstance(found, list) and found and all(isinstance(g, int) and g > 0 for g in found):
        return found
    return DEFAULT_GAPS


def read_jsonl(path):
    rows = []
    if not path.exists():
        return rows
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            raise Problem(f"{path}: line {number} is not valid JSON")
    return rows


def append_jsonl(path, row):
    with guard(path).open("a") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def items_path(subject):
    return home() / "subjects" / subject / "items.jsonl"


def all_items():
    found = {}
    root = home() / "subjects"
    if not root.exists():
        return found
    for path in sorted(root.glob("*/items.jsonl")):
        for item in read_jsonl(path):
            found[item.get("id")] = item
    return found


def log_rows():
    return read_jsonl(home() / "log.jsonl")


def graded_log():
    rows = log_rows()
    latest = {}
    for row in rows:
        if row.get("type") == "attempt":
            latest[row["session"], row["item"]] = row
        elif row.get("type") == "dispute":
            previous = latest.get((row["session"], row["item"]))
            if previous:
                previous.update(result="unresolved", objection=row["note"])
    return rows


def attempts():
    return [r for r in graded_log() if r.get("type") == "attempt"]


def confirmed(row):
    return row.get("checked") and row["result"] != "unresolved"


def prompted(row):
    return row.get("prompted", False) or ("initial" in row and not row.get("reason_only"))


def independent(row):
    return confirmed(row) and not prompted(row)


def score(rows):
    parts = []
    for helped, label in ((False, "without a prompt"), (True, "after a prompt")):
        group = [r for r in rows if confirmed(r) and prompted(r) == helped]
        if group:
            right = sum(r["result"] == "got" for r in group)
            parts.append(f"{label}: {right} of {len(group)} correct")
        elif not helped:
            parts.append("without a prompt: no confirmed attempts")
    return " · ".join(parts)


def subject_names():
    names = {}
    for item in all_items().values():
        names[item["subject"]] = item.get("subject_name") or item["subject"]
    return names


# Arithmetic only: an answer key that claims a number has to survive being
# worked out by something other than the agent that wrote it.
_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_CALLS = {"round": round, "abs": abs, "min": min, "max": max}


def work_out(expression):
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 1000 or abs(left) > 1e9):
                raise Problem("power too large to work out")
            return _BINARY[type(node.op)](left, right)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _CALLS and not node.keywords:
            return _CALLS[node.func.id](*[walk(arg) for arg in node.args])
        raise Problem("only numbers, + - * / // % ** and round, abs, min, max are allowed")

    try:
        return walk(ast.parse(expression, mode="eval"))
    except (SyntaxError, ZeroDivisionError, OverflowError, TypeError, ValueError) as error:
        raise Problem(f"cannot work out {expression!r}: {error}")


def same_number(left, right):
    return abs(float(left) - float(right)) <= 1e-9 * max(1.0, abs(float(left)), abs(float(right)))


def show_number(value):
    if float(value) == int(value):
        return f"{int(value):,}"
    return f"{value:,}"


def states_number(text, value):
    """True when the text holds this number as its own token, sign included."""
    shown = re.escape(show_number(value))
    return re.search(rf"(?<![\d.,\-\u2212]){shown}(?![\d])", text) is not None


def fill_computed(item):
    """Write the worked-out number into the answer and the rule, so the text cannot disagree with the sum."""
    check = item.get("check")
    if not isinstance(check, dict) or check.get("kind") != "computed":
        return item
    if not isinstance(item.get("answer"), str) or PLACEHOLDER not in item["answer"]:
        raise Problem(f"a computed item's answer must contain {PLACEHOLDER} where the number goes; the script fills it in")
    if not isinstance(check.get("expr"), str):
        raise Problem("a computed check needs expr and expect")
    shown = show_number(work_out(check["expr"]))
    filled = dict(item)
    filled["answer"] = item["answer"].replace(PLACEHOLDER, shown)
    if isinstance(item.get("rule"), str):
        filled["rule"] = item["rule"].replace(PLACEHOLDER, shown)
    return filled


def item_problems(item):
    found = []
    for field in REQUIRED:
        value = item.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            found.append(f"missing {field}")
    if found:
        return found
    for field in REQUIRED[:-1]:
        if not isinstance(item[field], str):
            found.append(f"{field} must be text")
    if found:
        return found
    try:
        slug(item["idea"])
    except Problem as error:
        found.append(str(error))
    if item["quality"] not in QUALITIES:
        if item["quality"] in DERIVED:
            found.append(f"{item['quality']} is read from the log, never tagged on an item")
        else:
            found.append(f"quality {item['quality']!r} is not one of: {', '.join(QUALITIES)}")
    if item["technique"] not in TECHNIQUES:
        found.append(f"technique {item['technique']!r} is not one of: {', '.join(TECHNIQUES)}")
    check = item["check"]
    if not isinstance(check, dict) or check.get("kind") not in CHECK_KINDS:
        found.append(f"check.kind must be one of: {', '.join(CHECK_KINDS)}")
        return found
    kind = check["kind"]
    if kind == "computed":
        if not isinstance(check.get("expr"), str) or "expect" not in check:
            found.append("a computed check needs expr and expect")
        else:
            try:
                value = work_out(check["expr"])
                if not same_number(value, check["expect"]):
                    found.append(f"computed check failed: {check['expr']} is {value}, the item expects {check['expect']}")
                # The check has to be about the answer the learner will be told, not a number beside it.
                elif not states_number(item["answer"], value):
                    found.append(f"the answer text does not state the computed value {show_number(value)}")
            except Problem as error:
                found.append(str(error))
            except (TypeError, ValueError):
                found.append("expect must be a number")
    elif kind == "source":
        where = check.get("where") or check.get("url")
        if not str(where or "").strip() or not str(check.get("quote", "")).strip():
            found.append("a source check needs where (a link, a file path, or 'note from the learner') and the quote that supports the answer")
    elif kind == "observable":
        if not str(check.get("how", "")).strip():
            found.append("an observable check needs how: what the learner can do to see the answer for themselves")
    return found


def idea_key(row):
    return (row["subject"], row["idea"])


def met_dates():
    """The latest day the learner read each idea outside a test: material they asked to keep."""
    met = {}
    for item in all_items().values():
        if item.get("met"):
            key = (item["subject"], item["idea"])
            met[key] = max(met.get(key, item["met"]), item["met"])
    return met


def review_history(rows):
    """Replay the goal at each attempt so later goal changes cannot regrade old reviews."""
    states = {}
    delayed = []
    off_target = {}
    ladder = gaps()
    read = met_dates()
    sessions = {r["session"]: r for r in log_rows() if r["type"] == "session"}
    for row in rows:
        state = states.setdefault(idea_key(row), {"last": None, "streak": 0, "items": [], "attempts": 0})
        source = sessions[row["session"]]
        goal = source.get("goal_quality")
        changed = bool(goal and state.get("quality") and goal != state["quality"])
        if changed:
            state.update(streak=0, attempts=0)
        if "quality" not in state or (source["command"] != "review" and
                                      (goal or not state.get("target") or not state.get("established"))):
            state["quality"] = goal or row["quality"]
            state["target"] = source.get("target")
            if goal:
                state["established"] = True
        if row["item"] not in state["items"]:
            state["items"].append(row["item"])
        state["last_item"] = row["item"]
        if state["last"] is None and idea_key(row) not in read:
            state["last"] = row["date"]
        miss = confirmed(row) and row["result"] == "missed"
        if miss:
            state.update(streak=0, last=row["date"])
        # Explaining an idea in review cannot stand in for applying it.
        if state["target"] and row["quality"] != state["quality"]:
            if row.get("delayed"):
                idea = row["idea"].replace("-", " ")
                mismatch = f"{idea} tested {row['quality']} instead of {state['quality']}"
                off_target.setdefault(row["session"], set()).add(mismatch)
            if not state["attempts"]:
                state["needs_check"] = True
            continue
        # The first encounter starts a review. Uncertain grades cannot move it.
        if independent(row) or miss:
            state["established"] = True
            if independent(row) and row.get("delayed") and not changed:
                delayed.append(row)
                if not miss:
                    state["streak"] += 1
            state["last"] = row["date"]
        state["needs_check"] = not independent(row)
        state["attempts"] += 1
    # An idea the learner read and kept, but has not been tested on, is still scheduled.
    # A question that was only prepared and never asked is not: they never met it.
    for key in read:
        states.setdefault(key, {"last": None, "streak": 0, "items": [], "attempts": 0, "last_item": None})
    for key, state in states.items():
        # The gap runs from the last time they saw the idea at all, so rereading pushes the test back.
        state["seen"] = max(day for day in (state["last"], read.get(key)) if day)
        gap = ladder[min(state["streak"], len(ladder) - 1)]
        state["due"] = (dt.date.fromisoformat(state["seen"]) + dt.timedelta(days=gap)).isoformat()
    return states, delayed, off_target


def idea_states(rows=None):
    return review_history(attempts() if rows is None else rows)[0]


def is_delayed(item, rows):
    """A test counts as delayed when the learner last met the idea on an earlier day."""
    key = (item["subject"], item["idea"])
    earlier = [row["date"] for row in rows if idea_key(row) == key]
    seen = [day for day in (earlier[-1] if earlier else None, met_dates().get(key)) if day]
    return bool(seen) and max(seen) < today().isoformat()


def session_row(session):
    for row in log_rows():
        if row.get("type") == "session" and row.get("session") == session:
            return row
    raise Problem(f"no session {session!r}; run: grasp.py start <command> <subject>")


def nice_date(iso):
    day = dt.date.fromisoformat(iso)
    return f"{day.day} {day.strftime('%b %Y')}"


def cmd_home(args):
    print(ensure_home())


def cmd_start(args):
    ensure_home()
    if not args.subject and args.command != "review":
        raise Problem(f"{args.command} needs a subject")
    name = (args.subject or "review").strip()
    stamp = dt.datetime.now().strftime("%H%M%S")
    session = f"{today().isoformat()}-{stamp}-{args.command}-{secrets.token_hex(2)}"
    row = {"type": "session", "session": session, "command": args.command, "subject": slug(name),
           "subject_name": name, "date": today().isoformat()}
    if args.target:
        row["target"] = args.target
    if args.quality:
        if args.command not in ("check", "learn") or not (args.target or "").strip():
            raise Problem("--quality needs a check or learn session with --target")
        row["goal_quality"] = args.quality
    append_jsonl(home() / "log.jsonl", row)
    print(session)


def passed(row, lesson):
    return (row is not None and independent(row) and row["result"] == "got"
            and row["quality"] == lesson.get("quality", row["quality"]))


def lesson_status(subject=None, *, include_withdrawn=False):
    lessons = {}
    last = {}
    for row in graded_log():
        if row["type"] == "session" and row["command"] == "learn":
            lessons[row["session"]] = {"subject": row["subject_name"], "target": row.get("target")}
            if "goal_quality" in row:
                lessons[row["session"]]["quality"] = row["goal_quality"]
        elif row["type"] == "attempt":
            last[row["session"]] = row
        elif row["type"] == "finish":
            if include_withdrawn or row["next"] or passed(last.get(row["session"]), lessons[row["session"]]):
                lessons[row["session"]]["next"] = row["next"]
    if subject:
        lessons = {sid: data for sid, data in lessons.items() if slug(data["subject"]) == slug(subject)}
    return lessons


def cmd_resume(args):
    ensure_home()
    pending = {}
    for lesson in lesson_status(args.subject).values():
        key = (slug(lesson["subject"]), lesson.get("target"))
        if "next" in lesson or not pending.get(key, {}).get("next"):
            pending[key] = lesson
    print(json.dumps([r for r in pending.values() if r.get("next", True)], ensure_ascii=False))


def cmd_finish(args):
    ensure_home()
    lessons = lesson_status(include_withdrawn=True)
    if args.session not in lessons:
        raise Problem("finish needs a learn session")
    if args.next is not None and not args.next.strip():
        raise Problem("describe the next task")
    if "next" in lessons[args.session]:
        raise Problem("this lesson already has a closing record")
    if args.complete:
        last = next((r for r in reversed(attempts()) if r["session"] == args.session), None)
        if not passed(last, lessons[args.session]):
            raise Problem("use --next until the final checked answer meets the target without a prompt")
    append_jsonl(home() / "log.jsonl", {"type": "finish", "session": args.session, "next": args.next})
    print("Lesson saved." if args.next else "Target met.")


def cmd_add(args):
    ensure_home()
    name = args.subject.strip()
    subject = slug(name)
    incoming = []
    for number, line in enumerate(args.text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            raise Problem(f"line {number} is not valid JSON; nothing was added")
        if not isinstance(item, dict):
            raise Problem(f"line {number} is not an object; nothing was added")
        try:
            item = fill_computed(item)
        except Problem as error:
            raise Problem(f"line {number}: {error}. Nothing was added.")
        bad = item_problems(item)
        if bad:
            raise Problem(f"line {number}: " + "; ".join(bad) + ". Nothing was added.")
        incoming.append(item)
    if not incoming:
        raise Problem("no items given; send one JSON object per line")
    path = items_path(subject)
    path.parent.mkdir(parents=True, exist_ok=True)
    guard(path)
    taken = [int(match.group(1)) for match in (re.search(r"-(\d+)$", str(row.get("id", ""))) for row in read_jsonl(path)) if match]
    count = max(taken, default=0)
    kept = set()
    for item in incoming:
        count += 1
        row = {"id": f"{subject}-{count}", "subject": subject, "subject_name": name, "created": today().isoformat()}
        if args.met:
            row["met"] = today().isoformat()
        row.update({key: item[key] for key in REQUIRED})
        row["idea"] = slug(item["idea"])
        kept.add((subject, row["idea"]))
        append_jsonl(path, row)
        print(f"{row['id']}  {row['quality']}  {row['idea']}")
    refresh_progress(kept=kept if args.met else None)


def cmd_item(args):
    ensure_home()
    item = all_items().get(args.id)
    if item is None:
        raise Problem(f"no item {args.id!r}")
    print(json.dumps(item, ensure_ascii=False) if args.reveal else item["question"])


def cmd_map(args):
    """Show or save the subject's map. The agent writes the words; the script puts them in the record."""
    ensure_home()
    path = home() / "subjects" / slug(args.subject.strip()) / "map.md"
    if args.show:
        guard(path)
        print(path.read_text() if path.exists() else "No map saved for this subject yet.", end="" if path.exists() else "\n")
        return
    text = args.text
    if not text.strip():
        raise Problem("the map is empty; nothing was saved")
    # A second session must build on the first map, not wipe it.
    if path.exists() and not args.replace:
        raise Problem("this subject already has a map. Read it with --show, keep what still holds, "
                      "then save the revised map with --replace. Nothing was saved.")
    path.parent.mkdir(parents=True, exist_ok=True)
    put(path, text if text.endswith("\n") else text + "\n")
    print(path)


def cmd_dispute(args):
    ensure_home()
    match = next((r for r in reversed(attempts())
                  if r["session"] == args.session and r["item"] == args.item), None)
    if not match or match["result"] == "unresolved" or not args.note.strip():
        raise Problem("give a recorded grade and a short objection")
    append_jsonl(home() / "log.jsonl", {"type": "dispute", "session": args.session,
                                       "item": args.item, "note": args.note})
    print("Marked unresolved. Use a fresh case with an independent check.")
    refresh_progress()


def cmd_record(args):
    ensure_home()
    session = session_row(args.session)
    item = all_items().get(args.item)
    if not item:
        raise Problem(f"no item {args.item!r}; add it first with: grasp.py add <subject>")
    if session["command"] != "review" and item["subject"] != session["subject"]:
        raise Problem(f"item {item['id']} belongs to {item['subject']}, but this session is on {session['subject']}")
    kind = item["check"]["kind"]
    if args.result == "unresolved" and not (args.note or "").strip():
        raise Problem("give the objection with --note")
    rows = attempts()
    row = {
        "type": "attempt",
        "date": today().isoformat(),
        "session": args.session,
        "command": session["command"],
        "subject": item["subject"],
        "item": item["id"],
        "idea": item["idea"],
        "quality": item["quality"],
        "result": args.result,
        "sure": CONFIDENCE[args.sure],
        "delayed": is_delayed(item, rows),
        # An observable check only counts once the learner has actually looked.
        "checked": kind in ("computed", "source") or (kind == "observable" and args.observed),
    }
    if args.prompted:
        row["prompted"] = True
    if args.reason is not None:
        if args.prompted or args.final is not None or not args.reason.strip() or not (args.initial or "").strip():
            raise Problem("--reason needs an unchanged --initial choice, no hint and no --final")
        args.final = args.reason
        row["reason_only"] = True
    if args.initial is not None or args.final is not None or args.initial_sure is not None:
        if not (args.initial or "").strip() or not (args.final or "").strip():
            raise Problem("a prompted answer needs both --initial and --final")
        row.update(initial=args.initial, initial_sure=CONFIDENCE[args.initial_sure or "unstated"],
                   final=args.final)
        if args.reason is not None and row["sure"] is None:
            row["sure"] = row["initial_sure"]
    if args.note:
        row["note"] = args.note
    append_jsonl(home() / "log.jsonl", row)
    print(f"recorded {item['id']}: {args.result}")
    refresh_progress(recorded=row)


def brief_card(rows, lesson, due, gap):
    lines = [score(rows)]
    unresolved = sum(r["result"] == "unresolved" for r in rows)
    provisional = sum(not confirmed(r) for r in rows) - unresolved
    if unresolved or provisional:
        lines.append(f"outside scores: {provisional} provisional, {unresolved} unresolved")
    if gap:
        lines.append(gap)
    if lesson.get("next"):
        lines.append(f"continue: {lesson['next']}")
    elif "next" in lesson:
        lines.append("target met in this lesson")
    lines.append(f"review: {nice_date(due)}")
    return "\n".join(lines)


def card_text(session, brief=False):
    info = session_row(session)
    history = attempts()
    rows = [row for row in history if row["session"] == session]
    if not rows:
        raise Problem(f"session {session} has no recorded attempts yet")
    states, delayed, off_target = review_history(history)
    missing = off_target.get(session)
    gap = "outside retention: " + ", ".join(sorted(missing)) if missing else ""
    due = min(states[idea_key(row)]["due"] for row in rows)
    lesson = lesson_status()[session] if info["command"] == "learn" else {}
    if brief:
        return brief_card(rows, lesson, due, gap)
    total = len(rows)
    graded = [r for r in rows if confirmed(r)]
    stated = [r for r in graded if r["sure"] is not None]
    sure = sum(row["sure"] for row in stated)
    sure_wrong = sum(row["sure"] and row["result"] == "missed" for row in stated)
    unsure_right = sum(not row["sure"] and row["result"] == "got" for row in stated)
    title = info.get("subject_name") or info["subject"]
    head = f"{info['command']} · {nice_date(info['date'])}"
    lines = [f"{title}{' ' * max(2, 58 - len(title) - len(head))}{head}", ""]
    if info.get("target"):
        lines += [f"  target: {info['target']}", ""]
    if len(graded) < total:
        lines.append(f"  attempts: {total}   confirmed grades: {len(graded)}")
    if graded:
        lines.append("  " + score(graded))
    if stated:
        lines.append(f"  you were sure of   {sure} of {len(stated)}")
    if len(stated) < len(graded):
        lines.append(f"  confidence unstated on {len(graded) - len(stated)} of {len(graded)} confirmed answers")
    lines.append("")
    width = max(len(row["quality"]) for row in rows)
    for row in rows:
        mark = "got it" if row["result"] == "got" else row["result"]
        flag = ""
        if mark == "unresolved":
            flag = "  " + row.get("objection", "")
        elif not confirmed(row):
            flag = "  (provisional)"
        elif row["sure"] and row["result"] == "missed":
            flag = "  (you were sure)"
        elif row["sure"] is False and row["result"] == "got":
            flag = "  (you were not sure)"
        if prompted(row):
            mark += " after a prompt"
        lines.append(f"  {row['quality']:<{width}}  {mark:<6}  {row.get('note', '')}{flag}".rstrip())
        if "initial" in row:
            labels = {True: "sure", False: "unsure", None: "unstated"}
            stage = "reason without a hint" if row.get("reason_only") else "after a prompt"
            lines.append(f"    before feedback: {row['initial']} ({labels[row['initial_sure']]})"
                         f" -> {row['final']} ({labels[row['sure']]}) {stage}")
    lines += ["", "  one question per row: a first reading, not a verdict.", ""]
    if sure_wrong:
        lines.append(f"  sure and wrong: {sure_wrong}. These are the ones to revisit first.")
    if unsure_right:
        lines.append(f"  right but not sure: {unsure_right}. Worth one more look.")
    tested = {row["quality"] for row in graded}
    untested = [quality for quality in QUALITIES if quality not in tested]
    if gap:
        lines.append("  " + gap)
    if not any(row["session"] == session for row in delayed):
        untested.insert(0, "retention")
    if untested:
        lines.append(f"  not confirmed today: {', '.join(untested)}" if len(graded) < total
                     else f"  not tested today: {', '.join(untested)}")
        if "retention" in untested and not gap:
            lines.append("  retention needs a later unaided try." if any(prompted(r) for r in rows)
                         else "  retention can only be tested after a delay.")
    unchecked = sum(not row.get("checked") for row in rows)
    if unchecked:
        lines.append(f"  {unchecked} of {total} answer keys had no independent check.")
    if len(graded) < total:
        lines.append("  Scores use confirmed grades only. Try a fresh case for the rest.")
    lines.append(f"  next test: {nice_date(due)}. To take it, say: review")
    if info["command"] == "learn":
        ideas = dict.fromkeys(row["idea"].replace("-", " ") for row in rows)
        lines.append("  review practice: " + ", ".join(ideas))
        if lesson.get("next"):
            lines.append(f"  continue {title}: {lesson['next']}")
        elif "next" in lesson:
            lines.append("  target met in this lesson")
    return "\n".join(lines)


def cmd_card(args):
    ensure_home()
    session = args.session
    if not session:
        rows = attempts()
        if not rows:
            raise Problem("no recorded attempts yet")
        session = rows[-1]["session"]
    print(card_text(session, args.brief))
    refresh_progress()


def export_cards(args):
    """Only attempts tie items to a session. A subject can also have unattempted items."""
    subjects = home() / "subjects"
    if not owns(home()) or subjects.is_symlink() or not subjects.is_dir():
        raise Problem(NO_CARDS)
    order = None
    if args.session is not None:
        log = home() / "log.jsonl"
        if log.is_symlink():
            raise Problem("Cannot select a session from a linked log.")
        order = dict.fromkeys(
            row["item"] for row in log_rows()
            if isinstance(row, dict) and row.get("type") == "attempt"
            and row.get("session") == args.session and isinstance(row.get("item"), str)
        )
        if not order:
            raise Problem("No attempts saved for this session. Record an attempt or export the subject.")

    folders = [subjects / slug(args.subject)] if args.subject is not None else sorted(subjects.iterdir())
    cards = {}
    for folder in folders:
        path = folder / "items.jsonl"
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            continue
        for item in read_jsonl(path):
            if not isinstance(item, dict) or not isinstance(item.get("id"), str):
                continue
            pair = item.get("question"), item.get("answer")
            if all(isinstance(text, str) and text.strip() for text in pair):
                cards[item["id"]] = pair
    if order is not None:
        return [cards[key] for key in order if key in cards]
    return list(cards.values())


def offline_deck(cards):
    # Fragment links work in a local file without scripts. Browsers without :has()
    # show a scrollable list of questions with the same answer and next links.
    parts = ["""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Grasp flashcards</title>
<style>
body { font: 1.15rem/1.5 system-ui, sans-serif; background: #f2f6f5; color: #17332e; margin: 1rem }
main { max-width: 34rem; margin: 8vh auto; overflow-wrap: anywhere }
section { background: white; padding: 1.5rem; border-radius: 1rem; margin-bottom: 1rem }
h1 { font-size: 1.4rem }
h1, p { white-space: pre-wrap }
a { display: inline-block; padding: .7rem 1rem; border-radius: .5rem; color: white; background: #146354 }
div:not(:target), div:target + a { display: none }
main:not(:has(:target)) section + section,
main:has(:target) section:not(:target):not(:has(:target)) { display: none }
</style>
<main>
"""]
    for number, (question, answer) in enumerate(cards, 1):
        last = number == len(cards)
        parts.append(f"""<section id="card-{number}" tabindex="-1">
<small>Card {number} of {len(cards)}</small>
<h1 dir="auto">{escape(question)}</h1>
<div id="answer-{number}" tabindex="-1">
<p dir="auto">{escape(answer)}</p>
<a href="#card-{1 if last else number + 1}">{'Start again' if last else 'Next card'}</a>
</div>
<a href="#answer-{number}">Reveal answer</a>
</section>
""")
    return "".join(parts) + "</main>\n</html>\n"


def cmd_export(args):
    cards = export_cards(args)
    if not cards:
        raise Problem(NO_CARDS)
    path = args.output
    if path.suffix.lower() != ".html" or home().resolve() in path.resolve().parents:
        raise Problem("Choose a new .html file outside the record folder.")
    data = offline_deck(cards).encode("utf-8")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        raise Problem("The output file already exists. Choose a new filename.")
    with os.fdopen(fd, "wb") as out:
        out.write(data)
    print(f"Exported {len(cards)} flashcard{'s' if len(cards) != 1 else ''}. Open the HTML file in a browser.")


def due_list(include_all=False):
    items = all_items()
    out = []
    for (subject, idea), state in sorted(idea_states().items(), key=lambda pair: pair[1]["due"]):
        if not include_all and state["due"] > today().isoformat():
            continue
        candidates = [item["id"] for item in items.values() if item["subject"] == subject and item["idea"] == idea]
        out.append({
            "subject": subject,
            "idea": idea,
            "due": state["due"],
            "days_overdue": (today() - dt.date.fromisoformat(state["due"])).days,
            "passes_after_delay": state["streak"],
            "needs_check": state.get("needs_check", False),
            "target": state.get("target"),
            "quality": state.get("quality"),
            "last_item": state.get("last_item"),
            "items": candidates,
            "unused_items": [item_id for item_id in candidates if item_id not in state["items"]
                             and (not state.get("target") or items[item_id]["quality"] == state["quality"])],
        })
    return out


def next_due():
    later = [state["due"] for state in idea_states().values() if state["due"] > today().isoformat()]
    return min(later) if later else None


def cmd_due(args):
    ensure_home()
    rows = due_list(include_all=args.all)
    if args.json:
        print(json.dumps({"today": today().isoformat(), "due": rows, "next_due": next_due()}, indent=2))
        return
    if not rows:
        later = next_due()
        if later:
            print(f"Nothing is due today. Next test: {nice_date(later)}.")
        elif log_rows():
            print("Nothing is scheduled for review.")
        else:
            print("Nothing recorded yet. Start with: check <something you think you know>")
        return
    for row in rows:
        fresh = f"; unused items: {', '.join(row['unused_items'])}" if row["unused_items"] else "; no unused item, write one in a new setting"
        print(f"{row['subject']} / {row['idea']}  due {row['due']}  last item {row['last_item']}{fresh}")


def progress_text():
    rows = attempts()
    lines = ["# Progress", "", f"Rebuilt on {nice_date(today().isoformat())} by grasp.py. Do not edit by hand.", ""]
    states, eligible, _ = review_history(rows)
    if not states:
        lines.append("Nothing recorded yet.")
        return "\n".join(lines) + "\n"
    names = subject_names()
    for subject in sorted({key[0] for key in states}):
        practice = [row for row in rows if row["subject"] == subject]
        mine = [r for r in practice if confirmed(r)]
        waiting = sum(1 for key, state in states.items() if key[0] == subject and not state["items"])
        lines += [f"## {names.get(subject, subject)}", "", "| Quality | Last 5 attempts | Latest |", "|---|---|---|"]
        for quality in QUALITIES:
            tagged = [row for row in mine if row["quality"] == quality]
            if not tagged:
                lines.append(f"| {quality} | not tested | |")
                continue
            recent = tagged[-5:]
            last = recent[-1]
            result = "got it" if last["result"] == "got" else "missed"
            if prompted(last):
                result += " after a prompt"
            lines.append(f"| {quality} | {score(recent)} | {result} on {last['date']} |")
        delayed = [row for row in eligible if row["subject"] == subject]
        if delayed:
            lines.append(f"| retention | {sum(r['result'] == 'got' for r in delayed)} of {len(delayed)} after a delay | "
                         f"{'got it' if delayed[-1]['result'] == 'got' else 'missed'} on {delayed[-1]['date']} |")
        else:
            lines.append("| retention | not tested: needs a delayed, unaided try at the goal | |")
        lines.append("")
        if waiting:
            lines.append(f"{waiting} saved idea{'s' if waiting != 1 else ''} waiting for a first test.")
        if any(prompted(r) for r in mine):
            lines.append("Retention counts unaided attempts only.")
        for flag, label in ((True, "sure"), (False, "not sure")):
            stated = [row for row in mine if row["sure"] is flag]
            if stated:
                lines.append(f"When you were {label}, {score(stated)}.")
        unstated = sum(r["sure"] is None for r in mine)
        if unstated:
            lines.append(f"Confidence unstated: {unstated}.")
        if len(practice) != len(mine):
            unresolved = sum(r["result"] == "unresolved" for r in practice)
            lines.append(f"Outside scores: {len(practice) - len(mine) - unresolved} provisional, "
                         f"{unresolved} unresolved.")
        due = min(state["due"] for key, state in states.items() if key[0] == subject)
        lines += [f"Next test: {due}.", ""]
    return "\n".join(lines) + "\n"


def write_progress():
    put(home() / "PROGRESS.md", progress_text())


def refresh_progress(*, kept=None, recorded=None):
    """A failed report must never make a committed save look safe to retry."""
    try:
        if kept:
            states = idea_states()
            print(f"next test of this material: {nice_date(min(states[key]['due'] for key in kept))}")
        elif recorded:
            state = idea_states()[idea_key(recorded)]
            print(f"next test of {recorded['idea']} on {state['due']}")
        write_progress()
    except (Problem, OSError, ValueError, OverflowError, LookupError, TypeError, AttributeError) as error:
        print(f"Saved, but could not refresh progress ({error}). Do not repeat the save. "
              "Check the record with grasp.py validate, then run grasp.py progress after fixing the problem.")


def cmd_progress(args):
    ensure_home()
    write_progress()
    print(progress_text(), end="")


def cmd_validate(args):
    ensure_home()
    found = []
    items = {}
    for path in sorted((home() / "subjects").glob("*/items.jsonl")):
        for item in read_jsonl(path):
            label = item.get("id", f"an item in {path}")
            if item.get("id") in items:
                found.append(f"{label}: id used twice")
            items[item.get("id")] = item
            found += [f"{label}: {problem}" for problem in item_problems(item)]
    sessions = set()
    lessons = set()
    recorded = set()
    for number, row in enumerate(log_rows(), 1):
        if row.get("type") == "session":
            if "goal_quality" in row and (row["goal_quality"] not in QUALITIES or not row.get("target")
                                          or row.get("command") not in ("learn", "check")):
                found.append(f"log line {number}: invalid goal quality")
            if row.get("session") in sessions:
                found.append(f"log line {number}: session id {row.get('session')!r} used twice")
            sessions.add(row.get("session"))
            if row.get("command") == "learn":
                lessons.add(row.get("session"))
        elif row.get("type") == "finish":
            task = row.get("next")
            if row.get("session") not in lessons or "next" not in row or (
                    task is not None and (not isinstance(task, str) or not task.strip())):
                found.append(f"log line {number}: invalid lesson ending")
            lessons.discard(row.get("session"))
        elif row.get("type") == "attempt":
            if row.get("item") not in items:
                found.append(f"log line {number}: attempt on unknown item {row.get('item')!r}")
            if row.get("session") not in sessions:
                found.append(f"log line {number}: attempt in unknown session {row.get('session')!r}")
            if row.get("result") not in ("got", "missed", "unresolved"):
                found.append(f"log line {number}: invalid result")
            if "sure" not in row or (row["sure"] is not None and not isinstance(row["sure"], bool)):
                found.append(f"log line {number}: invalid confidence")
            if "prompted" in row and not isinstance(row["prompted"], bool):
                found.append(f"log line {number}: invalid prompt flag")
            if "reason_only" in row and (row["reason_only"] is not True or row.get("prompted")):
                found.append(f"log line {number}: invalid reason-only follow-up")
            if {"initial", "initial_sure", "final", "reason_only"}.intersection(row):
                if (not all(isinstance(row.get(k), str) and row[k].strip() for k in ("initial", "final"))
                        or "initial_sure" not in row
                        or (row["initial_sure"] is not None and not isinstance(row["initial_sure"], bool))):
                    found.append(f"log line {number}: incomplete prompted answer")
            recorded.add((row.get("session"), row.get("item")))
        elif row.get("type") == "dispute":
            if (row.get("session"), row.get("item")) not in recorded or not row.get("note"):
                found.append(f"log line {number}: invalid dispute")
        else:
            found.append(f"log line {number}: unknown type {row.get('type')!r}")
    if found:
        print("\n".join(found))
        return 1
    print(f"ok: {len(items)} items, {len(attempts())} attempts")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="grasp.py", description="The record keeper for the grasp skill.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("home", help="create the record folder if needed and print its path").set_defaults(run=cmd_home)
    start = sub.add_parser("start", help="open a session and print its id")
    start.add_argument("command", choices=COMMANDS)
    start.add_argument("subject", nargs="?", help="what is being learned; a review may leave it out")
    start.add_argument("--target", help="what the learner wants to be able to do, in their words")
    start.add_argument("--quality", choices=QUALITIES, help="the ability the final task must demonstrate")
    start.set_defaults(run=cmd_start)
    resume = sub.add_parser("resume", help="list unfinished lessons, optionally for one subject")
    resume.add_argument("subject", nargs="?")
    resume.set_defaults(run=cmd_resume)
    finish = sub.add_parser("finish", help="save the next task or mark a lesson goal complete")
    finish.add_argument("session")
    ending = finish.add_mutually_exclusive_group(required=True)
    ending.add_argument("--next", help="the next concrete task toward the target")
    ending.add_argument("--complete", action="store_true")
    finish.set_defaults(run=cmd_finish)
    add = sub.add_parser("add", help="check and store practice items, one JSON object per line on stdin")
    add.add_argument("subject")
    add.add_argument("--file")
    add.add_argument("--met", action="store_true", help="the learner has read this material today and asked to keep it")
    add.set_defaults(run=cmd_add)
    item = sub.add_parser("item", help="show only the question from a saved item")
    item.add_argument("id")
    item.add_argument("--reveal", action="store_true", help="include the key and grading rule after the attempt")
    item.set_defaults(run=cmd_item)
    subject_map = sub.add_parser("map", help="save a subject's map, read from stdin")
    subject_map.add_argument("subject")
    subject_map.add_argument("--file")
    subject_map.add_argument("--show", action="store_true", help="print the saved map")
    subject_map.add_argument("--replace", action="store_true", help="save over an existing map, after reading it")
    subject_map.set_defaults(run=cmd_map)
    record = sub.add_parser("record", help="record one attempt")
    record.add_argument("session")
    record.add_argument("item")
    record.add_argument("result", choices=["got", "missed", "unresolved"])
    record.add_argument("--sure", choices=CONFIDENCE, default="unstated", help="confidence in the graded answer")
    record.add_argument("--initial", help="first choice before a follow-up")
    record.add_argument("--reason", help="reason supplied for the unchanged first choice without a hint")
    record.add_argument("--prompted", action="store_true", help="a hint came before the first answer")
    record.add_argument("--initial-sure", choices=CONFIDENCE, help="confidence in the first choice")
    record.add_argument("--final", help="completed answer after the prompt, before feedback")
    record.add_argument("--note")
    record.add_argument("--observed", action="store_true", help="the learner carried out the item's observable check")
    record.set_defaults(run=cmd_record)
    dispute = sub.add_parser("dispute", help="withdraw the last grade for this session and item")
    dispute.add_argument("session")
    dispute.add_argument("item")
    dispute.add_argument("--note", required=True)
    dispute.set_defaults(run=cmd_dispute)
    card = sub.add_parser("card", help="print the result card for a session")
    card.add_argument("session", nargs="?", help="defaults to the session with the latest attempt")
    card.add_argument("--brief", action="store_true", help="show scores, unfinished work and review date")
    card.set_defaults(run=cmd_card)
    export = sub.add_parser("export", help="save an offline HTML flashcard deck")
    scope = export.add_mutually_exclusive_group(required=True)
    scope.add_argument("--session", help="items attempted in this session, in first attempt order")
    scope.add_argument("--subject", help="all items saved for this subject")
    scope.add_argument("--all", action="store_true", help="all saved items")
    export.add_argument("--output", required=True, type=Path, help="new .html file outside the record folder")
    export.set_defaults(run=cmd_export)
    due = sub.add_parser("due", help="list what is due for a test today")
    due.add_argument("--json", action="store_true")
    due.add_argument("--all", action="store_true", help="include what is not due yet")
    due.set_defaults(run=cmd_due)
    sub.add_parser("progress", help="rebuild and print the progress page").set_defaults(run=cmd_progress)
    sub.add_parser("validate", help="check every item and the log").set_defaults(run=cmd_validate)
    args = parser.parse_args(argv)
    try:
        # A caller still composing a lesson must not block another session.
        if args.cmd == "add" or (args.cmd == "map" and not args.show):
            args.text = Path(args.file).read_text() if args.file else sys.stdin.read()
        with record_lock(create=args.cmd != "export"):
            return args.run(args) or 0
    except (Problem, OSError) as problem:
        print(f"grasp: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
