#!/usr/bin/env python3
"""List git working copies and clean the ones that are safe to remove. Standard library only.

  sweep.py            show every working copy: branch, dirty?, unpushed?, safe to remove?
  sweep.py --apply    push nothing, remove only copies that are clean AND fully pushed
Stopping old runs and clearing remote build folders depend on your machines: do them by hand
or add commands to your own wrapper; see SKILL.md 掃除.
"""
import argparse
import os
import subprocess
import sys


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd)
    return r.returncode, r.stdout.strip()


def worktrees():
    code, out = git("worktree", "list", "--porcelain")
    if code != 0:
        print("not a git repository")
        sys.exit(1)
    items, cur = [], {}
    for line in out.splitlines() + [""]:
        if not line:
            if cur:
                items.append(cur)
            cur = {}
            continue
        key, _, val = line.partition(" ")
        cur[key] = val
    here = os.path.realpath(git("rev-parse", "--show-toplevel")[1])
    # the first is the main working copy; never touch the one we are standing in
    return [w for w in items[1:] if os.path.realpath(w["worktree"]) != here]


def inspect(wt):
    path = wt["worktree"]
    _, dirty = git("status", "--porcelain", cwd=path)
    code, ahead = git("rev-list", "--count", "@{u}..HEAD", cwd=path)
    unpushed = (code != 0) or ahead != "0"  # no upstream counts as unpushed
    return {"path": path, "branch": wt.get("branch", "(detached)"), "dirty": bool(dirty), "unpushed": unpushed}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    for info in map(inspect, worktrees()):
        safe = not info["dirty"] and not info["unpushed"]
        print(("REMOVE " if safe else "KEEP   ") + info["path"] + "  " + info["branch"]
              + ("  dirty" if info["dirty"] else "") + ("  unpushed" if info["unpushed"] else ""))
        if safe and args.apply:
            code, _ = git("worktree", "remove", info["path"])
            print("  removed" if code == 0 else "  could not remove")


if __name__ == "__main__":
    main()
