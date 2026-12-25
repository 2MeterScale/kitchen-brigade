"""open.py on openings as they happened. Run: python3 tests/test_open.py"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "kitchen-brigade" / "scripts" / "open.py"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("KITCHEN_")}
ROSTER = "# 名簿\n\n| 持ち場 | 役の名前 |\n|---|---|\n| 絵 | `painter` |\n"  # no sous-chef, no sheet


class OpenTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.sheet = self.root / "plan" / "order.md"

    def run_open(self, command):
        done = subprocess.run([sys.executable, str(SCRIPT), command, str(self.root)],
                              capture_output=True, text=True, env=ENV)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLessEqual(len(done.stdout.strip().splitlines()), 2)
        return done.stdout

    def put(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def edit(self, old, new):
        text = self.sheet.read_text(encoding="utf-8")
        self.assertIn(old, text)
        self.sheet.write_text(text.replace(old, new, 1), encoding="utf-8")

    def done(self, step, proof):
        lines = self.sheet.read_text(encoding="utf-8").splitlines()
        at = next(i for i, line in enumerate(lines) if line.startswith("| %s |" % step))
        cells = lines[at].split("|")
        lines[at] = "|".join(cells[:-3] + [" %s " % proof] + cells[-2:])
        self.sheet.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def write_steps(self):
        self.edit("> <依頼主の言葉>", "> 雨の通りを映画みたいに")
        self.edit("<段の名>", "通りを組む")
        self.edit("<何が揃えば次へ>", "通して見られる")

    def test_first_real_opening_lacks_the_sheet_before_its_first_cook(self):
        self.put(".claude/brigade.md", ROSTER)
        self.put(".claude/kitchen.md", "# 決まり\n" + "長い決まり\n" * 500)
        said = self.run_open("next")
        self.assertIn("順番の紙が無い", said)
        self.assertIn("lay", said)
        self.assertFalse(self.sheet.exists())

    def test_second_real_opening_lacks_the_sheet_and_lay_keeps_its_papers(self):
        self.put(".claude/brigade.md", ROSTER)
        self.put(".claude/agent-memory/x/MEMORY.md", "")
        self.assertIn("順番の紙が無い", self.run_open("next"))
        self.assertIn("依頼主の最初の言葉", self.run_open("lay"))
        self.assertEqual((self.root / ".claude" / "brigade.md").read_text(encoding="utf-8"), ROSTER)
        self.assertTrue((self.root / ".claude" / "tickets").is_dir())

    def test_step_by_step_names_the_next_thing_and_waits_before_making(self):
        self.run_open("lay")
        self.edit("> <依頼主の言葉>", "> 雨の通りを映画みたいに")
        said = self.run_open("next")
        self.assertIn("段を書", said)
        self.assertIn("依頼主に見せ", said)
        self.edit("<段の名>", "通りを組む")
        self.edit("<何が揃えば次へ>", "通して見られる")
        self.assertIn("段 1（見る）", self.run_open("next"))
        self.done(1, "手本を三つ見た")
        self.assertIn("段 2（決める）", self.run_open("next"))
        self.done(2, "道と灯と雨")
        said = self.run_open("next")
        self.assertIn("依頼主に見せ", said)
        self.assertIn("待つ", said)
        self.done(3, "「はい」")
        self.assertIn("置かない", self.run_open("next"))
        self.done(4, "置かない: 一皿だけ")
        self.assertIn("段 5（作る）", self.run_open("next"))
        self.done(5, "通して見た")
        self.assertIn("全部の段が済", self.run_open("next"))

    def test_a_guess_or_a_note_is_not_the_clients_yes(self):
        self.run_open("lay")
        self.write_steps()
        self.done(1, "見た")
        self.done(2, "決めた")
        for cell in ("仮: 「はい」のはず", "見せた", "「」"):
            self.done(3, cell)
            self.assertIn("依頼主に見せ", self.run_open("next"), cell)

    def test_a_dropped_row_is_asked_back(self):
        self.run_open("lay")
        self.write_steps()
        kept = [x for x in self.sheet.read_text(encoding="utf-8").splitlines() if not x.startswith("| 3 |")]
        self.sheet.write_text("\n".join(kept) + "\n", encoding="utf-8")
        self.assertIn("見せる", self.run_open("next"))

    def test_a_grown_kitchen_with_its_own_sheet_only_hears_the_step_now(self):
        self.put(".claude/brigade.md", "順番の紙: `docs/now/order.md`（一枚）\n")
        self.put("docs/now/order.md", "# 順番\n\nいまの段: 4. 磨き\n\n| 段 | 印 |\n|---|---|\n| 4 | |\n")
        said = self.run_open("next")
        self.assertIn("4. 磨き", said)
        self.assertNotIn("依頼主", said)
        self.run_open("lay")
        self.assertFalse(self.sheet.exists())

    def test_a_sheet_beside_the_roster_is_found(self):
        self.put(".claude/order.md", "# now: 2\n")
        self.assertIn("2", self.run_open("next"))


if __name__ == "__main__":
    unittest.main()
