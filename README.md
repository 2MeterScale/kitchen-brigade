# kitchen-brigade

An Agent Skill for projects where work is handed to sub-agents again and again. It follows the open Agent Skills format (SKILL.md, references/, scripts/, templates/), so it works in Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Copilot and others. Where a tool lacks sub-agents, parallel runs or a live board, `references/harnesses.md` says what to do instead.

Spawning a fresh agent per job means every agent rediscovers the same tooling, know-how evaporates, and agents undo each other's work. This skill sets up **standing roles ("stations")**: the same kind of work always goes to the same role, each role keeps a notebook, and notebooks are **indexed and searched instead of re-read**.

The skill text is written in Japanese, with a glossary of the kitchen terms at its head. It works for any kind of project (code, writing, research, design, video).

## What is in it

- `skills/kitchen-brigade/SKILL.md` - the method: role types, what files to place, how to hand off work, how to reorganise roles, how to keep agent-to-agent traffic cheap, how to run the roles in a fixed order with a script, how to have fresh eyes look at the kitchen itself, and order handling: a ticket carries its state on its first line, the head chef closes it only after checking its content, and the order page lists tickets, not decisions or history.
- `skills/kitchen-brigade/references/harnesses.md` - per tool: where definitions go, how to pick a model, parallel runs, isolated working copies, continuing a running agent, fixed-order scripts, notebook folders; and what to do when a tool cannot.
- `skills/kitchen-brigade/references/board.md` - the live board, two ways.
- `skills/kitchen-brigade/templates/` - starting files for the roster, the shared rules, a station definition and a notebook; `board.html`, a one-screen live board that is a Claude artifact (Claude option only).
- `skills/kitchen-brigade/scripts/` - small tools, Python standard library only:
  - `notes.py` - notebooks as an index plus one note per topic (`recall`, `show`, `add`, `split`, `stats`). The notes folder opens as an Obsidian vault.
  - `notesplit.py`, `textrank.py`, `kitchen_dir.py` - used by `notes.py` and `codemap.py`.
  - `codemap.py` - where a declaration is and which lines it spans, so agents read a range, not a whole file (Swift out of the box; add a regular expression for other languages).
  - `board.py` - a harness-neutral board: keeps `board.json`, renders `board.md` and a standalone `board.html`.

Scripts find their folder by themselves (the first of `.claude`, `.agents`, `.codex`, `.gemini`, `.opencode` that has `agent-memory/`); force it with `KITCHEN_DIR`, and the project root with `KITCHEN_ROOT`.

## Install

Put the folder `skills/kitchen-brigade` where your tool reads skills.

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

## License

MIT. See `LICENSE`.
