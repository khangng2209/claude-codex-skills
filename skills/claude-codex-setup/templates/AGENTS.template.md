# AGENTS.md

Shared instructions for every coding agent in this repo (Claude Code, Codex, others). Claude Code reads this through `CLAUDE.md`.

Before you change anything, read:

1. **`docs/HANDOFF.md`** for the current state, what is in progress and what waits on the owner.
2. **`docs/DECISIONS.md`** for rules already settled. Don't reopen them.

When you settle something new with the owner, write it into `docs/DECISIONS.md` in the same turn. When you stop, update `docs/HANDOFF.md`: another agent picks up from there.

## Two hubs: Claude Code and Codex

The owner may talk to both agents, sometimes at once. The repo files are the shared memory.

- **Start of every turn:** re-read `docs/HANDOFF.md` and run `git status`; the other agent may have changed things.
- **Claim before big edits:** add a line under "In progress" in `docs/HANDOFF.md` (agent, task, files). Don't edit files the other agent has claimed. Remove the line when done.
- **Settled = written:** a rule or correction from the owner goes into `docs/DECISIONS.md` in the same turn.
- **No ping-pong:** an agent called by the other one does the job and returns. It never calls back and never commits.

## Leader and coder

Who leads, who codes and how a request runs live only in skills `claude-lead` (the rule and the roles switch; Codex reads it as `~/.codex/AGENTS.md`) and `orchestration` (the procedure). Never restate them here. This repo adds: tasks and coder thread ids go in `docs/HANDOFF.md` › Tasks.

## This repo

<!-- Filled from the repo when this file was created; correct it as the owner settles things. -->
- What it is: {{WHAT}}
- Run: {{RUN}}
- Checks before you say "done": {{CHECKS}}
- Helpers: <!-- this repo's own subagents in .claude/agents and the phase each serves, e.g. "kit-reviewer: review"; none yet -->

## Guardrails

- No commit or push unless the owner asks.
- Secrets (keys, tokens, `.env*`) are never printed or committed.
- Stage only the files of the task; leave other people's work in progress alone.
