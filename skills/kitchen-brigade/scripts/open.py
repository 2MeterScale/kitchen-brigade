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
QUOTE = re.compile(r'「([^」]+)」|"([^"]+)"')  # the client's words in a yes cell
GUESS = re.compile(r"仮\s*[:：]")  # a yes cell that starts so is a stated assumption
NOW = re.compile(r"(いまの段|いま|\bnow)\s*[:：]\s*[^<\s*]|^#.*\bnow\b", re.I | re.M)
SOUS = re.compile(r"(?<![a-z])sous(?![a-z])|スーシェフ", re.I)
RULES_LIMIT, KB = 7 * 1024, 1024
BLOCK, LOOK = 16 * 1024 * 1024, 128 * 1024 * 1024  # a long chat grows by about a megabyte a minute
TYPED = (b'"kind":"human"', b'"promptSource":"sdk"')  # in a chat, and in a headless run
STAMP = re.compile(rb'"timestamp":"([^"]+)"')


def read(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def field(text, label):
    """The value of a `label: value` line, or '' when absent or still a <blank>."""
    found = re.search(label + r"\s*[:：]\s*`?([^<\s`（(][^\n`（(]*)", text)
    return found.group(1).strip() if found else ""


def sheet_path(root, kitchen):
    named = field(read(kitchen / "brigade.md"), "順番の紙")
    if not named:  # older kitchens keep it beside the roster; a new one where the client can find it
        old = kitchen / "order.md"
        return old if old.is_file() else root / "plan" / "order.md"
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


def quotes(cell):
    return [a or b for a, b in QUOTE.findall(cell)]


def is_guess(row):
    return bool(GUESS.match(row["yes"]))


def is_real(row):
    return not is_guess(row) and bool(quotes(row["yes"]))


def has_yes(row):
    return is_real(row) or is_guess(row)


def needs_yes(row):
    return row["kind"] == "decide" or "要る" in row["yes"]


def guesses(before):
    """Steps still standing on a guess: a real yes on a later row covers what came before it."""
    standing = []
    for row in before:
        if is_real(row):
            standing = []
        elif needs_yes(row) and is_guess(row):
            standing = [*standing, row["step"]]
    return standing


def position(table, step):
    return next((i for i, r in enumerate(table) if r["step"] == step), None)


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


def told(kitchen):
    """What the door has already said or settled."""
    return json.loads(read(kitchen / "cache" / "door.json") or "{}")


def remember(kitchen, **changes):
    (cache(kitchen) / "door.json").write_text(json.dumps({**told(kitchen), **changes}, ensure_ascii=False), encoding="utf-8")


def first_time(kitchen, keys):
    """The keys never seen before; they count as seen from now on."""
    seen = told(kitchen).get("seen", [])
    new = [k for k in dict.fromkeys(keys) if k not in seen]
    if new:
        remember(kitchen, seen=seen + new)
    return new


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
        kind = (body.get("origin") or {}).get("kind")
        # A headless run marks no origin: the prompt is a user entry from the SDK that the tool did not add.
        headless = (not kind and entry.get("type") == "user" and entry.get("promptSource") == "sdk"
                    and not any(entry.get(k) for k in ("isMeta", "isSidechain", "isCompactSummary")))
        if kind != "human" and not headless:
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
        found.update(r for r in map(remark, (x for x in block.split(b"\n") if any(t in x for t in TYPED))) if r and r[0] > since)
        # Lines are not strictly in order, so stop only when a whole block is older than the sheet.
        if max(STAMP.findall(block), default=stamp) < stamp:
            break
    return sorted(found)


def unheard(kitchen, table, transcript):
    """Quotes in yes cells that the client never typed here. Each quote is looked up only once."""
    if not transcript or not Path(transcript).is_file():
        return []
    claims = [(r["step"], q) for r in table if not is_guess(r) for q in quotes(r["yes"])]
    new = set(first_time(kitchen, ["quote:" + q for _, q in claims]))
    claims = [(step, q) for step, q in claims if "quote:" + q in new]
    if not claims:
        return []
    heard = "\0".join("".join(text.split()) for _, text in remarks_since(transcript, 0))
    return ["段 %s の「%s」は、この会話の依頼主の言葉に見当たらない。別の所で聞いたなら、どこでかを欄に。" % (step, q)
            for step, q in claims if "".join(q.split()) not in heard]


def once(kitchen, sheet, transcript, table):
    """Said once, then the same call goes through: unheard quotes, swollen rules, a remark not yet placed."""
    said, reasons = told(kitchen), unheard(kitchen, table, transcript)
    size = len((kitchen / "kitchen.md").read_bytes()) if (kitchen / "kitchen.md").is_file() else 0
    level = (size - RULES_LIMIT) // KB + 1 if size > RULES_LIMIT else 0
    if level > said.get("rules", 0):
        reasons.append("共通の決まりが %.1f KB（目安は 7 KB）。足す前に、経緯を札へ移す。" % (size / KB))
        remember(kitchen, rules=level)
    new = remarks_since(transcript, max(sheet.stat().st_mtime, said.get("remark", 0))) if table else []
    if new:
        first = new[0][1][:30]
        reasons.append("順番の紙の後に依頼主の一言がある（「%s」ほか %d 件）。どの段の話かを紙に入れる。" % (first, len(new) - 1))
        remember(kitchen, remark=new[-1][0])
    return [r + "同じ呼び出しを出し直せば通る。" for r in reasons]


def door(root, kitchen, ticket=None, name="", transcript=None):
    """Reasons the door is shut, one sentence each, each naming the sheet that was read; [] is open."""
    sheet = sheet_path(root, kitchen)
    return ["%s（紙: %s）" % (reason, sheet) for reason in shut(root, kitchen, sheet, ticket, name, transcript)]


def shut(root, kitchen, sheet, ticket, name, transcript):
    text = read(sheet)
    if not text:
        lay_it = "python3 %s lay %s" % (Path(__file__).resolve(), root)
        return ["順番の紙が無い。`%s` で置いてから役を立てる。" % lay_it]
    if not NOW.search(text):
        return ["順番の紙に「いまの段: …」の行が無い。その行を書いて、同じ呼び出しを出し直す。"]
    table = rows(text)
    if not ticket or not ticket.is_file():
        return []
    if table and not SOUS.search(name + " " + ticket.stem):
        step = step_of(ticket)
        at = position(table, step)
        if at is None:
            if first_time(kitchen, ["step:%s" % ticket]):
                return ["伝票の状態の行に、順番の紙に在る段が無い。`段: N` を書いて出し直す。"]
        elif table[at]["kind"] == "make":
            before = table[:at]
            waiting = [r["step"] for r in before if needs_yes(r) and not has_yes(r)]
            if waiting:
                return ["段 %s の「はい」がまだ無いので、段 %s は作れない。依頼主の言葉を「」で欄に写すか、`仮: 訳` を書く。" % (waiting[0], step)]
            standing = guesses(before)
            if len(standing) > 1:
                return ["段 %s も段 %s も仮のまま。依頼主の言葉を一つ取ってから（取れたら「」で欄に写す）。" % tuple(standing[:2])]
            if not {"look", "decide"} <= {r["kind"] for r in before}:
                return ["段 %s の前に、見る段と決める段が紙に無い。その行を足す。" % step]
            others = {r[4] for r in sent(kitchen) if len(r) > 4 and r[2] == "make"} - {flat(ticket)}
            if len(others) >= 3 and not sous_settled(kitchen):
                return ["作る伝票の四枚目の前に、スーシェフを出す（名簿に名があるだけでは足りない。置かないなら名簿に `置かない: 訳`）。"]
    return once(kitchen, sheet, transcript, table)


def guess_note(root, kitchen, ticket):
    """What to tell the chef when a making cook goes out on a guess; said once per step."""
    table = rows(read(sheet_path(root, kitchen)))
    at = position(table, step_of(ticket))
    if at is None or table[at]["kind"] != "make":
        return ""
    new = first_time(kitchen, ["guess:" + step for step in guesses(table[:at])])
    return "".join("段 %s は仮。次の返事の頭で、依頼主にそう言う。" % key.split(":")[1] for key in new)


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
        return "依頼主の最初の言葉を、そのまま順番の紙（%s）の頭に写す。" % sheet
    if not any(r["kind"] == "make" for r in table) or any(r["what"].startswith("<") for r in table):
        return "段を書く。見る、決める、作るの順で、それぞれ次へ進んでよい印も（%s）。" % sheet
    if not NOW.search(text):
        return "順番の紙に「いまの段:」を書く（%s）。" % sheet
    look = next((r for r in table if r["kind"] == "look"), None)
    if look and not look["ticket"] and not any(len(r) > 2 and r[2] == "look" for r in sent(kitchen)):
        return "見る役を出す（段 %s の伝票を書き、紙の伝票の欄に名を入れる）。" % look["step"]
    open_yes = next((r for r in table if r["kind"] == "decide" and not has_yes(r)), None)
    if open_yes:
        return ("段 %s を決め、順番の紙（%s）を依頼主に見せ、返った言葉を段の「はい」の欄に「」で写す"
                "（待てないなら `仮: 訳`）。" % (open_yes["step"], sheet))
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
            note = guess_note(root, kitchen, a.ticket)
            if note:
                print(note)
        return 0
    if a.command == "lay":
        lay(root, kitchen)
    print(next_step(root, kitchen))
    return 0


if __name__ == "__main__":
    sys.exit(main())
