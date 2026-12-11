---
name: claude-codex-setup
description: "Install, check and repair the Claude Code + Codex setup on a machine and in each repo (AGENTS.md, CLAUDE.md, docs/HANDOFF.md, docs/DECISIONS.md, docs/design/taste.md created from templates at the first request in a repo; 12 helper subagents linked into ~/.claude/agents): the bundled installer (links every skill, Codex reads the rule, the guard hook, the OpenAI Codex plugin, Codex's Playwright MCPs), the read-only doctor check, first-use setup after npx skills add, the per-session preflight, sign-in without the terminal, and fixes for known errors (wrong account, billing, approvals, codex exec traps, Chrome extension). Use on a new machine, at intake, or when a call between the agents fails."
---

# Setup, preflight and fixes

Installer and check: [scripts/install.sh](scripts/install.sh). What it does step by step: [references/setup.md](references/setup.md). Preflight, sign-in and known errors: [references/troubleshooting.md](references/troubleshooting.md).

## First use on a machine (setup finishes itself)

`npx skills add` only copies skill folders; this installer ships inside this one. The first time `$claude-lead` loads in a session on a machine (Claude, before any other step):

1. Run the read-only check: `bash <this skill>/scripts/install.sh --doctor --no-ping`.
2. All ✓ (warnings are fine): go on; don't run it again this session.
3. Any ✗ in links, hook, settings, plugin or Codex config: ask the user **once**, in one line: "Finish setting up the Claude + Codex skills on this machine (links for Codex, the guard hook, the Codex plugin, Codex's browser)? It moves anything it replaces to a backup." On yes run `bash <this skill>/scripts/install.sh` (add `--with-chrome` only if the user wants Codex in their signed-in Chrome, and `--approve-browser-tools` only if they want Codex's browser actions approved in advance), then the check again, and tell the user only what is left for them (`codex login`, `/reload-plugins` and `/codex:setup`, the Chrome token). If running it is refused, give the user that one command.
4. ✗ in tools or sign-in: [references/troubleshooting.md](references/troubleshooting.md) (sign-in without the terminal).

Codex skips this section.

## First request in a repo (its files make themselves)

Installing sets up the machine; each repo needs its own shared files so both agents (and the next session) see the same state. At the first led request in a repo (Claude, before the plan; Codex skips this), check the repo root for `AGENTS.md`, `CLAUDE.md`, `docs/HANDOFF.md`, `docs/DECISIONS.md`, and, when the repo has a UI, `docs/design/taste.md`:

1. **Missing ones are created** from [templates/](templates/) without asking (they are plain docs). Fill `AGENTS.md` › "This repo" from the repo itself (README, `package.json` scripts or the build files): what it is, how to run it, its checks; `{{DATE}}` in HANDOFF is today. A repo with a UI also gets `docs/design/taste.md` (from `TASTE.template.md`) and a line under "Before you change anything" in `AGENTS.md` pointing to it.
2. **Existing ones are never overwritten.** Only add what is missing: `CLAUDE.md` without `@AGENTS.md` gets that line at the top; `AGENTS.md` without a pointer to `claude-lead` gets the template's "Leader and coder" section at the end. Nothing else in them changes.
3. Nothing is committed; tell the user in one line which files were created or extended.

From then on the task board lives in `docs/HANDOFF.md` › Tasks (skill `orchestration`).

## Subagents for the leader

[subagents/](subagents/) holds 12 Claude Code subagents the installer links into `~/.claude/agents` (every repo): `diff-reviewer` (review the coder's diff), `ui-verifier` (Playwright check), `code-scanner`, `bulk-editor`, `doc-writer`, `changelog-keeper`, `content-writer`, `taste-recorder`, `taste-checker`, `design-qa`, `figma-builder`, `kit-conformer`. The leader hands them read-only sweeps, reviews, doc and taste upkeep; code still goes to the coder (`$claude-lead`).

## Commands

| Need | Command |
| --- | --- |
| Install or update (re-run is safe) | `bash <this skill>/scripts/install.sh` (the logic is the local `install.py` beside it; nothing is downloaded and run) |
| Let Codex use its browser tools unattended (only if the user says so) | `… --approve-browser-tools` |
| Check only, changes nothing | `… --doctor` (`--no-ping` skips the live calls, `--deep` also checks Codex in the user's Chrome) |
| Codex in the user's signed-in Chrome | `… --with-chrome [--chrome-profile "Profile 1"]` |
| See what it would do | `… --dry-run` |

## Never

- An agent never types a password, a one-time code or a token, and never opens, prints or edits a file that holds one (`~/.codex/config.toml` once it has the Chrome token, `~/.codex/auth.json`, Claude's credentials). The installer and doctor never open credential files: sign-in is checked with `codex login status` and `claude auth status`, and `config.toml` is only parsed to name the line of an error.
- An agent never adds a permission rule (Claude allow rules, Codex `prefix_rule … allow`, sandbox network): it names the exact line and the risk; the user adds it.
