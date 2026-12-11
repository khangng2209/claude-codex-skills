---
name: claude-codex-setup
description: "Install, check and repair the Claude Code + Codex setup on a machine: the bundled installer (links every skill, Codex reads the rule, the guard hook, the OpenAI Codex plugin, Codex's Playwright MCPs), the read-only doctor check, first-use setup after npx skills add, the per-session preflight, sign-in without the terminal, and fixes for known errors (wrong account, billing, approvals, codex exec traps, Chrome extension). Use on a new machine, at intake, or when a call between the agents fails."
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
