#!/usr/bin/env python3
"""Claude Code PreToolUse hook on Agent: asks scripts/open.py whether this cook may go out.

It only stops the chef sending a cook from a folder that has a kitchen. Calls from inside an agent and
read-only agent types pass. Any error of its own lets the call through: it must never break other work.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

LOOKING_ONLY = {"Explore", "Plan", "web-fetch", "claude-code-guide", "statusline-setup"}
TICKET = re.compile(r"""[^\s`'"「」()（）、。]*tickets/[^\s`'"「」()（）、。]+\.md""")


def load():
    path = Path(__file__).resolve().parents[1] / "scripts" / "open.py"
    spec = importlib.util.spec_from_file_location("kitchen_open", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find(start, candidates):
    """(project root, kitchen folder) at or above `start`, stopping below the home folder."""
    for root in (start, *start.parents):
        if root == Path.home():
            break
        for name in candidates:
            if any((root / name / f).is_file() for f in ("brigade.md", "kitchen.md")):
                return root, root / name
    return None


def main():
    data = json.load(sys.stdin)
    args = data.get("tool_input") or {}
    if data.get("tool_name") != "Agent" or data.get("agent_id") or args.get("subagent_type") in LOOKING_ONLY:
        return
    opener = load()
    names = sys.modules["kitchen_dir"].CANDIDATES
    cwd = Path(data.get("cwd") or ".").resolve()
    tickets = (Path(p).expanduser() for p in TICKET.findall(args.get("prompt", "")))
    ticket = next((q for q in (p if p.is_absolute() else cwd / p for p in tickets) if q.is_file()), None)
    found = (ticket and find(ticket.resolve().parent, names)) or find(cwd, names)
    if not found:
        return
    name = " ".join(str(args.get(k) or "") for k in ("name", "subagent_type", "description"))
    reasons = opener.door(*found, ticket, name, data.get("transcript_path"))
    if reasons:
        answer = {"permissionDecision": "deny", "permissionDecisionReason": "\n".join(reasons)}
    else:
        opener.record(*found, name, ticket)
        note = opener.guess_note(*found, ticket)
        answer = {"additionalContext": note} if note else None
    if answer:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **answer}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:  # the door never breaks a launch
        print("kitchen-door: %s: %s" % (type(error).__name__, error), file=sys.stderr)
    sys.exit(0)
