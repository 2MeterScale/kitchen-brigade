# kitchen-brigade

An Agent Skill for projects where work is handed to sub-agents again and again. It follows the open Agent Skills format (SKILL.md, references/, scripts/, templates/), so it works in Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Copilot and others. Where a tool lacks sub-agents, parallel runs or a live board, `references/harnesses.md` says what to do instead.

Spawning a fresh agent per job means every agent rediscovers the same tooling, know-how evaporates, and agents undo each other's work. This skill sets up **standing roles ("stations")**: the same kind of work always goes to the same role, each role keeps a notebook, and notebooks are **indexed and searched instead of re-read**.

The skill text is written in Japanese, with a glossary of the kitchen terms at its head. It works for any kind of project (code, writing, research, design, video).

## What is in it

- `skills/kitchen-brigade/SKILL.md` - the method: role types, what files to place, how to hand off work, how to reorganise roles, how to keep agent-to-agent traffic cheap, how to run the roles in a fixed order with a script, how to have fresh eyes look at the kitchen itself, and order handling: a ticket carries its state on its first line, the head chef closes it only after checking its content, and the order page lists tickets, not decisions or history.
- `skills/kitchen-brigade/references/harnesses.md` - per tool: where definitions go, how to pick a model, parallel runs, isolated working copies, continuing a running agent, fixed-order scripts, notebook folders; and what to do when a tool cannot.
- `skills/kitchen-brigade/references/board.md` - the live board, two ways.
- `skills/kitchen-brigade/templates/` - starting files for the roster, the shared rules, a station definition, a notebook and the order sheet (`order.md`); `board.html`, a one-screen live board that is a Claude artifact (Claude option only).
- `skills/kitchen-brigade/scripts/` - small tools, Python standard library only:
  - `notes.py` - notebooks as an index plus one note per topic (`recall`, `show`, `add [--source]`, `split`, `stats [--unused DAYS]`; pulled notes are logged to `cache/recall-log.tsv`). The notes folder opens as an Obsidian vault.
  - `notesplit.py`, `textrank.py`, `kitchen_dir.py` - used by `notes.py` and `codemap.py`.
  - `codemap.py` - where a declaration is and which lines it spans, so agents read a range, not a whole file (Swift out of the box; add a regular expression for other languages).
  - `open.py` - opening a kitchen: `lay` puts the starting papers, `next` says the one thing to do now, `door` says why an agent may not be sent yet (no order sheet, making before deciding, no sous-chef by the fourth maker).
  - `board.py` - a harness-neutral board: keeps `board.json`, renders `board.md` and a standalone `board.html`.
- `skills/kitchen-brigade/hooks/kitchen-door.py` - optional Claude Code hook that runs the door before an agent is launched. `tests/test_open.py` replays the openings the rules come from.

Scripts find their folder by themselves (the first of `.claude`, `.agents`, `.codex`, `.gemini`, `.opencode` that has `agent-memory/`); force it with `KITCHEN_DIR`, and the project root with `KITCHEN_ROOT`.

## Install

Put the folder `skills/kitchen-brigade` where your tool reads skills.

Tested in Claude Code. The other tools in this table read the same format; their paths were checked against each tool's docs, not run.

| Tool | Project folder | User folder |
|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| Codex | `.agents/skills/` | `~/.agents/skills/` |
| Gemini CLI | `.gemini/skills/` or `.agents/skills/` | `~/.gemini/skills/` or `~/.agents/skills/` (or `gemini skills install <git-url>`) |
| OpenCode | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `~/.config/opencode/skills/`, `~/.claude/skills/`, `~/.agents/skills/` |
| Cursor | `.cursor/skills/` (also reads `.claude/skills/`) | unverified |
| Copilot / VS Code | `.github/skills/` | `~/.copilot/skills/` |
| Goose | `.agents/skills/` | `~/.agents/skills/` |

`.agents/skills/` is the common folder. Keep one copy and symlink the others to it.

macOS / Linux:

```sh
git clone https://github.com/2MeterScale/kitchen-brigade.git
cp -R kitchen-brigade/skills/kitchen-brigade ~/.agents/skills/   # or .claude/skills, etc.
```

Windows (PowerShell):

```powershell
git clone https://github.com/2MeterScale/kitchen-brigade.git
Copy-Item -Recurse kitchen-brigade\skills\kitchen-brigade "$env:USERPROFILE\.agents\skills\"
```

Then, in a project, ask your agent to set up a kitchen ("厨房を組んで" / "set up stations for this project"). The skill tells it to copy the scripts into `tools/brigade/` of the project. A tool with no skill support: put "For setting up or changing standing roles, read `<path>/SKILL.md`" in its always-on file (AGENTS.md or similar).

Requires Python 3.9 or newer for the scripts. No network, no packages.

## Questions and answers

**Who is it for?**
Someone who gives work to AI sub-agents more than once in the same project (code, writing, research, design, video) and sees them redo the same research or undo each other's work.

**What do I need first, and what does it cost?**
A tool that reads SKILL.md. Tested in Claude Code; other tools in the table are format-supported (paths checked against their docs). (The Cursor user folder is marked unverified in the table.) The scripts need Python 3.9 or newer, standard library only: no network, no packages. No paid service besides the agent tool you already use. MIT-licensed. Sub-agents, parallel runs and a live board are optional; `references/harnesses.md` says what to do when your tool lacks one.

**How is it different from nearby tools?**
Claude Code's built-ins came first, and they cover much of the mechanism. This skill (Dec 2026) is the operating discipline on top. Sources: code.claude.com docs, read 2026-12-12; the full comparison is in `docs/prior-art.md`.

- **Agent Teams** (2026-02-05 with Opus 4.6, still experimental): a lead plus teammates with a shared task list. Overlap: a task table and parallel workers. We add: only the head chef closes a ticket (teammates can mark their own tasks done), a ticket survives across sessions (a team does not survive a resume), and a guide on which work suits a team and which does not.
- **Sub-agent `memory: project`** (v2.1.33, Feb 2026; the date is from secondary articles, unverified): loads the first 200 lines or 25KB of `MEMORY.md`. The stations use it. We add an index of at most 60 lines, one note per topic, and `notes.py recall`, to stay inside that limit.
- **Workflows** (introduction date unverified): saved scripts that run many agents in order. Our "flows" are a use of them in Claude Code. We add guidance on what goes in a flow: order of stages, waves, where the chef stands.
- **gstack** (MIT, spring 2026; sources disagree on March or April) and **BMAD** (MIT; first date unverified): packs of roles cut by phase (plan, review, QA; analysis, design, build). We cut by the thing a role owns, and each role keeps a notebook.
- **obra/superpowers** dispatches a fresh sub-agent per task, with a review after each. We send the same kind of work to the same standing role. Not limited to software projects.

**What does a session look like?**
In a project you say "set up stations for this project" (or 厨房を組んで). The agent copies the scripts into `tools/brigade/` and creates a roster, shared rules, one definition per station and a notebook from the templates. Later jobs of the same kind go to the same station.

## License

MIT. See `LICENSE`.

## 日本語

サブエージェントに仕事を何度も渡すプロジェクトで、持ち場（役）を決め、同じ種類の仕事を同じ役に渡すためのスキルです。役ごとに帳面を持たせ、読み直す代わりに探します。

- **誰のため?** 同じプロジェクトで AI のサブエージェントに繰り返し仕事を渡し、毎回の調べ直しや、役どうしの上書きに困っている人（コード、文章、調べ物、デザイン、動画）。
- **要る物、お金は?** スキルを読む道具と、スクリプト用の Python 3.9 以上（標準ライブラリのみ）。Claude Code で試しています。Install の表の他の道具は、形式は対応で、置き場は各道具の文書で確かめました（動かしてはいません）。使っているエージェント自体の料金のほかに、有料のサービスは出てきません。MIT ライセンス。
- **似た物との違い:** Claude Code の組み込み（Agent Teams 2026-02-05、`memory:`、Workflows）が先にあり、重なる所は多いです。このスキルは 2026-12 で後から出ました。足したのは仕組みでなく運用の決まり（閉じるのはシェフだけ、帳面は索引と札で引く、Agent Teams を使う仕事の選び方）。gstack と BMAD は工程で役を切り、こちらは受け持つ物で切ります。obra/superpowers は仕事ごとに新しい役を立て、こちらは同じ種類の仕事を同じ役に渡します。詳しくは `docs/prior-art.md`（日付の未確認も書いてあります）。
- **例:** プロジェクトで「厨房を組んで」と頼むと、スクリプトを `tools/brigade/` に写し、名簿、共通の決まり、持ち場の定義、帳面を雛形から作ります。
