"""Where the kitchen's files live. Shared by notes.py and codemap.py. Standard library only.

The project root is $KITCHEN_ROOT, else the git top level, else the current folder.
The kitchen folder (holds agent-memory/ and cache/) is $KITCHEN_DIR (relative to the root,
or absolute), else the first of .claude .agents .codex .gemini .opencode that already holds
agent-memory/, else the first that already holds board.json, else .claude or .agents if it exists, else .agents.
"""
import os
import subprocess
from pathlib import Path

CANDIDATES = (".claude", ".agents", ".codex", ".gemini", ".opencode")


def find_root():
    env = os.environ.get("KITCHEN_ROOT")
    if env:
        return Path(env)
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True)
        return Path(out.stdout.strip())
    except (subprocess.CalledProcessError, FileNotFoundError):
        return Path.cwd()


def find_kitchen_dir(root):
    env = os.environ.get("KITCHEN_DIR")
    if env:
        return Path(env) if os.path.isabs(env) else root / env
    for name in CANDIDATES:
        if (root / name / "agent-memory").is_dir():
            return root / name
    for name in CANDIDATES:
        if (root / name / "board.json").is_file():
            return root / name
    for name in (".claude", ".agents"):
        if (root / name).is_dir():
            return root / name
    return root / ".agents"
