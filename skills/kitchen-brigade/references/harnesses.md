# Harness mapping

SKILL.md names capabilities, not tools. Look up your harness here. If a cell says "not available", do the step yourself in the main thread, in order (see "When a capability is missing" below). "unverified" means not confirmed from a primary source on 2026-12-12; confirm before relying on it.

Example hand mapping (Claude Code): light = haiku, mid = sonnet, strong = opus. Other harnesses: your cheapest, your default, and your most capable model.

`<kitchen dir>` in SKILL.md is the folder of the harness's agent settings. `scripts/` pick it themselves: the first of `.claude .agents .codex .gemini .opencode` that already holds `agent-memory/`, else `.claude` or `.agents`, else `.agents`. Force it with the environment variable `KITCHEN_DIR`. Keep the notebook folder and `kitchen.md` in one place even when several harnesses read the project: symlink the others to it.

| Capability (word used in SKILL.md) | Claude Code | Codex CLI | Gemini CLI | OpenCode | Cursor | Copilot / VS Code | Goose | Amp |
|---|---|---|---|---|---|---|---|---|
| Skill location | `.claude/skills/` | `.agents/skills/` | workspace `.gemini/skills/` or `.agents/skills/` (`.agents` wins); user `~/.gemini/skills/` or `~/.agents/skills/` | `.opencode/skills/`, `.claude/skills/`, `.agents/skills/` | `.agents/skills/` or `.cursor/skills/` (also reads `.claude/skills/` and `.codex/skills/`) (per current docs) | `.github/skills/` | `.agents/skills/` | unverified |
| Invoke by hand | `/kitchen-brigade` | `$kitchen-brigade` or `/skills` | `/skills` manages skills; the model activates one by its description | ask by name | `/` then the skill name (per current docs) | `/kitchen-brigade` | unverified | unverified |
| Sub-agent (a role the chef hands work to) | Agent tool; definition file `.claude/agents/<name>.md` | ask it to spawn an agent; definition `.codex/agents/<name>.toml` (name, description, developer_instructions) | definition `.gemini/agents/<name>.md` | `subagent` tool; definition `.opencode/agents/<name>.md` (mode: subagent) | `.cursor/agents/<name>.md` (also reads `.claude/agents/`) (per current docs) | skill `context: fork` (experimental) | unverified | unverified |
| Light / mid / strong hand per agent | `model:` in the definition or at spawn | `model`, `model_reasoning_effort` in the TOML; `[agents] default_subagent_model` | `model:` in `.gemini/agents/<name>.md` (default `inherit`) | `model: provider/model` (variant `#high` etc.) in the definition | `model:` in the definition (`inherit` or a model id) (per current docs) | `model:` in the custom agent file (availability depends on the harness) | per run via `--provider/--model`; per sub-agent unverified | unverified |
| Several agents in parallel | several Agent calls in one message | yes; parent waits; cap `agents.max_concurrent_threads_per_session`; advised for read-heavy jobs | unverified | sub-agents run in the background as child sessions (concurrency not stated) | several sub-agents in one message; background ones with `is_background: true` (per current docs) | yes, for independent tasks; no limit documented | unverified | unverified |
| Isolated working copy (worktree) | `isolation: worktree` in the definition; branches from the default branch | by hand: `git worktree add ../x -b branch` (works everywhere) | by hand | by hand | ask for an isolated worktree per sub-agent (per current docs) | by hand | by hand | by hand |
| Continue a running agent | SendMessage by id (not into a script's agents) | steer by asking; `/subagents` switches thread | not available (an agent reports when done) | unverified (parent gets a report after each round) | resume by agent id (per current docs) | not available | unverified | unverified |
| Fixed-order run script (flow) | Workflow tool: a script with `agent`, `parallel`, `pipeline` steps and an output `schema` | a shell script calling `codex exec "<prompt>"` in order (`--sandbox workspace-write` to allow edits, `-o <file>` saves the final message, `--json` for events) | a shell script calling `gemini -p "<prompt>" -o json` in order (`--approval-mode yolo` to allow edits unattended; `-m` sets the model) | a shell script calling `opencode run "<prompt>"` in order (flags: see `opencode run --help`) | headless CLI: unconfirmed for Cursor itself | a shell script calling `copilot -p "<prompt>" -s --no-ask-user --allow-tool=<tools>` in order (`--model` sets the model) | a shell script calling `goose run -t "<prompt>"` in order (`--recipe`, `--provider/--model`, `--output-format json`) | unverified |
| Persistent memory folder (the station's notebook) | `memory: project` in the definition loads `.claude/agent-memory/<name>/MEMORY.md` | files under `.agents/agent-memory/<name>/`; the definition's first line says "read your index" | `.gemini/agent-memory/` or `.agents/agent-memory/`; same first line | `.agents/agent-memory/`; same first line | `.agents/agent-memory/`; same first line | `.agents/agent-memory/`; same first line | same | same |
| Always-on project file (put "Start here" pointer) | CLAUDE.md | AGENTS.md | GEMINI.md | AGENTS.md | rules / AGENTS.md | `.github/copilot-instructions.md` / AGENTS.md | AGENTS.md (unverified) | AGENTS.md |
| Live board | Claude artifact (`templates/board.html`) | `board.py render` -> `board.md` / `board.html` | same | same | same | same | same | same |
| Scheduled wake-up (loosening every ~2 h, cleaning every ~1 h) | `/loop` with an interval, or the schedule skill for cloud runs | the docs list a 'Scheduled tasks' page (not verified); otherwise OS cron calling `codex exec` | not available (unverified); OS cron calling `gemini -p` | not available (unverified); OS cron calling `opencode run` | unverified | unverified | `goose schedule add --cron "<6-field cron>"` | unverified |
| Run a shell script from the agent | Bash | shell | shell tool | bash tool | terminal | terminal tool | shell | unverified |

The `scripts/` (`notes.py`, `codemap.py`, `board.py`) are plain Python and run from any of these.

## When a capability is missing
- No sub-agents: one agent plays the types in turn (decide, prepare, check). The outside eye becomes a new conversation or a separate run with only the diff and the ticket. Hand-offs are one-shot: a ticket in, a report file out.
- No parallel runs: run the jobs one after another, smallest first. Same-file jobs never overlap anyway.
- No isolated working copy: `git worktree add` by hand, or one writer at a time on a branch.
- Cannot continue a running agent: end each hand-off with a report file; a follow-up starts a new agent with the old report and the new instruction attached.
- No fixed-order script tool: write a plain shell script that calls the harness's non-interactive command for each step, passes the previous step's report file to the next, and runs the checks between steps. Waves in SKILL.md map to groups of steps; "parallel" becomes background jobs with `wait`.
- One model only: use it everywhere, narrow the hand-off and make the check finer instead of raising the hand.
- No automatic notebook loading: the definition's first line says "read `<kitchen dir>/agent-memory/<name>/MEMORY.md` only".
- No timer: do loosening, retrospective and cleaning at each natural break (after a return, before a hand-off, at the start of a session). Cleaning is a script, so OS cron can run `sweep.py --apply` alone; loosening and retrospective need an agent, so cron must call the harness's non-interactive command with the prompt from SKILL.md's section.
- No live board: `board.py`, as in `references/board.md`.

## The door (`scripts/open.py door`)
- Claude Code: `hooks/kitchen-door.py` as a `PreToolUse` hook with matcher `Agent` in `settings.json` (`python3 <skill folder>/hooks/kitchen-door.py`). It stops only the chef, only in a folder with a kitchen, and lets the call through on any error of its own.
- No hooks: whoever sends cooks runs `open.py door <project> --ticket <t> --send <name>` first, and sends only on exit 0. `--send` keeps the record the sous-chef rule counts, and prints what to tell the client when the cook goes out on an assumption.
- A quoted yes and a new remark are checked against the session record only where there is one (`--transcript`; the hook passes it). Without it the words are taken as written.

## Harness-specific notes
- Claude Code: a definition added mid-session may not be selectable for a while; use a general-purpose agent told to read the definition and the notebook. An isolated working copy starts from the default branch, so the rules say "first move to the commit in the instruction". Agents inside a Workflow script cannot be sent messages and cannot wait on a background build.
- Codex: the notes above are from the subagents page; read it for concurrency limits before a wave of more than a few agents.
- Skill-less harness: put "For setting up or changing standing roles, read `<path>/SKILL.md`" in the always-on file, or paste the SKILL.md body into the rules file or the first message.
- Gemini CLI: the docs say free-tier users were moved to a successor CLI in 2026-06; check which CLI you have.
- Amp: manual pages to check: Skills, Models & Subagents, Execute Mode, Automations (ampcode.com/manual).
