#!/usr/bin/env python3
"""Replays two real kitchen openings (names and jobs made up). Run: python3 tests/test_open.py

In both, the first cook went out an hour or less after the opening with no order sheet; the sous-chef
was not sent until dozens of cooks had run; making started before anything was decided; and only the
client noticed. Every rule of the door answers one of those. Nothing here needs more than Python.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "kitchen-brigade"
OPEN = SKILL / "scripts" / "open.py"
HOOK = SKILL / "hooks" / "kitchen-door.py"
ENV = {k: v for k, v in os.environ.items() if k not in ("KITCHEN_DIR", "KITCHEN_ROOT")}

HEAD = "| 段 | 種類 | 何をするか | 次へ進んでよい印 | 依頼主の「はい」 | 伝票 |\n|---|---|---|---|---|---|\n"
ROSTER = "# 名簿\n順番の紙: order.md\n\n| 持ち場 | 役 |\n|---|---|\n| 台 | a |\n"


def sheet(*rows, now="いまの段: 1"):
    body = "".join("| %s | %s | 仕事 %s | 印 | %s | %s |\n" % (n, kind, n, yes, "t" if kind == "見る" else "")
                   for n, kind, yes in rows)
    return "# 順番の紙\n\n%s\n\n## 依頼主の最初の言葉\n> 鳥の図鑑を作りたい\n\n%s%s" % (now, HEAD, body)


def entry(**fields):
    """One line of a transcript, packed the way the harness writes it."""
    return json.dumps(fields, ensure_ascii=False, separators=(",", ":")) + "\n"


class Kitchen(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def put(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def opened(self, order=None, roster=ROSTER, rules="# 決まり\n短い\n"):
        self.put(".claude/brigade.md", roster)
        self.put(".claude/kitchen.md", rules)
        if order:
            self.put(".claude/order.md", order)

    def ticket(self, name, step=None):
        state = "状態: 出した" + (" 段: %s" % step if step else "")
        return self.put(".claude/tickets/%s.md" % name, "# %s\n%s\n" % (name, state))

    def run_open(self, *args):
        return subprocess.run([sys.executable, str(OPEN), *map(str, args)], capture_output=True, text=True, env=ENV)

    def shut(self, *args):
        r = self.run_open("door", self.root, *args)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout.strip() if r.returncode == 1 else ""

    def send(self, name, step):
        return self.shut("--ticket", self.ticket(name, step), "--send", name)

    def said(self, *words, **extra):
        """A transcript holding what the client typed, long before the order sheet was touched."""
        lines = [entry(type="user", timestamp="2000-01-01T00:00:00.000Z", origin={"kind": "human"},
                       message={"content": w}) for w in words]
        return self.put("said.jsonl", "".join(lines))

    def hook(self, payload, raw=None, key="permissionDecisionReason"):
        r = subprocess.run([sys.executable, str(HOOK)], input=raw if raw is not None else json.dumps(payload),
                           capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"].get(key, "") if r.stdout.strip() else ""

    def launch(self, ticket=None, **over):
        args = {"prompt": "do %s" % (ticket or "a thing"), "description": "cook", "model": "sonnet",
                **over.pop("args", {})}
        return {"tool_name": "Agent", "tool_input": args, "cwd": str(self.root), **over}


PLAN = [("1", "見る", ""), ("2", "決める", ""), ("3", "作る", "")]
DECIDED = [("1", "見る", ""), ("2", "決める", "「それで」"), ("3", "作る", "")]


class Openings(Kitchen):
    def test_first_cook_of_an_opening_without_order_sheet_is_shut_with_one_sentence(self):
        self.opened()
        for reason in (self.hook(self.launch()), self.hook(self.launch(self.ticket("make", 3)))):
            self.assertIn("順番の紙", reason)
            self.assertEqual(len(reason.splitlines()), 1)

    def test_lay_never_overwrites_and_the_blank_sheet_keeps_the_door_shut(self):
        self.put(".claude/kitchen.md", "mine\n")
        first = self.run_open("lay", self.root)
        self.assertEqual(first.returncode, 0, first.stderr)
        for rel in ("plan/order.md", ".claude/brigade.md", ".claude/kitchen.md", ".claude/tickets"):
            self.assertTrue((self.root / rel).exists(), rel)
        self.assertEqual((self.root / ".claude/kitchen.md").read_text(), "mine\n")
        self.assertIn("最初の言葉", first.stdout)
        self.assertLessEqual(len(first.stdout.strip().splitlines()), 2)
        self.assertIn("いま", self.shut())

    def test_next_walks_the_script_one_thing_at_a_time(self):
        order = sheet(*PLAN, now="いまの段: <番号と名>")
        self.opened(order.replace("> 鳥の図鑑を作りたい", "> <そのまま>"))
        say = lambda: self.run_open("next", self.root).stdout
        self.assertIn("最初の言葉", say())
        self.put(".claude/order.md", order.replace("仕事 3", "<段の名>"))
        self.assertIn("段を書", say())
        self.put(".claude/order.md", order)
        self.assertIn("いまの段", say())
        self.put(".claude/order.md", sheet(*PLAN).replace("| t |", "|  |"))
        self.assertIn("見る役", say())
        self.put(".claude/order.md", sheet(*PLAN))
        self.assertIn("見せ", say())
        self.assertIn("はい", say())
        self.put(".claude/order.md", sheet(*DECIDED))
        self.assertIn("スーシェフ", say())
        self.assertEqual(self.send("sous", None), "")
        self.assertIn("作る", say())

    def test_nothing_on_the_sheet_asks_for_a_claim(self):
        for rel in ("skills/kitchen-brigade/templates/order.md", "skills/kitchen-brigade/scripts/open.py"):
            self.assertNotIn("依頼主に見せた", (SKILL.parents[1] / rel).read_text(encoding="utf-8"), rel)

    def test_the_sheet_of_a_new_project_lies_where_the_client_can_find_it(self):
        first = self.run_open("lay", self.root)
        self.assertTrue((self.root / "plan/order.md").is_file(), first.stdout)
        self.assertFalse((self.root / ".claude/order.md").exists())
        self.assertIn(str(self.root / "plan/order.md"), first.stdout)

    def test_every_refusal_names_the_sheet_it_read(self):
        self.put(".claude/kitchen.md", "短い\n")
        self.assertIn(str(self.root / "plan/order.md"), self.shut())
        self.opened("# 紙\n")
        where = str(self.root / ".claude/order.md")
        self.assertIn(where, self.hook(self.launch()))
        self.assertNotIn("伝票", self.hook(self.launch()))
        self.put(".claude/order.md", sheet(*PLAN))
        self.assertIn(where, self.shut("--ticket", self.ticket("make", 3)))

    def test_a_quoted_yes_is_looked_up_in_what_the_client_typed(self):
        self.opened(sheet(("1", "見る", ""), ("2", "決める", "「それ で」"), ("3", "作る", "")))
        ticket = self.ticket("make", 3)
        log = self.said("うん、それで\nお願いします")
        self.assertEqual(self.shut("--ticket", ticket, "--transcript", log), "")
        self.said("別の話")  # found once, never looked up again
        self.assertEqual(self.shut("--ticket", ticket, "--transcript", log), "")

    def test_a_yes_nobody_typed_is_named_once_and_then_passes(self):
        self.opened(sheet(("1", "見る", ""), ("2", "決める", "「任せます」"), ("3", "作る", "")))
        call = self.launch(self.ticket("make", 3), transcript_path=str(self.said("まず見せて")))
        reason = self.hook(call)
        self.assertIn("段 2 の「任せます」", reason)
        self.assertIn("どこで", reason)
        self.assertEqual(self.hook(call), "")

    def test_without_a_transcript_nothing_is_looked_up(self):
        self.opened(sheet(("1", "見る", ""), ("2", "決める", "「任せます」"), ("3", "作る", "")))
        ticket = self.ticket("make", 3)
        self.assertEqual(self.shut("--ticket", ticket), "")
        self.assertIn("任せます", self.shut("--ticket", ticket, "--transcript", self.said("まず見せて")))

    def test_the_clients_words_are_known_in_a_headless_record(self):
        self.opened(sheet(("1", "見る", ""), ("2", "決める", "「任せます」"), ("3", "作る", "")))
        headless = lambda when, text, **extra: entry(type="user", timestamp=when, promptSource="sdk",
                                                     turnOrigin="sdk", message={"content": text}, **extra)
        later = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + 60))
        log = self.put("log.jsonl", headless("2000-01-01T00:00:00.000Z", "任せます")
                       + headless(later, "skill body", isMeta=True) + headless(later, "やっぱり青で"))
        call = self.launch(self.ticket("make", 3), transcript_path=str(log))
        reason = self.hook(call)
        self.assertIn("やっぱり青で", reason)
        self.assertNotIn("skill body", reason)
        self.assertNotIn("任せます", reason)

    def test_one_step_ahead_on_a_guess_never_two(self):
        order = lambda three, four="": sheet(("1", "見る", ""), ("2", "決める", "「それで」"), ("3", "決める", three),
                                             ("4", "決める", four), ("5", "作る", ""))
        self.opened(order("仮: 寝ている", "仮: まだ寝ている"))
        ticket = self.ticket("make", 5)
        reason = self.shut("--ticket", ticket)
        self.assertIn("段 3 も段 4 も仮のまま", reason)
        for fine in (order("「よし」", "仮: 寝ている"), order("仮: 寝ている", "「よし」")):
            self.put(".claude/order.md", fine)
            self.assertEqual(self.shut("--ticket", ticket), "")

    def test_a_cook_going_out_on_a_guess_is_told_to_say_so_once_per_step(self):
        self.opened(sheet(("1", "見る", ""), ("2", "決める", "仮: 寝ている"), ("3", "作る", "")))
        ticket = self.ticket("make", 3)
        line = self.hook(self.launch(ticket), key="additionalContext")
        self.assertIn("段 2 は仮", line)
        self.assertIn("依頼主にそう言う", line)
        self.assertEqual(self.hook(self.launch(ticket), key="additionalContext"), "")
        self.assertEqual(self.hook(self.launch(ticket)), "")

    def test_without_hooks_the_door_prints_the_guess(self):
        self.opened(sheet(("1", "見る", ""), ("2", "決める", "仮: 寝ている"), ("3", "作る", "")))
        r = self.run_open("door", self.root, "--ticket", self.ticket("make", 3), "--send", "a")
        self.assertEqual(r.returncode, 0)
        self.assertIn("段 2 は仮", r.stdout)

    def test_making_waits_for_the_decision_but_looking_never_does(self):
        self.opened(sheet(*PLAN))
        self.assertIn("段 2", self.shut("--ticket", self.ticket("make", 3)))
        self.assertEqual(self.shut("--ticket", self.ticket("look", 1)), "")
        self.assertEqual(self.shut("--ticket", self.ticket("decide", 2)), "")
        self.put(".claude/order.md", sheet(("1", "見る", ""), ("2", "決める", "仮: 依頼主は寝ている"), ("3", "作る", "")))
        self.assertEqual(self.shut("--ticket", self.ticket("make", 3)), "")

    def test_only_the_clients_words_or_a_stated_assumption_count_as_a_yes(self):
        ticket = self.ticket("make", 3)
        look_decide_make = lambda yes: sheet(("1", "見る", ""), ("2", "決める", yes), ("3", "作る", ""))
        self.opened(look_decide_make(""))
        for no in ("10:40 に聞いた。返事待ち", "まだ", "要る", "要らない", "済み", "「」"):
            self.put(".claude/order.md", look_decide_make(no))
            self.assertIn("段 2", self.shut("--ticket", ticket), no)
        for yes in ("10:17「これにした」", '"go ahead"', "仮: 寝ている", "仮：急ぎ"):
            self.put(".claude/order.md", look_decide_make(yes))
            self.assertEqual(self.shut("--ticket", ticket), "", yes)

    def test_a_making_step_that_needs_a_yes_holds_the_making_after_it(self):
        order = lambda first, second: sheet(("1", "見る", ""), ("2", "決める", "「それで」"), ("3", "作る", first),
                                            ("4", "作る", second), ("5", "作る", ""))
        self.opened(order("要る", "要る"))
        three, four, five = (self.ticket("m%s" % n, n) for n in (3, 4, 5))
        self.assertEqual(self.shut("--ticket", three), "")
        self.assertIn("段 3", self.shut("--ticket", four))
        self.put(".claude/order.md", order("要る 「よし」", "要る"))
        self.assertEqual(self.shut("--ticket", four), "")
        self.assertIn("段 4", self.shut("--ticket", five))
        self.put(".claude/order.md", sheet(("1", "見る", "要る"), ("2", "決める", "「それで」"), ("3", "作る", "")))
        self.assertIn("段 1", self.shut("--ticket", three))

    def test_a_remark_far_back_in_a_long_record_is_still_heard(self):
        self.opened(sheet(*DECIDED))
        stamp = lambda s: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + s))
        said = entry(type="user", timestamp=stamp(60), origin={"kind": "human"}, message={"content": "色が白一色だ"})
        filler = entry(type="assistant", timestamp=stamp(90), message={"content": "x" * 100_000})
        older = entry(type="assistant", timestamp="2000-01-01T00:00:00.000Z", message={"content": "y"})
        log = self.put("log.jsonl", older + said + filler * 200)
        call = self.launch(self.ticket("make", 3), transcript_path=str(log))
        start = time.monotonic()
        self.assertIn("色が白一色", self.hook(call))
        self.assertLess(time.monotonic() - start, 0.5)

    def test_more_cooks_on_one_ticket_are_readers_and_retries(self):
        self.opened(sheet(*DECIDED))
        ticket = self.ticket("make", 3)
        for n in range(6):
            self.assertEqual(self.shut("--ticket", ticket, "--send", "cook%d" % n), "")

    def test_making_needs_a_look_and_a_decision_on_the_sheet(self):
        self.opened(sheet(("1", "作る", "")))
        self.assertIn("見る", self.shut("--ticket", self.ticket("make", 1)))

    def test_a_ticket_without_a_step_is_told_once(self):
        self.opened(sheet(*DECIDED))
        ticket = self.ticket("vague")
        self.assertIn("段:", self.shut("--ticket", ticket))
        self.assertEqual(self.shut("--ticket", ticket), "")

    def test_fourth_making_ticket_needs_a_sous_chef_who_was_sent(self):
        self.opened(sheet(*DECIDED), roster=ROSTER + "| まとめ役 | sous |\n")
        for n in range(3):
            self.assertEqual(self.send("cook%d" % n, 3), "")
        self.assertIn("スーシェフ", self.send("cook3", 3))
        self.assertEqual(self.send("looker", 1), "")
        self.assertEqual(self.send("sous", None), "")
        self.assertEqual(self.send("cook3", 3), "")

    def test_the_roster_may_say_there_will_be_no_sous_chef(self):
        self.opened(sheet(*DECIDED), roster=ROSTER + "スーシェフ 置かない: 一皿だけ\n")
        for n in range(5):
            self.assertEqual(self.send("cook%d" % n, 3), "")

    def test_swelling_rules_are_said_once_per_further_kilobyte(self):
        self.opened(sheet(*DECIDED), rules="x" * 8000)
        ticket = self.ticket("make", 3)
        self.assertIn("KB", self.shut("--ticket", ticket))
        self.assertEqual(self.shut("--ticket", ticket), "")
        self.put(".claude/kitchen.md", "x" * 9500)
        self.assertIn("KB", self.shut("--ticket", ticket))
        self.assertEqual(self.shut("--ticket", ticket), "")

    def test_a_remark_newer_than_the_sheet_is_said_once_with_its_first_words(self):
        self.opened(sheet(*DECIDED))
        later = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + 60))
        lines = [
            {"type": "user", "timestamp": "2000-01-01T00:00:00.000Z", "origin": {"kind": "human"},
             "message": {"content": "古い話"}},
            {"type": "attachment", "timestamp": later, "attachment": {
                "type": "queued_command", "origin": {"kind": "human"}, "prompt": [{"type": "text", "text": "まず設計図から、ですね"}]}},
            {"type": "attachment", "timestamp": later, "attachment": {
                "type": "queued_command", "origin": {"kind": "task-notification"}, "prompt": "done"}},
        ]
        log = self.put("log.jsonl", "".join(entry(**x) for x in lines))
        call = self.launch(self.ticket("make", 3), transcript_path=str(log))
        self.assertIn("まず設計図から", self.hook(call))
        self.assertEqual(self.hook(call), "")

    def test_shop_window_kitchen_is_open_for_step_4_and_shut_for_step_5(self):
        self.opened(sheet(("1", "見る", ""), ("2", "見る", ""), ("3", "決める", "仮: 直しは名一つ"),
                          ("4", "決める", "要る"), ("5", "作る", "要る"), now="**いま: 4 骨**"))
        self.assertEqual(self.shut("--ticket", self.ticket("bones", 4)), "")
        self.assertIn("段 4", self.shut("--ticket", self.ticket("paint", 5)))

    def test_grown_kitchen_without_kinds_needs_the_now_line_and_hears_of_swollen_rules(self):
        self.put("docs/now/order.md", "# The order now\n\n## Spine\n1. a\n")
        self.opened(roster="順番の紙: `docs/now/order.md`\n", rules="x" * 20000)
        self.assertIn("KB", self.send("cook0", None))
        for n in range(6):
            self.assertEqual(self.send("cook%d" % n, None), "")


class Hook(Kitchen):
    def test_it_leaves_alone_what_is_not_the_chef_sending_a_cook(self):
        self.opened()
        self.assertEqual(self.hook(self.launch(agent_id="a1")), "")
        self.assertEqual(self.hook(self.launch(args={"subagent_type": "Explore"})), "")
        self.assertEqual(self.hook({**self.launch(), "tool_name": "Bash"}), "")

    def test_a_folder_without_a_kitchen_is_left_alone(self):
        self.assertEqual(self.hook(self.launch()), "")

    def test_the_ticket_in_the_prompt_finds_the_kitchen_from_elsewhere(self):
        self.opened()
        with tempfile.TemporaryDirectory() as other:
            self.assertIn("順番の紙", self.hook(self.launch(self.ticket("make", 3), cwd=other)))

    def test_its_own_errors_let_the_call_through(self):
        self.opened(sheet(*PLAN))
        self.assertEqual(self.hook(None, raw="not json"), "")
        (self.root / ".claude/order.md").write_bytes(b"\xff\xfe\x00")
        self.assertEqual(self.hook(self.launch(self.ticket("make", 3))), "")

    def test_it_is_quick_with_a_huge_transcript(self):
        self.opened(sheet(*DECIDED))
        log = self.put("log.jsonl", "")
        with log.open("wb") as f:
            f.truncate(300_000_000)
        start = time.monotonic()
        self.hook(self.launch(self.ticket("make", 3), transcript_path=str(log)))
        self.assertLess(time.monotonic() - start, 0.5)


if __name__ == "__main__":
    unittest.main()
