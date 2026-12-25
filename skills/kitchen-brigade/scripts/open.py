#!/usr/bin/env python3
"""Opening a kitchen: the script, and the door that keeps to it. Standard library only.

  open.py lay <project>                 put the order sheet, roster, shared rules and tickets/ there
  open.py next <project>                the one thing to do now
  open.py door <project> [--ticket t] [--send name] [--transcript log]
                                        why a cook may not go out (exit 1), or nothing (exit 0);
                                        --send records the cook when it may go

Every rule of the door answers a failure seen in a real opening (tests/test_open.py replays them).
Do not add a rule without one.
"""
import argparse
import json
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kitchen_dir import find_kitchen_dir  # noqa: E402

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
KINDS = {"見る": "look", "決める": "decide", "作る": "make", "look": "look", "decide": "decide", "make": "make"}
YES = re.compile(r"""「[^」]+」|"[^"]+"|^仮\s*[:：]""")  # the client's words, or a stated assumption
NOW = re.compile(r"(いまの段|いま|\bnow)\s*[:：]\s*[^<\s*]|^#.*\bnow\b", re.I | re.M)
SOUS = re.compile(r"(?<![a-z])sous(?![a-z])|スーシェフ", re.I)
RULES_LIMIT, KB = 7 * 1024, 1024
BLOCK, LOOK = 16 * 1024 * 1024, 128 * 1024 * 1024  # a long chat grows by about a megabyte a minute
HUMAN, STAMP = b'"kind":"human"', re.compile(rb'"timestamp":"([^"]+)"')


def read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def field(text, label):
    """The value of a `label: value` line, or '' when absent or still a <blank>."""
    found = re.search(label + r"\s*[:：]\s*`?([^<\s`（(][^\n`（(]*)", text)
    return found.group(1).strip() if found else ""


def sheet_path(root, kitchen):
    named = field(read(kitchen / "brigade.md"), "順番の紙")
    if not named:
        return kitchen / "order.md"
    return next((p for p in (root / named, kitchen / named) if p.is_file()), root / named)


def rows(sheet):
    """Rows of the table that has a kind column; [] for a sheet without kinds."""
    cols, out = None, []
    for line in sheet.splitlines():
        if not line.lstrip().startswith("|"):
            cols = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if "種類" in cells or "kind" in cells:
            cols = {key: next((i for i, c in enumerate(cells) if any(w in c for w in words)), None)
                    for key, words in (("step", ("段", "step")), ("kind", ("種類", "kind")), ("what", ("何を", "what")),
                                       ("yes", ("はい", "yes")), ("ticket", ("伝票", "ticket")))}
        elif cols:
            row = {k: cells[i] if i is not None and i < len(cells) else "" for k, i in cols.items()}
            number = re.match(r"\d+[a-z]?", row["step"])
            if number and row["kind"] in KINDS:
                out.append({**row, "step": number.group(0), "kind": KINDS[row["kind"]]})
    return out


def has_yes(row):
    return bool(YES.search(row["yes"]))


def step_of(ticket):
    head = "\n".join(read(ticket).splitlines()[:6]) if ticket else ""
    found = re.search(r"(?:段|\bstep)\s*[:：]\s*(\d+[a-z]?)", head)
    return found.group(1) if found else ""


def sent(kitchen):
    return [line.split("\t") for line in read(kitchen / "cache" / "sent.tsv").splitlines()]


def sous_settled(kitchen):
    return any(SOUS.search(r[1]) for r in sent(kitchen) if len(r) > 1) or bool(field(read(kitchen / "brigade.md"), "置かない"))


def cache(kitchen):
    folder = kitchen / "cache"
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n", encoding="utf-8")
    return folder


def blocks_from_end(path):
    """Whole lines of a transcript, a block at a time, newest block first."""
    size = path.stat().st_size
    end, floor = size, max(0, size - LOOK)
    with path.open("rb") as f:
        while end > floor:
            start = max(floor, end - BLOCK)
            f.seek(start)
            block = f.read(end - start)
            cut = block.find(b"\n") + 1 if start else 0  # a line cut in two belongs to the earlier block
            yield block[cut:]
            end = start + cut if 0 < cut < len(block) else start


def remark(line):
    """(time, text) when the line is something the client typed, else None."""
    try:
        entry = json.loads(line)
        body = entry.get("attachment") or entry
        if (body.get("origin") or {}).get("kind") != "human":
            return None
        content = body.get("prompt") or (entry.get("message") or {}).get("content") or ""
        text = content if isinstance(content, str) else " ".join(c.get("text", "") for c in content if isinstance(c, dict))
        when = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
    except (ValueError, KeyError, AttributeError):
        return None
    return (when, " ".join(text.split())) if text.strip() else None


def remarks_since(transcript, since):
    """What the client typed after `since`, oldest first. Looks back by time, not by size."""
    path = Path(transcript) if transcript else None
    if not path or not path.is_file():
        return []
    stamp = datetime.fromtimestamp(since, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S").encode()
    found = set()
    for block in blocks_from_end(path):
        found.update(r for r in map(remark, (x for x in block.split(b"\n") if HUMAN in x)) if r and r[0] > since)
        # Lines are not strictly in order, so stop only when a whole block is older than the sheet.
        if max(STAMP.findall(block), default=stamp) < stamp:
            break
    return sorted(found)


def once(kitchen, sheet, transcript, kinds):
    """Rules 4 and 5 (5 only where the sheet has kinds): said once, then the same call goes through."""
    path = cache(kitchen) / "door.json"
    said = json.loads(read(path) or "{}")
    now, reasons = dict(said), []
    size = len((kitchen / "kitchen.md").read_bytes()) if (kitchen / "kitchen.md").is_file() else 0
    level = (size - RULES_LIMIT) // KB + 1 if size > RULES_LIMIT else 0
    if level > said.get("rules", 0):
        reasons.append("共通の決まりが %.1f KB（目安は 7 KB）。足す前に、経緯を札へ移す。" % (size / KB))
        now["rules"] = level
    new = remarks_since(transcript, max(sheet.stat().st_mtime, said.get("remark", 0))) if kinds else []
    if new:
        first = new[0][1][:30]
        reasons.append("順番の紙の後に依頼主の一言がある（「%s」ほか %d 件）。どの段の話かを紙に入れてから。" % (first, len(new) - 1))
        now["remark"] = new[-1][0]
    if now != said:
        path.write_text(json.dumps(now), encoding="utf-8")
    return reasons


def door(root, kitchen, ticket=None, name="", transcript=None):
    """Reasons the door is shut, one sentence each; [] is open."""
    sheet = sheet_path(root, kitchen)
    text = read(sheet)
    if not text:
        return ["順番の紙が無い（%s）。`open.py lay` で置いてから役を立てる。" % sheet.name]
    if not NOW.search(text):
        return ["順番の紙に「いまの段: …」の行が無い。いまどの段かを書いてから役を立てる。"]
    table = rows(text)
    if not ticket or not ticket.is_file():
        return []
    if table and not SOUS.search(name + " " + ticket.stem):
        step = step_of(ticket)
        at = next((i for i, r in enumerate(table) if r["step"] == step), None)
        if at is None:
            path = cache(kitchen) / "nostep"
            if str(ticket) not in read(path).splitlines():
                path.write_text(read(path) + "%s\n" % ticket, encoding="utf-8")
                return ["伝票の状態の行に、順番の紙に在る段が無い。`段: N` を書く。"]
        elif table[at]["kind"] == "make":
            before = table[:at]
            waiting = [r["step"] for r in before if (r["kind"] == "decide" or "要る" in r["yes"]) and not has_yes(r)]
            if waiting:
                return ["段 %s の「はい」がまだ無いので、段 %s は作れない。依頼主の言葉を「」で欄に写すか、`仮: 訳` を書く。" % (waiting[0], step)]
            if not {"look", "decide"} <= {r["kind"] for r in before}:
                return ["段 %s の前に、見る段と決める段が紙に無い。" % step]
            others = {(r[1], r[4]) for r in sent(kitchen) if len(r) > 4 and r[2] == "make"} - {(flat(name), flat(ticket))}
            if len(others) >= 3 and not sous_settled(kitchen):
                return ["作る役の四人目の前に、スーシェフを出す（名簿に名があるだけでは足りない。置かないなら名簿に `置かない: 訳`）。"]
    return once(kitchen, sheet, transcript, bool(table))


def flat(value):
    return " ".join(str(value).split())


def record(root, kitchen, name, ticket=None):
    step = step_of(ticket)
    kind = next((r["kind"] for r in rows(read(sheet_path(root, kitchen))) if r["step"] == step), "")
    clean = [flat(v) for v in (name, kind, step, ticket or "")]
    with (cache(kitchen) / "sent.tsv").open("a", encoding="utf-8") as f:
        f.write("\t".join([time.strftime("%F %T"), *clean]) + "\n")


def next_step(root, kitchen):
    sheet = sheet_path(root, kitchen)
    text = read(sheet)
    if not text:
        return "順番の紙が無い。`open.py lay <project>` で置く。"
    table = rows(text)
    if not table:
        return "この紙には種類の列が無い。戸が見るのは「いま」の行だけ。"
    if re.search(r"^>\s*<", text, re.M) or "依頼主の最初の言葉" not in text:
        return "依頼主の最初の言葉を、そのまま順番の紙（%s）の頭に写す。" % sheet.name
    if not any(r["kind"] == "make" for r in table) or any(r["what"].startswith("<") for r in table):
        return "段を書く。見る、決める、作るの順で、それぞれ次へ進んでよい印も。"
    if not field(text, "依頼主に見せた") or not NOW.search(text):
        return "順番の紙を依頼主に見せ、返った言葉を「依頼主に見せた:」に写し、「いまの段:」を書く。"
    look = next((r for r in table if r["kind"] == "look"), None)
    if look and not look["ticket"] and not any(len(r) > 2 and r[2] == "look" for r in sent(kitchen)):
        return "見る役を出す（段 %s の伝票を書き、紙の伝票の欄に名を入れる）。" % look["step"]
    open_yes = next((r for r in table if r["kind"] == "decide" and not has_yes(r)), None)
    if open_yes:
        return "段 %s を決めて、依頼主の「はい」を取り、欄に言葉を「」で写す（待てないなら `仮: 訳`）。" % open_yes["step"]
    if not sous_settled(kitchen):
        return "スーシェフを出す（置かないなら名簿に `置かない: 訳`）。"
    return "作る役を出す。伝票の状態の行に `段: N`、紙の「いまの段:」をそこへ。"


def lay(root, kitchen):
    (kitchen / "tickets").mkdir(parents=True, exist_ok=True)
    for template, target in (("order.md", sheet_path(root, kitchen)), ("brigade.md", kitchen / "brigade.md"),
                             ("kitchen.md", kitchen / "kitchen.md")):
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(TEMPLATES / template, target)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("lay", "next", "door"))
    ap.add_argument("project", type=Path)
    ap.add_argument("--ticket", type=Path)
    ap.add_argument("--send", default="")
    ap.add_argument("--transcript")
    a = ap.parse_args(argv)
    root = a.project.resolve()
    kitchen = find_kitchen_dir(root)
    if a.command == "door":
        reasons = door(root, kitchen, a.ticket, a.send, a.transcript)
        if reasons:
            print("\n".join(reasons))
            return 1
        if a.send:
            record(root, kitchen, a.send, a.ticket)
        return 0
    if a.command == "lay":
        lay(root, kitchen)
    print(next_step(root, kitchen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
