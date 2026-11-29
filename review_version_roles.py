"""Compose an explicit role judgment from a reviewed mention list.

No scope selection, model inference, source applicability, or approval.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from retrieval_cli import load_manifest
from support_session import run_session
from version_role_review import ROLES, bind, inspect

def compose(question, case_id, *, question_trace, mentions_trace, assignments, assert_roles=False):
    if assert_roles is not True:
        raise ValueError("explicit caller role assertion required")
    if any(not isinstance(x, str) or not re.fullmatch(r"[0-9a-f]{64}", x)
           for x in (question_trace, mentions_trace)):
        raise ValueError("exact previously inspected question and mention digests required")
    current = inspect(question, case_id)
    if (question_trace, mentions_trace) != (current["question_sha256"], current["mentions_sha256"]):
        raise ValueError("stale question, case, or mention list")
    mentions = current["mentions"]
    if not isinstance(assignments, list) or not 1 <= len(assignments) <= 32:
        raise ValueError("one to thirty-two explicit ordinal:ROLE assignments required")
    chosen = []
    seen = set()
    for spec in assignments:
        if not isinstance(spec, str) or not re.fullmatch(r"[1-9][0-9]?:[A-Z_]+", spec):
            raise ValueError("expected exact ordinal:ROLE")
        ordinal, role = spec.split(":")
        n = int(ordinal)
        if n > len(mentions) or n in seen or role not in ROLES:
            raise ValueError("unknown or duplicate mention or invalid role")
        seen.add(n)
        m = mentions[n - 1]
        chosen.append({k: m[k] for k in ("start", "end", "literal")} | {"role": role})
    judgment = {k: current[k] for k in ("case_id", "question_sha256", "mentions_sha256")}
    judgment.update(review="CALLER_ASSERTED", assignments=chosen)
    # Check the exact payload using the existing authority; partial/conflicting role
    # review is allowed but the downstream binder will suppress its candidate.
    bind(question, judgment, case_id)
    return judgment

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("--question-trace", required=True)
    p.add_argument("--mentions-trace", required=True)
    p.add_argument("--assign", action="append", required=True)
    p.add_argument("--assert-roles", action="store_true")
    a = p.parse_args()
    try:
        session, _ = load_manifest(a.manifest)
        run_session(dict(session, evidence=[]))
        j = compose(session["question"], session["case_id"], question_trace=a.question_trace,
                    mentions_trace=a.mentions_trace, assignments=a.assign, assert_roles=a.assert_roles)
        sys.stdout.buffer.write((json.dumps(j, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode("utf-8"))
    except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError) as exc:
        raise SystemExit("invalid role composition: "+str(exc)) from None

if __name__ == "__main__":
    main()
