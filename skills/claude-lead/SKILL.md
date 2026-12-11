---
name: claude-lead
description: "LOCKED rule for every repo: Claude Code leads, Codex writes 100% of the code (small fixes included). Load BEFORE any code work: how Claude splits the work, briefs Codex, runs it through the OpenAI plugin `codex@openai-codex` or `codex exec` (parallel lanes), logs threads, reviews, checks and reports; what Codex may and may not do, including its own UI checks with the Playwright MCP. The only place this rule is written: change it here, nowhere else."
---

# Claude leads, Codex writes all the code

> **LOCKED.** This file is the **only** place the rule of who codes and how Claude Code and Codex work together is written.
> - Claude reads it through this skill; Codex reads it because `~/.codex/AGENTS.md` is a symlink to this file (setup: [references/setup.md](references/setup.md)).
> - `~/.claude/CLAUDE.md`, a repo's `AGENTS.md` / `CLAUDE.md` / decision log and agent memory only **point here**; they never restate it.
> - A repo may add its own specifics (brief rules, ports, env files, where tasks are logged), never a different rule of who codes.
> - When the user changes the rule: edit **this file** (and the "Rule history" at the bottom), in the same turn. No temporary notes elsewhere.

## The rule

Claude writes code: no

> The line above is a **switch the hook reads** ([scripts/codex-writes-code.py](scripts/codex-writes-code.py)): `no` = the hook asks the user before Claude edits a code file; `yes` = it stays quiet (e.g. a 50 / 50 split). Keep the exact wording `Claude writes code: yes|no` on its own line; change it together with the rule below, never the hook.

1. **Codex writes 100% of the code**: new work, refactors, tests, small fixes, one-line fixes. Code = any source, style, test or config file of the product (`.ts .tsx .js .jsx .mjs .cjs .css .scss .html .vue .svelte .py .sql .sh .go .rs .swift .kt` …).
2. **Claude writes no code**, by the edit tools or by the shell (`sed -i`, `perl -pi`, redirects). While the switch above says `no`, the hook asks the user before Claude edits a code file.
3. **Claude is the leader:** plans, splits the request into tasks by files, writes each brief, runs Codex, logs its threads, reviews the diff and Codex's UI evidence, runs the checks Codex can't, sends fixes back on the same thread, writes the docs, commits when the user asks, reports to the user.
4. **Codex checks its own UI:** for a visible change, Codex opens the page with its Playwright MCP (or Chrome DevTools MCP), at the repo's viewport, and reports what it saw with screenshots and console errors. Claude reviews that evidence and re-checks what matters before saying "done".
5. **One Chrome profile for both agents.** Pages behind the user's sign-ins (GitHub, staging, dashboards) are driven only in the user's own Chrome profile, the one Claude in Chrome uses. When **Claude** calls Codex (plugin or `codex exec`), Codex reaches that profile only through its `playwright-chrome` MCP (Playwright MCP `--extension` + the "Playwright Extension" installed in that profile): it works in its own tab group "Codex", never in the user's other tabs. The ChatGPT extension's bridge doesn't reach CLI runs (only Codex runs inside the ChatGPT app). If `playwright-chrome` can't connect, Codex says so and skips the step; Claude does it with Claude in Chrome. Codex never does a signed-in step in another profile or a fresh signed-out browser (its headless `playwright` MCP is for local and public pages). The brief names the page and exactly what Codex may do there.
6. **Claude keeps** what needs its own tools: Figma / Notion edits, deploys, artifacts, API calls that need the network (Codex's sandbox has none: `npm`, `npx`, `curl`, `gh` fail there). It names a capture in the brief for Codex to read.
7. **Only exception:** a Codex round with no visible progress for **5 minutes** is stopped; Claude writes that code itself and tells the user in one line. Busy or queued is **not** stuck: open another lane.
8. **Codex's report is never proof:** Claude reads the whole diff and runs the checks before saying "done".

## Codex's part (Codex: this section is for you)

When Claude Code calls you (plugin task or `codex exec`):
- write the code the brief asks for, change only the files it allows, run the checks it names, then stop;
- for a visible change, check it in the browser with the Playwright MCP: open the URL the brief gives, at its viewport, take screenshots of the states it lists, read the console; say the screenshot paths in the report. Don't start or stop the user's own dev server; use the port the brief names;
- shell commands that launch a browser (Playwright scripts, some test runners) or need the network (`npm`, `npx`, `curl`) fail in your sandbox: use the MCP instead, and name any check you couldn't run;
- a page behind the user's sign-in: only with the `playwright-chrome` MCP (the user's Chrome profile, your own tab group), and only what the brief allows on that page; if it can't connect, report the error and skip the step; never use a signed-out browser for it;
- no commit, no push, no release, no deploy;
- no docs (handoff notes, changelogs, decision logs, design notes) unless the brief names them;
- never call Claude back (no `claude -p`);
- report at the end: each file you changed, one line each; the checks and UI states you saw; anything you could not do and why.

When the user chats with you directly, work as usual, but leave commits, pushes and releases to the user's words.

## Claude's steps for each request

1. Read the repo's rules (`AGENTS.md`, `CLAUDE.md`, its handoff notes), the thread log (below) and `git status`.
2. Split into tasks by files. Tasks whose files don't overlap run as parallel lanes; one that touches a running lane's files waits for it or goes to that lane's thread.
3. Write each brief to a scratch file (template below) and start Codex in the background (plugin first, see Commands). **Log the thread** as soon as its id appears.
4. While Codex codes: review finished lanes, run checks, write docs. Look at a running lane about every 5 minutes, only to catch a stuck round.
5. Review checklist (below). Wrong → resume the same thread (plugin `--resume`, or `codex exec resume <thread>`) with file:line and what to do, until it passes.
6. Docs, then commit only when the user asks; release only on the user's explicit words.

## The brief

```
Goal: <one sentence, the user's words translated>
Context: <why; screenshot N if any; the repo rules and decisions that apply, quoted>
Files you may change: <exact paths>. Don't touch: <files another lane or session owns>.
Rules: <the repo's own conventions: components, styling, copy, where tests live>.
Done when: <checkable list: behaviour, states, what must not change>.
Check before you stop: <typecheck / lint commands that work in your sandbox>.
UI check (if visible): <URL on the dev server's port, viewport, states to screenshot, light/dark>.
Do not: commit, push, release, deploy, edit docs, call Claude.
Report: the files you changed, one line each; checks and screenshots; anything you could not do and why.
```

## Commands

Two bridges to the same local Codex (same install, login and `~/.codex/config.toml`). **Use the plugin first**; `codex exec` only where the plugin can't.

**1. The OpenAI plugin `codex@openai-codex`.** It talks to Codex's app server: no new CLI process per call, no shell quoting traps, background jobs with status and cancel.

| Need | Use |
| --- | --- |
| A code task (write) | `/codex:rescue --write [--background] [--effort high] <brief>` or the `codex:codex-rescue` agent; from the shell: `node "$CP" task --write --cwd "$R" --effort high --prompt-file "$S/<task>-brief.md" [--background]` |
| A read-only task (diagnose, research) | the same without `--write` |
| Follow-up on the repo's / lane's latest thread | `/codex:rescue --resume <what to fix>` (shell: `task --resume-last --cwd "$R" ...`) |
| Review of the uncommitted work or a branch | `/codex:review [--base <ref>] [--background]` (Codex's own `/review`) |
| Challenge a design or risk area | `/codex:adversarial-review [--base <ref>] <focus>` |
| Background jobs | `/codex:status`, `/codex:result [job]`, `/codex:cancel [job]` (`--cwd` for a lane) |

`CP` = the plugin's `scripts/codex-companion.mjs` (`~/.claude/plugins/cache/openai-codex/codex/<version>/scripts/codex-companion.mjs`). The thread id is printed as `Thread ready (<id>)`: log it. Never turn on the review gate (`/codex:setup --enable-review-gate`) unless the user asks: it loops and drains usage.

**2. `codex exec`, only for:** screenshots (`-i`), resuming a **specific** older thread (the plugin only resumes the latest), or when the plugin fails.

```bash
S=<scratchpad>; R=<repo or lane worktree>
codex exec -C "$R" -s workspace-write -c model_reasoning_effort=high --json -o "$S/<task>.md" -i a.png -i b.png - < "$S/<task>-brief.md" > "$S/<task>.jsonl"
codex exec resume <thread-id> -o "$S/<task>-2.md" "<what is wrong, file:line, what to do>" < /dev/null
```

- `-i` takes several values and eats a prompt written after it: pass the brief on stdin. With the prompt as an argument, close stdin (`< /dev/null`), else `codex exec` waits for more input.
- The thread id is `thread_id` of the `thread.started` line in the `--json` stream.
- In `codex exec`, an MCP tool that needs approval is cancelled (no one to approve): the tools Codex uses unattended must be `approval_mode = "approve"` in `~/.codex/config.toml` (setup).
- Effort: `high` for new screens, shared components, logic, money flows; `low` for quick fixes; else the config default.
- Model: leave unset (the config default) unless the user names one.

## Quick fixes

A small correction (spacing, a variant, copy, a few lines) still goes to Codex, fast, in the background, one-line brief, low effort: `/codex:rescue --resume --write --effort low <file>:<line> — <what to change>. Run the typecheck and lint on the file. No docs, no commit.` when that screen's thread is the latest; otherwise `codex exec resume <thread-id> -c model_reasoning_effort=low ...`, or a fresh task if the screen has no thread. Claude's check: the diff, typecheck, lint on the file, Codex's screenshot if visual; full tests before a commit.

## Parallel lanes

1. One git worktree per lane, off the branch you work on, in the scratchpad: `git -C "$REPO" worktree add --detach "$L" <base>`.
2. Dependencies by copy-on-write clone (`cp -cR "$REPO/node_modules" "$L/node_modules"`); env files copied in for the checks, removed after. Uncommitted work the task builds on: `git diff -- <files> | git -C "$L" apply`.
3. Run a lane's task with the plugin's `--cwd "$L"` (status / result / cancel take `--cwd` too); `--resume-last` there resumes that lane's own thread.
4. Check each lane in its worktree, its dev server on its own port (never the user's running server); give that port to Codex for its UI check.
5. Bring a lane back as a patch of exactly its files: `git -C "$L" diff -- <files> | git -C "$REPO" apply --3way`. On a conflict, resume the lane's thread; never hand-merge silently. Re-run the checks in the main tree.
6. Remove the worktree once it is in. At most **4 lanes** at once; the rest wait as `queued` in the thread log.

## Thread log (so a summary never loses a thread)

- The repo has a handoff file with a tasks table (e.g. `docs/HANDOFF.md`): one row per task there (task, files, Codex thread id, status).
- Otherwise: `~/.claude/codex-threads/<repo folder name>.md`, one line per task: `YYYY-MM-DD HH:mm | task | files | thread id | status (coding / checking / done / queued)`. Outside the repo, never committed.
- Read the log at the start of a turn; update it when a lane starts, gets a fix, or finishes.

## Review checklist (before telling the user anything)

1. Every changed file is one the brief allowed; the whole diff read.
2. The repo's rules followed (components, styling, copy, layering, links).
3. Checks pass (typecheck, lint, tests: Claude runs what Codex's sandbox can't, such as unit tests that need a browser or temp files).
4. UI: Codex's screenshots cover the states the brief listed; Claude re-checks the ones that matter (the repo's viewport; light and dark where it matters).
5. Report in the user's language: what changed, what was checked, what is left.

## Rule history

- 2026-12-11: signed-in pages only in the user's Chrome profile that Claude in Chrome uses; Codex reaches it with the `playwright-chrome` MCP (Playwright Extension, own tab group); network calls stay with Claude.
- 2026-12-11: Codex checks its own UI with the Playwright MCP and reports screenshots; Claude reviews them.
- 2026-12-11: bridge = OpenAI plugin `codex@openai-codex` first, `codex exec` for screenshots / a specific old thread.
- 2026-12-11: Codex writes 100% of the code; this file locked as the only place of the rule (`~/.codex/AGENTS.md` symlinked here; hook asks before Claude edits code, driven by the "Claude writes code" switch; thread log).
- Earlier: 50 / 50 split and "Claude 100%" (replaced); Codex stuck 5 minutes → Claude takes over (kept).
