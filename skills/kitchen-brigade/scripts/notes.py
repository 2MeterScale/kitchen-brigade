#!/usr/bin/env python3
"""帳面を「索引（MEMORY.md）＋ 話題ごとの札（notes/*.md）」にして、必要な札だけ引く。標準ライブラリだけ。
  notes.py recall "<語>" [--role r | --all] [-k 5]   札を探す（小さい出力）
  notes.py show <path|slug> [--lines a-b]            札を読む
  notes.py add <role> --title T --tags a,b [--when W] [--hook H] [--source 伝票|コミット] (--body 本文 | --body-file F | < 本文)   札を足し、索引に一行足す
  notes.py when <role> [<slug> "<引く時>" | --missing]  札の「引く時」を書く。--missing は索引に載るのに引く時の無い札
  notes.py split <role|--all>                         古い形の MEMORY.md や横のファイルを札にする（何度走らせてもよい）
  notes.py supersede <role> <slug...>                 札を古い印にする（「役/札」の形でもよい）
  notes.py reindex <role>                             札から索引を作り直す
  notes.py stats [--unused 日数]                      起動で読む量と札の量。--unused は、その日数の間一度も引かれていない札（指す物が無い札に印）
"""
import argparse
import datetime
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import textrank  # noqa: E402
import kitchen_dir  # noqa: E402


ROOT = kitchen_dir.find_root()
MEM = kitchen_dir.find_kitchen_dir(ROOT) / "agent-memory"
INDEX_LINE = re.compile(r"^- \[(?P<title>.*?)\]\(notes/(?P<slug>[^)]+?)\.md\)(?: — (?P<hook>.*))?$")
MAX_INDEX_LINES = 60
CACHE = kitchen_dir.find_kitchen_dir(ROOT) / "cache"  # git の外（.gitignore）
RECALL_LOG = CACHE / "recall-log.tsv"
HOOK_LEN = 70
WHEN_LEN = 40  # 索引の一行の「引く時」。要約より短く、どの仕事でこの札が要るかだけ
# 本文の `…` の中で、倉からの道のりに見える物（/ を含み、拡張子で終わる）。刈りの候補で、指す物が無い札に印を付ける
PATH_TOKEN = re.compile(r"`([\w.\-]+(?:/[\w.\-]+)+\.[A-Za-z0-9]{1,6})`")
FIXED_LINE = "索引だけ。中身は `notes.py recall \"<語>\" --role {role}` で探し、`notes.py show <札>` で読む。書くときは `notes.py add`。"


def today():
    return datetime.date.today().isoformat()


# ---------- 札の読み書き ----------
def parse_frontmatter(text):
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    meta = {}
    for raw in text[4:end].split("\n"):
        m = re.match(r"^(\s*)([A-Za-z_][\w-]*):\s*(.*)$", raw)
        if not m:
            continue
        val = m.group(3).strip()
        if val.startswith("[") and val.endswith("]"):
            meta[m.group(2)] = [v.strip().strip("\"'") for v in val[1:-1].split(",") if v.strip()]
        elif val[:1] in "\"'" and val[-1:] == val[:1] and len(val) >= 2:
            meta[m.group(2)] = val[1:-1].replace('\\"', '"')
        else:
            meta[m.group(2)] = val
    return meta, text[end + 4:].lstrip("\n")


def quote(value):
    return '"' + str(value).replace('"', '\\"') + '"'


def render_note(meta, body):
    first = ["title", "date", "tags", "status", "pin", "when", "hook", "indexed", "source"]
    lines = ["---"]
    for k in first + [k for k in meta if k not in first]:
        v = meta.get(k)
        if v in (None, "", []):
            continue
        if isinstance(v, list):
            lines.append(f"{k}: [{', '.join(v)}]")
        elif k in ("date", "status", "indexed", "pin"):
            lines.append(f"{k}: {v}")
        else:
            lines.append(f"{k}: {quote(v)}")
    lines.append("---")
    return "\n".join(lines) + "\n\n" + body.strip("\n") + "\n"


def read_note(path):
    meta, body = parse_frontmatter(Path(path).read_text(encoding="utf-8"))
    meta.setdefault("title", Path(path).stem)
    meta.setdefault("status", "current")
    return meta, body


def role_dirs():
    return sorted(p for p in MEM.iterdir() if p.is_dir()) if MEM.exists() else []


def role_notes(role):
    d = MEM / role / "notes"
    return sorted(d.glob("*.md")) if d.exists() else []


def slugify(text, taken=()):
    base = re.sub(r"[（(][^）)]*[）)]", "", text) or text
    base = re.sub(r"[\\/:*?\"<>|#^\[\]\s、。，,.]+", "-", base).strip("-")[:40].strip("-") or "note"
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def first_line_hook(body):
    out = ""
    for raw in body.split("\n"):
        line = re.sub(r"[*`]", "", raw).strip()
        line = re.sub(r"^(- |\d+\. |#+ )", "", line)
        if line and line != "---":
            out = f"{out} {line}".strip()
            if len(out) >= 25:
                break
    return out[:HOOK_LEN]


# ---------- 索引 ----------
def index_text(role):
    entries = []
    for p in role_notes(role):
        meta, body = read_note(p)
        if meta.get("indexed") == "false":
            continue
        # 引く時が在れば、それを索引に出す。無い古い札は、今までどおり要約で
        hook = (f"引く時: {meta['when']}" if meta.get("when") else "") or meta.get("hook") or first_line_hook(body)
        pinned = meta.get("pin") == "true"
        entries.append((pinned, meta.get("date", ""), meta["title"], p.stem, hook, meta.get("status")))
    # 札の頭に pin: true の物（いつも読む心得）は、日付によらず先頭に置き、索引の上限で落とさない。
    entries.sort(key=lambda e: (e[0], e[1], e[2]), reverse=True)
    lines = [f"# {role} の帳面（索引）", "", FIXED_LINE.format(role=role), ""]
    for _, _, title, slug, hook, status in entries[:MAX_INDEX_LINES]:
        mark = "（古い）" if status == "superseded" else ""
        lines.append(f"- [{title}](notes/{slug}.md){' — ' + mark + hook if hook or mark else ''}")
    if len(entries) > MAX_INDEX_LINES:
        lines.append(f"- …ほか {len(entries) - MAX_INDEX_LINES} 件は recall で探す")
    return "\n".join(lines) + "\n"


def reindex(role):
    (MEM / role).mkdir(parents=True, exist_ok=True)
    (MEM / role / "MEMORY.md").write_text(index_text(role), encoding="utf-8")


# ---------- 引く ----------
def load_corpus(roles):
    docs, info = {}, {}
    for role in roles:
        for p in role_notes(role):
            meta, body = read_note(p)
            tags = meta.get("tags", [])
            head = f"{meta['title']} {meta.get('when', '')} {meta.get('hook', '')} {' '.join(tags) if isinstance(tags, list) else tags}"
            key = str(p)
            docs[key] = textrank.doc_tokens(head + " " + head + "\n" + body)
            info[key] = (role, meta, body)
    return docs, info


def log_pulls(kind, keys, query=""):
    """引かれた札を `時刻 TAB 種類 TAB 役/札 TAB 語` で足す。`stats --unused` が読む。書けなくても引く仕事は止めない。"""
    if not keys:
        return
    now = datetime.datetime.now().isoformat(timespec="seconds")
    rows = "".join(f"{now}\t{kind}\t{short_path(k)}\t{query.replace(chr(9), ' ')}\n" for k in keys)
    try:
        RECALL_LOG.parent.mkdir(parents=True, exist_ok=True)
        with RECALL_LOG.open("a", encoding="utf-8") as f:
            f.write(rows)
    except OSError as e:
        print(f"(引いた記録は書けませんでした: {e})", file=sys.stderr)


def short_path(path):
    p = Path(path)
    return f"{p.parent.parent.name}/{p.stem}"


def cmd_recall(args):
    roles = [args.role] if args.role else [d.name for d in role_dirs()]
    docs, info = load_corpus(roles)
    if not docs:
        print("札がありません。`notes.py split <role>` を先に。")
        return 1
    weights = textrank.query_weights(args.query)
    bm = textrank.Bm25(docs)
    ranked = []
    for score, key in bm.rank(weights, max(args.k * 3, 15)):
        status = info[key][1].get("status", "current")
        ranked.append((score * (0.5 if status == "superseded" else 1.0), key))
    ranked.sort(key=lambda s: -s[0])
    if not ranked:
        print("見つかりません。語を変えるか `codemap.py where` を。")
        return 0
    log_pulls("recall", [key for _, key in ranked[: args.k]], args.query)
    for _, key in ranked[: args.k]:
        _, meta, body = info[key]
        flag = " [古い]" if meta.get("status") == "superseded" else ""
        print(f"{short_path(key)} | {meta['title'][:40]} | {meta.get('date', '-')}{flag}")
        body_lines = body.split("\n")
        lines = [(textrank.line_score(ln, weights, bm.idf), i + 1, ln.strip()) for i, ln in enumerate(body_lines) if ln.strip()]
        for _s, no, ln in sorted((x for x in lines if x[0] > 0), key=lambda x: -x[0])[:2]:
            print(f"  L{no}: {ln[:60]}")
    return 0


def resolve_note(ref, role=None):
    p = Path(ref)
    if p.suffix == ".md" and p.exists():
        return p
    slug = p.stem if p.suffix == ".md" else ref
    roles = [role] if role else [d.name for d in role_dirs()]
    hits = [MEM / r / "notes" / f"{slug}.md" for r in roles if (MEM / r / "notes" / f"{slug}.md").exists()]
    if not hits and "/" in ref:
        r, _, s = ref.partition("/")
        cand = MEM / r / "notes" / f"{s.removesuffix('.md')}.md"
        hits = [cand] if cand.exists() else []
    if not hits:
        raise SystemExit(f"札が見つかりません: {ref}")
    return hits[0]


def cmd_show(args):
    path = resolve_note(args.ref, args.role)
    log_pulls("show", [path])
    lines = path.read_text(encoding="utf-8").split("\n")
    if args.lines:
        a, _, b = args.lines.partition("-")
        lo, hi = int(a), int(b or a)
        print("\n".join(f"{i}: {ln}" for i, ln in enumerate(lines[lo - 1: hi], lo)))
    else:
        print("\n".join(lines))
    return 0


def cmd_add(args):
    import notesplit
    notesplit.split_role(args.role, quiet=True)
    # 本文は --body か --body-file で渡す。どちらも無い時だけ標準入力を読む。
    # 標準入力が開いたまま閉じない手（サブエージェントのシェル）で待ち続けないよう、端末なら読まない。
    if args.body is not None:
        body = args.body.strip()
    elif args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8").strip()
    elif sys.stdin is None or sys.stdin.isatty():
        body = ""
    else:
        body = sys.stdin.read().strip()
    if not body:
        raise SystemExit("本文を --body か --body-file で渡してください（標準入力も可）。")
    # 古くする札は、書く前に探す（無い名で、新しい札だけ書かれて索引が古いままにならない）。
    old_paths = [resolve_note(old, args.role) for old in args.supersedes or []]
    d = MEM / args.role / "notes"
    d.mkdir(parents=True, exist_ok=True)
    slug = slugify(args.title, {p.stem for p in d.glob("*.md")})
    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    meta = {"title": args.title, "date": args.date or today(), "tags": [args.role] + [t for t in tags if t != args.role],
            "status": "current", "hook": args.hook or first_line_hook(body)}
    if args.when:
        meta["when"] = args.when.strip()[:WHEN_LEN]
    if args.source:
        meta["source"] = args.source
    (d / f"{slug}.md").write_text(render_note(meta, body), encoding="utf-8")
    for p in old_paths:
        mark_superseded(p)
    reindex(args.role)
    print(f"書きました: {args.role}/notes/{slug}.md")
    print(f"足した札: {args.role}/{slug}")
    return 0


def mark_superseded(p):
    """札のファイルを古い印にする。名は `resolve_note` で解く（recall が出す「役/札」の形、.md 付きでもよい）。
    前は `notes/<名>.md` をそのまま開き、「役/札」の形で落ちた。"""
    meta, body = read_note(p)
    p.write_text(render_note({**meta, "status": "superseded"}, body), encoding="utf-8")


def indexed_notes(role):
    """索引に載る札（新しい順の先頭 MAX_INDEX_LINES 枚）。"""
    rows = []
    for p in role_notes(role):
        meta, _ = read_note(p)
        if meta.get("indexed") != "false":
            rows.append((meta.get("pin") == "true", meta.get("date", ""), meta["title"], p, meta))
    rows.sort(key=lambda e: (e[0], e[1], e[2]), reverse=True)
    return [(p, meta) for _, _, _, p, meta in rows[:MAX_INDEX_LINES]]


def cmd_when(args):
    if args.missing:
        missing = [(p, m) for p, m in indexed_notes(args.role) if not m.get("when")]
        for p, m in missing:
            print(f"{args.role}/{p.stem} | {m['title'][:40]} | {m.get('date', '-')}")
        print(f"# 索引に載る札のうち、引く時の無い札 {len(missing)} 枚")
        return 0
    if not (args.ref and args.text):
        raise SystemExit("札と引く時を渡してください: notes.py when <role> <札> \"<引く時>\"（または --missing）")
    path = resolve_note(args.ref, args.role)
    meta, body = read_note(path)
    path.write_text(render_note({**meta, "when": args.text.strip()[:WHEN_LEN]}, body), encoding="utf-8")
    reindex(args.role)
    print(f"引く時: {args.role}/{path.stem} — {args.text.strip()[:WHEN_LEN]}")
    return 0


def path_bases():
    """道のりを探す根: 厨房の根と、その直下の倉（.git を持つ子）。厨房の根が倉の一つ上にある時も、実在する物を無いと言わない。"""
    kids = sorted(c for c in ROOT.iterdir() if c.is_dir() and (c / ".git").exists()) if ROOT.is_dir() else []
    return [ROOT] + kids


def gone_paths(body, bases):
    """本文が `…` で指す倉の道のりのうち、どの根の下にも無い物。"""
    return sorted({t for t in PATH_TOKEN.findall(body) if not any((b / t).exists() for b in bases)})


def cmd_supersede(args):
    paths = [resolve_note(ref, args.role) for ref in args.refs]
    for p in paths:
        mark_superseded(p)
    reindex(args.role)
    print("古い印: " + ", ".join(p.stem for p in paths))
    return 0


def pulled_since(days):
    """この日数の間に引かれた札（役/札）の集まり。"""
    cutoff = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat(timespec="seconds")
    seen = set()
    if RECALL_LOG.exists():
        for line in RECALL_LOG.read_text(encoding="utf-8").splitlines():
            cols = line.split("\t")
            if len(cols) >= 3 and cols[0] >= cutoff:
                seen.add(cols[2])
    return seen


def cmd_unused(days):
    """その間一度も引かれていない札。足してから日が浅い札は出さない。刈るかの裁きは人。"""
    seen = pulled_since(days)
    cutoff = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    first = RECALL_LOG.read_text(encoding="utf-8").split("\t", 1)[0][:10] if RECALL_LOG.exists() and RECALL_LOG.stat().st_size else ""
    print(f"# 過去 {days} 日に引かれていない札（引いた記録の最初: {first or 'まだ無い'}）")
    count = gone_count = 0
    bases = path_bases()
    for d in role_dirs():
        for p in role_notes(d.name):
            meta, body = read_note(p)
            if f"{d.name}/{p.stem}" in seen or meta.get("date", "") > cutoff:
                continue
            count += 1
            gone = gone_paths(body, bases)
            gone_count += bool(gone)
            gone_note = f" | 指す物が無い: {', '.join(gone[:3])}" if gone else ""
            print(f"{d.name}/{p.stem} | {meta['title'][:40]} | {meta.get('date', '-')}{' [古い]' if meta.get('status') == 'superseded' else ''}{gone_note}")
    print(f"# {count} 枚（うち指す物が無い札 {gone_count} 枚。刈るかは人が裁く）")
    return 0


def cmd_stats(args):
    if args.unused is not None:
        return cmd_unused(args.unused)
    print(f"{'role':<16}{'index(B)':>9}{'notes':>6}{'notes(B)':>10}{'old files(B)':>13}")
    totals = [0, 0, 0, 0]
    for d in role_dirs():
        idx = (d / "MEMORY.md").stat().st_size if (d / "MEMORY.md").exists() else 0
        notes = role_notes(d.name)
        nb = sum(p.stat().st_size for p in notes)
        old = sum(p.stat().st_size for p in d.rglob("*.md") if p.name != "MEMORY.md" and "notes" not in p.relative_to(d).parts)
        print(f"{d.name:<16}{idx:>9}{len(notes):>6}{nb:>10}{old:>13}")
        totals = [totals[0] + idx, totals[1] + len(notes), totals[2] + nb, totals[3] + old]
    print(f"{'total':<16}{totals[0]:>9}{totals[1]:>6}{totals[2]:>10}{totals[3]:>13}")
    return 0


def cmd_split(args):
    import notesplit
    roles = [d.name for d in role_dirs()] if args.all else [args.role]
    for r in roles:
        notesplit.split_role(r)
    return 0


def cmd_reindex(args):
    reindex(args.role)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("recall")
    r.add_argument("query")
    r.add_argument("--role")
    r.add_argument("--all", action="store_true")
    r.add_argument("-k", type=int, default=5)
    r.set_defaults(fn=cmd_recall)
    s = sub.add_parser("show")
    s.add_argument("ref")
    s.add_argument("--role")
    s.add_argument("--lines")
    s.set_defaults(fn=cmd_show)
    a = sub.add_parser("add")
    a.add_argument("role")
    a.add_argument("--title", required=True)
    a.add_argument("--tags", default="")
    a.add_argument("--hook")
    a.add_argument("--when", help="引く時: どの仕事でこの札が要るか（短く。索引の行に出る）")
    a.add_argument("--date")
    a.add_argument("--source", help="この札の出どころ（伝票の名かコミット）")
    a.add_argument("--supersedes", nargs="*")
    a.add_argument("--body", help="本文（標準入力の代わり）")
    a.add_argument("--body-file", help="本文のファイル（標準入力の代わり）")
    a.set_defaults(fn=cmd_add)
    su = sub.add_parser("supersede")
    su.add_argument("role")
    su.add_argument("refs", nargs="+")
    su.set_defaults(fn=cmd_supersede)
    sp = sub.add_parser("split")
    sp.add_argument("role", nargs="?")
    sp.add_argument("--all", action="store_true")
    sp.set_defaults(fn=cmd_split)
    ri = sub.add_parser("reindex")
    ri.add_argument("role")
    ri.set_defaults(fn=cmd_reindex)
    w = sub.add_parser("when")
    w.add_argument("role")
    w.add_argument("ref", nargs="?")
    w.add_argument("text", nargs="?")
    w.add_argument("--missing", action="store_true")
    w.set_defaults(fn=cmd_when)
    st = sub.add_parser("stats")
    st.add_argument("--unused", type=int, metavar="DAYS")
    st.set_defaults(fn=cmd_stats)
    args = ap.parse_args(argv)
    if args.cmd == "split" and not (args.role or args.all):
        ap.error("role か --all が要ります")
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
