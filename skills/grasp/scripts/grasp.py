#!/usr/bin/env python3
"""The record keeper for the grasp skill.

The agent teaches and grades. This script owns every date and every number:
what is due, what was attempted, and what the progress page says.
Standard library only.
"""
import argparse
import ast
import datetime as dt
import json
import operator
import os
import re
import sys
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
COMMANDS = ["check", "learn", "keep", "review"]
DEFAULT_GAPS = [2, 7, 21, 60]
REQUIRED = ["idea", "quality", "technique", "question", "answer", "rule", "source", "check"]


class Problem(Exception):
    pass


def home():
    return Path(os.environ.get("GRASP_HOME") or Path.home() / "grasp")


def today():
    forced = os.environ.get("GRASP_TODAY")
    return dt.date.fromisoformat(forced) if forced else dt.date.today()


def slug(text):
    out = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if not out:
        raise Problem(f"cannot make a name from {text!r}")
    return out


def ensure_home():
    root = home()
    (root / "subjects").mkdir(parents=True, exist_ok=True)
    config = root / "config.json"
    if not config.exists():
        config.write_text(json.dumps({"version": 1, "gaps_days": DEFAULT_GAPS}, indent=2) + "\n")
    log = root / "log.jsonl"
    if not log.exists():
        log.write_text("")
    return root


def gaps():
    try:
        found = json.loads((home() / "config.json").read_text()).get("gaps_days")
    except (OSError, ValueError):
        found = None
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
    with path.open("a") as handle:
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


def attempts():
    return [row for row in log_rows() if row.get("type") == "attempt"]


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


def item_problems(item):
    found = []
    for field in REQUIRED:
        value = item.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            found.append(f"missing {field}")
    if found:
        return found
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
            except Problem as error:
                found.append(str(error))
            except (TypeError, ValueError):
                found.append("expect must be a number")
    elif kind == "source":
        if not str(check.get("url", "")).startswith(("http://", "https://")) or not str(check.get("quote", "")).strip():
            found.append("a source check needs url and the quote that supports the answer")
    elif kind == "observable":
        if not str(check.get("how", "")).strip():
            found.append("an observable check needs how: what the learner can do to see the answer for themselves")
    return found


def idea_key(row):
    return (row["subject"], row["idea"])


def idea_states(rows=None):
    """Per idea: last attempt date, streak of passes after a delay, next due date."""
    states = {}
    ladder = gaps()
    for row in rows if rows is not None else attempts():
        state = states.setdefault(idea_key(row), {"last": None, "streak": 0, "items": [], "attempts": 0})
        if row.get("delayed"):
            state["streak"] = state["streak"] + 1 if row["result"] == "got" else 0
        state["last"] = row["date"]
        state["attempts"] += 1
        if row["item"] not in state["items"]:
            state["items"].append(row["item"])
        state["last_item"] = row["item"]
    for state in states.values():
        gap = ladder[min(state["streak"], len(ladder) - 1)]
        state["due"] = (dt.date.fromisoformat(state["last"]) + dt.timedelta(days=gap)).isoformat()
    # An idea that was saved but never attempted is first tested one gap after it was saved.
    for item in all_items().values():
        key = (item["subject"], item["idea"])
        if key in states:
            continue
        first = (dt.date.fromisoformat(item["created"]) + dt.timedelta(days=ladder[0])).isoformat()
        states[key] = {"last": None, "streak": 0, "items": [], "attempts": 0, "last_item": None, "due": first}
    return states


def is_delayed(item, rows):
    """A test counts as delayed when the idea was last met on an earlier day.

    Meeting it means an attempt, or for a saved idea with no attempt, the day it was saved.
    """
    earlier = [row for row in rows if idea_key(row) == (item["subject"], item["idea"])]
    last_met = earlier[-1]["date"] if earlier else item["created"]
    return last_met < today().isoformat()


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
    subject = slug(args.subject or "review")
    stamp = dt.datetime.now().strftime("%H%M%S")
    session = f"{today().isoformat()}-{stamp}-{args.command}"
    row = {"type": "session", "session": session, "command": args.command, "subject": subject,
           "date": today().isoformat()}
    if args.target:
        row["target"] = args.target
    append_jsonl(home() / "log.jsonl", row)
    print(session)


def cmd_add(args):
    ensure_home()
    subject = slug(args.subject)
    text = Path(args.file).read_text() if args.file else sys.stdin.read()
    incoming = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            raise Problem(f"line {number} is not valid JSON; nothing was added")
        if not isinstance(item, dict):
            raise Problem(f"line {number} is not an object; nothing was added")
        bad = item_problems(item)
        if bad:
            raise Problem(f"line {number}: " + "; ".join(bad) + ". Nothing was added.")
        incoming.append(item)
    if not incoming:
        raise Problem("no items given; send one JSON object per line")
    path = items_path(subject)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = len(read_jsonl(path))
    for item in incoming:
        count += 1
        item["idea"] = slug(item["idea"])
        row = {"id": f"{subject}-{count}", "subject": subject, "created": today().isoformat()}
        row.update({key: item[key] for key in REQUIRED})
        append_jsonl(path, row)
        print(f"{row['id']}  {row['quality']}  {row['idea']}")


def cmd_record(args):
    ensure_home()
    session = session_row(args.session)
    item = all_items().get(args.item)
    if not item:
        raise Problem(f"no item {args.item!r}; add it first with: grasp.py add <subject>")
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
        "sure": args.sure == "yes",
        "delayed": is_delayed(item, rows),
        "checked": item["check"]["kind"] != "none",
    }
    if args.note:
        row["note"] = args.note
    append_jsonl(home() / "log.jsonl", row)
    state = idea_states(rows + [row])[idea_key(row)]
    print(f"recorded {item['id']}: {args.result}; next test of {item['idea']} on {state['due']}")


def card_text(session):
    info = session_row(session)
    rows = [row for row in attempts() if row["session"] == session]
    if not rows:
        raise Problem(f"session {session} has no recorded attempts yet")
    total = len(rows)
    got = sum(row["result"] == "got" for row in rows)
    sure = sum(row["sure"] for row in rows)
    sure_wrong = sum(row["sure"] and row["result"] == "missed" for row in rows)
    unsure_right = sum((not row["sure"]) and row["result"] == "got" for row in rows)
    title = info["subject"].replace("-", " ")
    head = f"{info['command']} · {nice_date(info['date'])}"
    lines = [f"{title}{' ' * max(2, 58 - len(title) - len(head))}{head}", ""]
    if info.get("target"):
        lines += [f"  target: {info['target']}", ""]
    lines.append(f"  you were sure of   {sure} of {total}")
    lines.append(f"  you got            {got} of {total}")
    lines.append("")
    width = max(len(row["quality"]) for row in rows)
    for row in rows:
        mark = "got it" if row["result"] == "got" else "missed"
        flag = ""
        if row["sure"] and row["result"] == "missed":
            flag = "  (you were sure)"
        elif not row["sure"] and row["result"] == "got":
            flag = "  (you were not sure)"
        lines.append(f"  {row['quality']:<{width}}  {mark:<6}  {row.get('note', '')}{flag}".rstrip())
    lines += ["", "  one question per row: a first reading, not a verdict.", ""]
    if sure_wrong:
        lines.append(f"  sure and wrong: {sure_wrong}. These are the ones to revisit first.")
    if unsure_right:
        lines.append(f"  right but not sure: {unsure_right}. Worth one more look.")
    tested = {row["quality"] for row in rows}
    untested = [quality for quality in QUALITIES if quality not in tested]
    if not any(row["delayed"] for row in rows):
        untested.insert(0, "retention")
    if untested:
        lines.append(f"  not tested today: {', '.join(untested)}")
        if "retention" in untested:
            lines.append("  retention can only be tested after a delay.")
    unchecked = sum(not row.get("checked") for row in rows)
    if unchecked:
        lines.append(f"  {unchecked} of {total} answer keys had no independent check. Treat those results as provisional.")
    states = idea_states()
    due = min(states[idea_key(row)]["due"] for row in rows)
    lines.append(f"  next test: {nice_date(due)}. To take it, say: review")
    return "\n".join(lines)


def cmd_card(args):
    ensure_home()
    print(card_text(args.session))
    write_progress()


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
            "last_item": state.get("last_item"),
            "items": candidates,
            "unused_items": [item_id for item_id in candidates if item_id not in state["items"]],
        })
    return out


def cmd_due(args):
    ensure_home()
    rows = due_list(include_all=args.all)
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    if not rows:
        states = idea_states()
        if states:
            print(f"Nothing is due today. Next test: {nice_date(min(state['due'] for state in states.values()))}.")
        else:
            print("Nothing recorded yet. Start with: check <something you think you know>")
        return
    for row in rows:
        fresh = f"; unused items: {', '.join(row['unused_items'])}" if row["unused_items"] else "; no unused item, write one in a new setting"
        print(f"{row['subject']} / {row['idea']}  due {row['due']}  last item {row['last_item']}{fresh}")


def progress_text():
    rows = attempts()
    lines = ["# Progress", "", f"Rebuilt on {nice_date(today().isoformat())} by grasp.py. Do not edit by hand.", ""]
    states = idea_states(rows)
    if not states:
        lines.append("Nothing recorded yet.")
        return "\n".join(lines) + "\n"
    for subject in sorted({key[0] for key in states}):
        mine = [row for row in rows if row["subject"] == subject]
        waiting = sum(1 for key, state in states.items() if key[0] == subject and not state["attempts"])
        lines += [f"## {subject.replace('-', ' ')}", "", "| Quality | Last 5 attempts | Latest |", "|---|---|---|"]
        for quality in QUALITIES:
            tagged = [row for row in mine if row["quality"] == quality]
            if not tagged:
                lines.append(f"| {quality} | not tested | |")
                continue
            recent = tagged[-5:]
            lines.append(f"| {quality} | {sum(r['result'] == 'got' for r in recent)} of {len(recent)} | "
                         f"{'got it' if tagged[-1]['result'] == 'got' else 'missed'} on {tagged[-1]['date']} |")
        delayed = [row for row in mine if row["delayed"]]
        if delayed:
            lines.append(f"| retention | {sum(r['result'] == 'got' for r in delayed)} of {len(delayed)} after a delay | "
                         f"{'got it' if delayed[-1]['result'] == 'got' else 'missed'} on {delayed[-1]['date']} |")
        else:
            lines.append("| retention | not tested: needs a delay | |")
        sure = [row for row in mine if row["sure"]]
        unsure = [row for row in mine if not row["sure"]]
        lines.append("")
        if waiting:
            lines.append(f"{waiting} saved idea{'s' if waiting != 1 else ''} waiting for a first test.")
        if mine:
            lines += [f"When you were sure: right {sum(r['result'] == 'got' for r in sure)} of {len(sure)}. "
                          f"When you were not sure: right {sum(r['result'] == 'got' for r in unsure)} of {len(unsure)}."]
        unchecked = sum(not row.get("checked") for row in mine)
        if unchecked:
            lines.append(f"{unchecked} of {len(mine)} results rest on an answer key with no independent check.")
        due = min(state["due"] for key, state in states.items() if key[0] == subject)
        lines += [f"Next test: {due}.", ""]
    return "\n".join(lines) + "\n"


def write_progress():
    (home() / "PROGRESS.md").write_text(progress_text())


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
    for number, row in enumerate(log_rows(), 1):
        if row.get("type") == "session":
            sessions.add(row.get("session"))
        elif row.get("type") == "attempt":
            if row.get("item") not in items:
                found.append(f"log line {number}: attempt on unknown item {row.get('item')!r}")
            if row.get("session") not in sessions:
                found.append(f"log line {number}: attempt in unknown session {row.get('session')!r}")
            if row.get("result") not in ("got", "missed"):
                found.append(f"log line {number}: result must be got or missed")
        else:
            found.append(f"log line {number}: unknown type {row.get('type')!r}")
    if found:
        print("\n".join(found))
        return 1
    print(f"ok: {len(items)} items, {len(attempts())} attempts")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="grasp.py", description="The record keeper for the grasp skill.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("home", help="create the learning folder if needed and print its path").set_defaults(run=cmd_home)
    start = sub.add_parser("start", help="open a session and print its id")
    start.add_argument("command", choices=COMMANDS)
    start.add_argument("subject", nargs="?", help="what is being learned; a review may leave it out")
    start.add_argument("--target", help="what the learner wants to be able to do, in their words")
    start.set_defaults(run=cmd_start)
    add = sub.add_parser("add", help="check and store practice items, one JSON object per line on stdin")
    add.add_argument("subject")
    add.add_argument("--file")
    add.set_defaults(run=cmd_add)
    record = sub.add_parser("record", help="record one attempt")
    record.add_argument("session")
    record.add_argument("item")
    record.add_argument("result", choices=["got", "missed"])
    record.add_argument("--sure", choices=["yes", "no"], required=True)
    record.add_argument("--note")
    record.set_defaults(run=cmd_record)
    card = sub.add_parser("card", help="print the result card for a session")
    card.add_argument("session")
    card.set_defaults(run=cmd_card)
    due = sub.add_parser("due", help="list what is due for a test today")
    due.add_argument("--json", action="store_true")
    due.add_argument("--all", action="store_true", help="include what is not due yet")
    due.set_defaults(run=cmd_due)
    sub.add_parser("progress", help="rebuild and print the progress page").set_defaults(run=cmd_progress)
    sub.add_parser("validate", help="check every item and the log").set_defaults(run=cmd_validate)
    args = parser.parse_args(argv)
    try:
        return args.run(args) or 0
    except Problem as problem:
        print(f"grasp: {problem}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
