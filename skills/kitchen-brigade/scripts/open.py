#!/usr/bin/env python3
"""Opening a kitchen: the order sheet is the script. Standard library only.

  open.py lay <project>    put the order sheet, roster, shared rules and tickets/ there
  open.py next <project>   the one thing to do now

It only reads the sheet and says. It stops nobody and keeps no log.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kitchen_dir import find_kitchen_dir  # noqa: E402

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
KINDS = {"見る": "見る", "look": "見る", "決める": "決める", "decide": "決める", "見せる": "見せる",
         "show": "見せる", "まとめ役": "まとめ役", "sous": "まとめ役", "作る": "作る", "make": "作る"}
NEEDED = ("見る", "決める", "見せる", "まとめ役")  # rows that stand before the first making row
COLUMNS = {"step": ("段", "step"), "kind": ("種類", "kind"), "what": ("何を", "what"),
           "gate": ("印", "until"), "done": ("済", "done")}
SAY = {
    "見る": "段 {step}（見る）: {what}。見て戻ったら「済み」の欄に一言。",
    "決める": "段 {step}（決める）: {what}。決めたら「済み」の欄に一言。",
    "見せる": "決めた事を、この紙と一緒に依頼主に見せて、作らずに待つ。「はい」が返ったら、その言葉を段 {step} の「済み」に「」で写す。",
    "まとめ役": "段 {step}: まとめ役（スーシェフ）を一人出して「済み」に名を書く。置かないなら `置かない: 訳`。",
    "作る": "段 {step}（作る）: {what}。伝票を書いて役に出し、できたら「済み」の欄に一言。",
}


def read(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def sheet_path(root, kitchen):
    """Where the roster says; else beside the roster (older kitchens); else where the client can find it."""
    found = re.search(r"順番の紙\s*[:：]\s*`?([^<\s`（(。、][^\n`（(。、]*)", read(kitchen / "brigade.md"))
    if found:
        named = found.group(1).strip()
        return next((p for p in (root / named, kitchen / named) if p.is_file()), root / named)
    beside = kitchen / "order.md"
    return beside if beside.is_file() else root / "plan" / "order.md"


def rows(sheet):
    """Rows of the table that has a kind column; [] for a sheet without kinds."""
    columns, out = None, []
    for line in sheet.splitlines():
        if not line.lstrip().startswith("|"):
            columns = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if "種類" in cells or "kind" in cells:
            columns = {key: next((i for i, c in enumerate(cells) if any(w in c for w in words)), None)
                       for key, words in COLUMNS.items()}
        elif columns:
            row = {k: cells[i] if i is not None and i < len(cells) else "" for k, i in columns.items()}
            if row["kind"] in KINDS:
                out.append({**row, "kind": KINDS[row["kind"]]})
    return out


def is_done(row):
    if row["kind"] != "見せる":
        return bool(row["done"])
    # Only the client's own words count: quoted, and not a guess.
    return bool(re.search(r"「[^」]+」|\"[^\"]+\"", row["done"])) and not re.match(r"仮\s*[:：]", row["done"])


def step_now(sheet):
    found = re.search(r"^.*?(?:いまの段|いま|\bnow)\s*[:：].*$", sheet, re.M | re.I)
    return found.group(0).strip("# ") if found else "この紙に「いまの段:」の行が無い。一行足す。"


def missing(sheet):
    """The first thing that is not on the sheet yet."""
    table = rows(sheet)
    if not table:
        return step_now(sheet)
    words = re.search(r"依頼主の最初の言葉.*\n\s*>[ \t]*([^<\s].*)", sheet)
    if not words:
        return "依頼主の最初の言葉を、そのまま紙の頭の `>` の行に写す。"
    if any(r["what"].startswith("<") or r["gate"].startswith("<") for r in table):
        return "段を書き（<> の所を埋める）、書けたらこの紙を依頼主に見せる。これが最初の便り。"
    kinds = [r["kind"] for r in table]
    before = kinds[:kinds.index("作る")] if "作る" in kinds else kinds
    absent = [k for k in NEEDED if k not in before] + ([] if "作る" in kinds else ["作る"])
    if absent:
        return "紙に「%s」の段が無い。表に行を足す（見る、決める、見せる、まとめ役、作るの順）。" % absent[0]
    for row in table:
        if not is_done(row):
            return SAY[row["kind"]].format(**row)
    return "全部の段が済んでいる。次の段を行に足すか、できた物を依頼主に見せる。"


def next_step(root, kitchen):
    sheet = sheet_path(root, kitchen)
    text = read(sheet)
    if not text:
        return "順番の紙が無い。`python3 %s lay %s` で置く。" % (Path(__file__).resolve(), root)
    return "%s\n紙: %s" % (missing(text), sheet)


def lay(root, kitchen):
    """Put the starting papers there; never overwrite."""
    (kitchen / "tickets").mkdir(parents=True, exist_ok=True)
    for template, target in (("order.md", sheet_path(root, kitchen)), ("brigade.md", kitchen / "brigade.md"),
                             ("kitchen.md", kitchen / "kitchen.md")):
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TEMPLATES / template, target)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("lay", "next"))
    ap.add_argument("project", type=Path)
    a = ap.parse_args(argv)
    root = a.project.resolve()
    kitchen = find_kitchen_dir(root)
    if a.command == "lay":
        lay(root, kitchen)
    print(next_step(root, kitchen))


if __name__ == "__main__":
    main()
