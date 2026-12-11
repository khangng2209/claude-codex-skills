# Claude Code + Codex Skills

Skills for running Claude Code and the OpenAI Codex CLI as one team: Claude Code plans, briefs, reviews and checks; Codex writes the code. Each package lives at `skills/<skill-name>/SKILL.md`, with UI metadata, references and scripts kept beside the entrypoint.

## Install (one command)

```bash
npx skills add khangng2209/claude-codex-skills --skill '*' -g -a claude-code -y
```

That's all you run. Start a new Claude Code session: the first time `claude-lead` loads, Claude checks the machine (read-only) and, if anything is missing, asks you once to finish the setup, then does it itself: links so Codex reads the same rule (`~/.codex/AGENTS.md`), the guard hook, pointer lines in `~/.claude/CLAUDE.md`, the OpenAI Codex plugin, and the Playwright MCP for Codex. Anything it replaces is moved to a backup; it adds no permission rules. You're left only with what needs you: `codex login` if Codex isn't signed in, and `/reload-plugins` + `/codex:setup`.

(The Skills CLI only copies skill folders and can't run setup steps, so the installer ships inside `claude-codex-setup` and Claude runs it on first use.)

### Without an agent session

Clone the repo, read `skills/claude-codex-setup/scripts/install.py` if you like, then run the local script (nothing is downloaded and run unseen):

```bash
git clone https://github.com/khangng2209/claude-codex-skills ~/.claude-codex-skills
bash ~/.claude-codex-skills/install.sh            # install or update
bash ~/.claude-codex-skills/install.sh --doctor   # check only, changes nothing
```

Options: `--approve-browser-tools` lets Codex use its browser tools without asking each time (needed for unattended UI checks; off by default), `--with-chrome` lets Codex use your signed-in Chrome profile (needs the Playwright Extension; `--chrome-profile "Profile 1"` if it isn't `Default`), `--dry-run` shows what it would do; for `--doctor`, `--no-ping` skips the live calls and `--deep` also checks Codex in your Chrome.

### Subagents

The installer also links 12 helper subagents into `~/.claude/agents` (skill `leader-subagents` says which to use when; code-writing helpers only when Claude is the coder): `diff-reviewer`, `ui-verifier`, `code-scanner`, `design-qa`, `taste-checker`, `doc-writer`, `changelog-keeper`, `taste-recorder`, `bulk-editor`, `kit-conformer`, `figma-builder`, `content-writer`.

### In each repo

At the first request in a repo, Claude adds the repo's shared files from templates if they're missing: `AGENTS.md` (shared rules, pointing to `claude-lead`; "This repo" filled from the repo), `CLAUDE.md` (`@AGENTS.md`), `docs/HANDOFF.md` (task board, in progress), `docs/DECISIONS.md` (settled rules) and, for a repo with a UI, `docs/design/taste.md` (the owner's design taste). Existing files are never overwritten, only given the missing pointer; nothing is committed.

## How the skills fit

[`orchestration`](skills/orchestration/SKILL.md) is the router: it runs a request through nine phases and hands each step to the skill that owns it. [`claude-lead`](skills/claude-lead/SKILL.md) is the one locked rule both agents read.

```text
claude-lead (the rule + roles switch)
└─ orchestration (phases, task board, report)
   ├─ plan-review      → plan checked before any code
   ├─ task-brief       → one brief per task
   ├─ agent-bridge     → dispatch to Codex or Claude, by model tier
   ├─ parallel-lanes   → one worktree per task
   ├─ worker-tasks     → non-code work (images, storyboards, renders)
   ├─ codex-browser    → UI checks, signed-in pages
   ├─ leader-subagents → helpers for review, UI checks, docs, taste
   └─ review-gate      → fail-closed review, 3-round fix cap
switch-roles        → change who leads / codes / works
claude-codex-setup  → install, doctor, sign-in and error fixes
```

## Skills

| Skill | Owns |
| --- | --- |
| [`claude-lead`](skills/claude-lead/SKILL.md) | The locked rule: roles switch (Leader / Coder / Worker), the eight rules, the coder's part, the 5-minute exception; Codex reads it as `~/.codex/AGENTS.md`; a hook guards it |
| [`orchestration`](skills/orchestration/SKILL.md) | The nine phases, the task board, the report, and which skill owns each step |
| [`task-brief`](skills/task-brief/SKILL.md) | The brief template, quick-fix briefs, whole sources, data markers against injected text |
| [`agent-bridge`](skills/agent-bridge/SKILL.md) | Calling the other agent for each role pairing (plugin, `codex exec`, `claude -p`, subagents), model tiers (`models.json`), quick fixes |
| [`parallel-lanes`](skills/parallel-lanes/SKILL.md) | Worktree lanes, ports, patches back, conflicts, max 4 |
| [`plan-review`](skills/plan-review/SKILL.md) | Two-tier plan review, juror on disagreement, fail-closed, 3 rounds |
| [`review-gate`](skills/review-gate/SKILL.md) | Risk markers, the review checklist, severities, the fix loop |
| [`worker-tasks`](skills/worker-tasks/SKILL.md) | Non-code work and what Codex can or can't do as the worker |
| [`codex-browser`](skills/codex-browser/SKILL.md) | Headless Playwright for UI checks, the user's signed-in Chrome via the Playwright Extension |
| [`leader-subagents`](skills/leader-subagents/SKILL.md) | The 12 helper subagents, gated by the roles switch, by phase; a repo's own helpers |
| [`switch-roles`](skills/switch-roles/SKILL.md) | The roles questionnaire |
| [`claude-codex-setup`](skills/claude-codex-setup/SKILL.md) | Installer, doctor, first-use setup, preflight, sign-in without the terminal, known errors |

Install only some: `npx skills add khangng2209/claude-codex-skills --skill claude-lead --skill orchestration -g -a claude-code` (the router names the others; without them it can't hand steps off).

## Requirements

- [Claude Code](https://claude.com/claude-code)
- [Codex CLI](https://www.npmjs.com/package/@openai/codex), signed in (`codex login`)
- The OpenAI plugin for Claude Code: [`openai/codex-plugin-cc`](https://github.com/openai/codex-plugin-cc) (the installer adds it)
- Node.js 18.18+, git, python3

## Maintain the repository

- One task boundary per skill; triggers in the YAML `description`; details in `references/`.
- A rule lives in one file: the rule in `claude-lead`, each procedure in its own skill; others only point to it.
- Keep `agents/openai.yaml` beside each `SKILL.md`; add a new skill to the table above (the installer links every `skills/*/SKILL.md` on its own).
