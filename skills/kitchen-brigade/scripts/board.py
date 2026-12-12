#!/usr/bin/env python3
"""Harness-neutral kitchen board. Standard library only.

The board is one JSON file (default: <kitchen dir>/board.json) with the same shape as the live
board's database: stations, cooks, asks, meta. This script edits it and renders it to
board.md and a self-contained board.html (open the HTML file directly; no server needed).

  board.py put stations/<id> '{"name":"...","order":1}'
  board.py put cooks/<id>    '{"station":"<id>","task":"...","model":"light","state":"running","started":"<iso time>"}'
  board.py put asks/<id>     '{"title":"...","why":"...","options":["a","b"],"created":"<iso time>","state":"open"}'
  board.py put meta/now      '{"updated":"<iso time>","chefNote":"..."}'
  board.py del <collection>/<id>
  board.py render [--out DIR]      write board.md and board.html next to the JSON (or into DIR)

Set KITCHEN_BOARD to use another JSON path. `put` merges into an existing entry.
"""
import argparse
import html
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kitchen_dir  # noqa: E402

COLLECTIONS = ("stations", "cooks", "asks")
STATES = {"cooks": ("running", "waiting", "fault", "returned"), "asks": ("open", "done")}
EMPTY = {"stations": {}, "cooks": {}, "asks": {}, "meta": {}}


def board_path():
    env = os.environ.get("KITCHEN_BOARD")
    if env:
        return Path(env)
    return kitchen_dir.find_kitchen_dir(kitchen_dir.find_root()) / "board.json"


def load(path):
    if not path.exists():
        return json.loads(json.dumps(EMPTY))
    data = json.loads(path.read_text(encoding="utf-8"))
    return {**EMPTY, **data}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def split_ref(ref):
    parts = ref.split("/")
    if len(parts) != 2 or not all(parts):
        raise SystemExit("expected <collection>/<id>, got: " + ref)
    return parts[0], parts[1]


def apply_put(data, ref, payload):
    coll, key = split_ref(ref)
    if coll != "meta" and coll not in COLLECTIONS:
        raise SystemExit("unknown collection: " + coll)
    if coll == "meta":
        return {**data, "meta": {**data["meta"], **payload}}
    state = payload.get("state")
    if coll in STATES and state is not None and state not in STATES[coll]:
        raise SystemExit("bad state %r for %s: allowed %s" % (state, coll, "|".join(STATES[coll])))
    entries = dict(data[coll])
    entries[key] = {**entries.get(key, {}), **payload}
    return {**data, coll: entries}


def apply_del(data, ref):
    coll, key = split_ref(ref)
    if coll not in COLLECTIONS:
        raise SystemExit("unknown collection: " + coll)
    entries = {k: v for k, v in data[coll].items() if k != key}
    return {**data, coll: entries}


def station_names(data):
    return {k: v.get("name", k) for k, v in data["stations"].items()}


def render_md(data):
    names = station_names(data)
    meta = data["meta"]
    lines = ["# Kitchen board", ""]
    if meta.get("updated"):
        lines.append("Updated: " + str(meta["updated"]))
    if meta.get("chefNote"):
        lines.append("Chef: " + str(meta["chefNote"]))
    lines += ["", "## Waiting for the owner", ""]
    asks = sorted((a for a in data["asks"].values() if a.get("state") != "done"),
                  key=lambda a: str(a.get("created", "")), reverse=True)
    for a in asks or []:
        opts = " / ".join(a.get("options", []))
        lines.append("- **" + str(a.get("title", "")) + "**" + (" - " + a["why"] if a.get("why") else "")
                     + (" [" + opts + "]" if opts else "") + (" " + a["link"] if a.get("link") else ""))
    if not asks:
        lines.append("- (none)")
    lines += ["", "## On the line", ""]
    order = sorted(data["stations"].items(), key=lambda kv: kv[1].get("order", 50))
    live = [c for c in data["cooks"].values() if c.get("state") != "returned"]
    for sid, st in order:
        mine = [c for c in live if c.get("station") == sid]
        row = "; ".join(str(c.get("task", "")) + " (" + str(c.get("state", "")) + ", " + str(c.get("model", "")) + ")" for c in mine)
        lines.append("- " + names[sid] + ": " + (row or "idle"))
    for c in live:
        if c.get("station") not in names:
            lines.append("- " + str(c.get("station")) + ": " + str(c.get("task", "")) + " (" + str(c.get("state", "")) + ")")
    lines += ["", "## Last returned", ""]
    done = sorted((c for c in data["cooks"].values() if c.get("state") == "returned"),
                  key=lambda c: str(c.get("ended", "")), reverse=True)[:3]
    for c in done or []:
        lines.append("- " + str(c.get("ended", "")) + " " + names.get(c.get("station"), str(c.get("station"))) + ": " + str(c.get("result") or c.get("task", "")))
    if not done:
        lines.append("- (none)")
    return "\n".join(lines) + "\n"


def render_html(md_text):
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>Kitchen board</title><style>body{font:16px/1.6 system-ui,sans-serif;max-width:40rem;"
            "margin:1.5rem auto;padding:0 1rem}pre{white-space:pre-wrap}</style></head><body><pre>"
            + html.escape(md_text) + "</pre></body></html>\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_put = sub.add_parser("put")
    p_put.add_argument("ref")
    p_put.add_argument("json")
    p_del = sub.add_parser("del")
    p_del.add_argument("ref")
    p_render = sub.add_parser("render")
    p_render.add_argument("--out")
    args = ap.parse_args(argv)
    path = board_path()
    data = load(path)
    if args.cmd == "put":
        try:
            payload = json.loads(args.json)
        except json.JSONDecodeError as e:
            raise SystemExit("not valid JSON: " + str(e))
        save(path, apply_put(data, args.ref, payload))
        return
    if args.cmd == "del":
        save(path, apply_del(data, args.ref))
        return
    out = Path(args.out) if args.out else path.parent
    out.mkdir(parents=True, exist_ok=True)
    md_text = render_md(data)
    (out / "board.md").write_text(md_text, encoding="utf-8")
    (out / "board.html").write_text(render_html(md_text), encoding="utf-8")
    print("wrote " + str(out / "board.md") + " and " + str(out / "board.html"))


if __name__ == "__main__":
    main()
