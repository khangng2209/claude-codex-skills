# Claude Code + Codex Skills

Skills for running Claude Code and the OpenAI Codex CLI as one team: Claude Code plans, briefs, reviews and checks; Codex writes the code. Each package lives at `skills/<skill-name>/SKILL.md`, with UI metadata, references and scripts kept beside the entrypoint.

## Install in one command

```bash
curl -fsSL https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/install.sh | bash
```

It clones this repo to `~/.claude-codex-skills` (re-run to update), links both skills into `~/.claude/skills`, makes Codex read the rule (`~/.codex/AGENTS.md`), registers the guard hook, adds the pointer lines to `~/.claude/CLAUDE.md`, installs the OpenAI Codex plugin, and adds the Playwright MCP to Codex. It moves anything it replaces to a `.bak-<time>` file, adds no permission rules, and prints what is left for you (`codex login`, `/codex:setup`).

Check a machine any time (read-only, changes nothing): `curl -fsSL https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/install.sh | bash -s -- --doctor` (`--no-ping` skips the live calls, `--deep` also checks Codex in your Chrome). Each ✗ or ! comes with its fix.

Options (after `bash -s --`): `--with-chrome` also lets Codex use your signed-in Chrome profile (needs the Playwright Extension; `--chrome-profile "Profile 1"` if it isn't `Default`), `--dry-run` shows what it would do.

## Install with the Skills CLI

List the packages in this repository:

```bash
npx skills add khangng2209/claude-codex-skills --list
```

Install the leader skill for Claude Code, for every project:

```bash
npx skills add khangng2209/claude-codex-skills --skill claude-lead --skill orchestration -g -a claude-code
```

Then follow its one-time setup ([`skills/claude-lead/references/setup.md`](skills/claude-lead/references/setup.md)): Codex reads the same file through `~/.codex/AGENTS.md`, the OpenAI Codex plugin is the bridge, a hook guards the rule, and the Playwright MCP gives Codex a browser for its UI checks. Start a new agent session after installing so the skill catalog refreshes.

The Skills CLI installs packages from GitHub repositories; see the [Skills CLI documentation](https://www.skills.sh/docs/cli). The [skills.sh directory](https://skills.sh/) lists skills from public repositories as they are installed.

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
