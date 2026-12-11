# Claude Code + Codex Skills

Skills for running Claude Code and the OpenAI Codex CLI as one team: Claude Code plans, briefs, reviews and checks; Codex writes the code. Each package lives at `skills/<skill-name>/SKILL.md`, with UI metadata, references and scripts kept beside the entrypoint.

## Install (one command)

```bash
npx skills add khangng2209/claude-codex-skills --skill claude-lead --skill orchestration -g -a claude-code
```

That's all you run. Start a new Claude Code session: the first time `claude-lead` loads, Claude checks the machine (read-only) and, if anything is missing, asks you once to finish the setup, then does it itself: links so Codex reads the same rule (`~/.codex/AGENTS.md`), the guard hook, pointer lines in `~/.claude/CLAUDE.md`, the OpenAI Codex plugin, and the Playwright MCP for Codex. Anything it replaces is moved to a backup; it adds no permission rules. You're left only with what needs you: `codex login` if Codex isn't signed in, and `/reload-plugins` + `/codex:setup`.

(The Skills CLI only copies skill folders and can't run setup steps, so the installer ships inside the skill and Claude runs it on first use.)

### Without an agent session

The same installer as a shell command, and a read-only health check:

```bash
curl -fsSL https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/install.sh | bash                  # install or update
curl -fsSL https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/install.sh | bash -s -- --doctor  # check only
```

Options (after `bash -s --`): `--with-chrome` lets Codex use your signed-in Chrome profile (needs the Playwright Extension; `--chrome-profile "Profile 1"` if it isn't `Default`), `--dry-run` shows what it would do; for `--doctor`, `--no-ping` skips the live calls and `--deep` also checks Codex in your Chrome.

## Choose the right entrypoint

| Request | Start with |
| --- | --- |
| The rule and the roles switch: one agent leads, the other writes all the code (Claude → Codex, Codex → Claude, or Claude → Claude subagents); locked, Codex reads it too | [`claude-lead`](skills/claude-lead/SKILL.md) |
| The procedure: intake, plan review panel, model tiers, briefs, parallel lanes, fail-closed review gate, fix cap, report | [`orchestration`](skills/orchestration/SKILL.md) |

## What `claude-lead` sets

- **One locked rule file.** The skill is the only place the working rule lives; `CLAUDE.md`, repo `AGENTS.md` files and agent memory only point to it. Change the rule there.
- **Codex writes 100% of the code**, small fixes included. Claude Code splits the work by files, writes self-contained briefs, runs Codex in parallel lanes (one git worktree each), logs every Codex thread, reviews the diff and runs the checks Codex's sandbox can't.
- **Codex checks its own UI** with the Playwright MCP and reports screenshots; Claude Code reviews them.
- **A roles switch, not a second rule.** `Leader:` / `Coder:` / `Worker:` (`claude` or `codex`) in the skill; Worker does the non-code work (images, storyboards, downloads, renders). Say "change roles" and the agent asks a short questionnaire and sets it; no manual editing. The guard hook reads it: it asks before Claude edits code when Claude leads (on the main thread only when Claude subagents are the coders), and stays quiet when Claude is the coder.
- **One exception.** A Codex round stuck for 5 minutes is taken over by Claude Code, which says so.
- **Preflight and fixes** ([troubleshooting.md](skills/claude-lead/references/troubleshooting.md)): both agents signed in to the right account before work starts; sign-in done for the user in a visible terminal and the browser (they only pick the account and click Authorize); known errors with what the agent does and what only the user does.

## What `orchestration` adds

- **Nine phases with gates**, from intake to report, and a task board that survives conversation summaries.
- **Risk markers** (sign-in, secrets, payments, migrations, deletion, production) force high effort, full checks and an adversarial Codex review; no quick-fix path.
- **Fail-closed review gate:** Claude and Codex review with different models; a missing check, screenshot or report section is a blocker, never "probably fine".
- **Fix loop capped at 3 rounds**, then the user decides.
- **Data markers** in briefs so pasted pages and logs can't instruct Codex.
- **Model tiers** (`fast` / `standard` / `reasoning`) per agent in one `models.json`; steps name tiers, never models.
- **Plan review panel** for big or risky requests: the other agent reviews the plan at two tiers, a `reasoning` juror settles disagreements, fail-closed, 3 rounds at most.

## Requirements

- [Claude Code](https://claude.com/claude-code)
- [Codex CLI](https://www.npmjs.com/package/@openai/codex), signed in (`codex login`)
- The OpenAI plugin for Claude Code: [`openai/codex-plugin-cc`](https://github.com/openai/codex-plugin-cc)
- Node.js 18.18+
