#!/usr/bin/env python3
"""Completeness check of the library evaluation (feature 029): register, records and summary.

Reads `register.md`, `records/<id>.md` and `summary.md` of a spec folder (formats in specs/029-library-evaluation/data-model.md) and prints
one line per problem. `ERROR` is a rule violation (empty threshold, a state that excludes a candidate for its licence, a decided
candidate without a valid record, a candidate missing from the summary). `PENDING` is an evaluation without a final decision, including a
blocked candidate whose blocker is documented. The exit code is 1 on any error; with --final pending lines count as errors.

Usage:
    .venv/bin/python tools/eval_register_check.py specs/029-library-evaluation [--final]
"""
import argparse
import re
import sys
from pathlib import Path

COLUMNS = ["id", "area", "own", "baseline", "measure", "threshold", "group", "licence", "licence_cost", "state"]
STATES = ("registered", "measuring", "decided", "not runnable")
DECISIONS = ("ADOPT", "COMPLEMENT", "KEEP OWN", "NOT RUNNABLE", "BLOCKED")
REAL_DECISIONS = ("ADOPT", "COMPLEMENT", "KEEP OWN")
EXCLUDED = re.compile(r"skipp|exclud|licen[cs]", re.IGNORECASE)


def table_rows(text):
    """The first markdown table of `text` as a list of dicts keyed by the header cells."""
    rows = []
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            if rows:
                break
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    if not rows:
        return []
    header = [h.strip("` ").lower() for h in rows[0]]
    return [dict(zip(header, [c.strip("` ") for c in cells])) for cells in rows[1:]]


def section(text, title):
    """Text under the heading `## title` up to the next `## ` heading, stripped."""
    match = re.search(rf"^##\s+{re.escape(title)}\s*$(.*?)(?=^##\s|\Z)", text, re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else ""


def decision_word(text):
    first = next((line for line in section(text, "Decision").splitlines() if line.strip()), "")
    first = first.strip().lstrip("*_ ").upper()
    return next((d for d in sorted(DECISIONS, key=len, reverse=True) if first.startswith(d)), None)


def state_ok(state):
    return state in STATES or (state.startswith("blocked:") and state[len("blocked:"):].strip() != "")


def check_register(rows, problems):
    seen = set()
    for row in rows:
        ident = row.get("id", "")
        for column in COLUMNS:
            if column not in row:
                problems.append(f"ERROR register: missing column '{column}'")
                return
        if ident in seen:
            problems.append(f"ERROR {ident}: duplicate id")
        seen.add(ident)
        for column in ("threshold", "licence", "licence_cost", "measure", "own", "baseline"):
            if not row[column]:
                problems.append(f"ERROR {ident}: empty {column}")
        if EXCLUDED.search(row["state"]):
            problems.append(f"ERROR {ident}: candidate excluded for its licence or skipped ('{row['state']}')")
        elif not state_ok(row["state"]):
            problems.append(f"ERROR {ident}: unknown state '{row['state']}'")


def check_record(ident, state, folder, problems, pending):
    path = folder / "records" / f"{ident}.md"
    needs_record = state in ("decided", "not runnable")
    if not path.exists():
        if needs_record:
            problems.append(f"ERROR {ident}: state '{state}' but no record records/{ident}.md")
        else:
            pending.append(f"PENDING {ident}: no record yet (state '{state}')")
        return
    text = path.read_text()
    word = decision_word(text)
    if word is None:
        problems.append(f"ERROR {ident}: record has no valid Decision (one of {', '.join(DECISIONS)})")
    elif state == "decided" and word not in REAL_DECISIONS:
        problems.append(f"ERROR {ident}: state 'decided' needs a Decision of ADOPT, COMPLEMENT or KEEP OWN, record says {word}")
    elif state == "not runnable" and word != "NOT RUNNABLE":
        problems.append(f"ERROR {ident}: state 'not runnable' needs a Decision of NOT RUNNABLE, record says {word}")
    if not section(text, "Licence"):
        problems.append(f"ERROR {ident}: record has no Licence text")
    if state not in ("decided", "not runnable"):
        pending.append(f"PENDING {ident}: evaluation remains open (state '{state}')")


def check(folder, final=False):
    folder = Path(folder)
    problems, pending = [], []
    rows = table_rows((folder / "register.md").read_text())
    check_register(rows, problems)
    if problems and any("missing column" in p for p in problems):
        return problems
    summary = (folder / "summary.md").read_text() if (folder / "summary.md").exists() else None
    for row in rows:
        ident, state = row["id"], row["state"]
        check_record(ident, state, folder, problems, pending)
        if summary is not None and state != "registered" and not re.search(rf"(?<![\w-]){re.escape(ident)}(?![\w-])", summary):
            problems.append(f"ERROR {ident}: missing from summary.md")
    if final:
        problems += [p.replace("PENDING", "ERROR", 1) for p in pending]
        return problems
    return problems + pending


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("spec_dir")
    parser.add_argument("--final", action="store_true", help="count pending work as errors")
    args = parser.parse_args(argv)
    result = check(args.spec_dir, final=args.final)
    for line in result:
        print(line)
    errors = [p for p in result if p.startswith("ERROR")]
    print(f"{len(errors)} errors, {len(result) - len(errors)} pending")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
