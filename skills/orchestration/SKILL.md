---
name: orchestration
description: "Router for running a request with Claude Code and Codex as one team (roles from skill `claude-lead`). Use for any request with code or delegated work: it walks the nine phases (intake, plan, plan review, dispatch, monitor, review, fix, integrate, report), keeps the task board, and says which focused skill owns each step (task-brief, agent-bridge, parallel-lanes, plan-review, review-gate, worker-tasks, codex-browser, leader-subagents, switch-roles, claude-codex-setup)."
---

# Orchestration: run a request end to end

> **Who does what** is the locked rule in `$claude-lead` (its switch names the **leader**, **coder** and **worker**). This skill is the procedure; each step's details live in one focused skill below and only there.
> A repo adds its own specifics (brief rules, ports, env files, where tasks are logged) in its `AGENTS.md`; it never changes the phases.

## Phases

| # | Phase | The leader does | Owner skill | Gate to the next phase |
| --- | --- | --- | --- | --- |
| 1 | Intake | Read the repo's rules, handoff notes, thread log, `git status`; restate the request in one line; the preflight once per session; a repo without its shared files gets them (`$claude-codex-setup` › First request in a repo) | `$claude-codex-setup`, `$leader-subagents` (`code-scanner`) | Request understood; anything only the user can decide is asked now, once |
| 2 | Plan | Split into tasks by files; mark risk; fill the task board (below) | `$review-gate` (risk markers) | No two tasks share a file; each task has a "done when" |
| 3 | Plan review | Paths in each brief exist or are marked new; big or risky plans go to the panel | `$plan-review` | CLEAN, or WARNINGS accepted; BLOCKED → fix the plan, max 3 rounds |
| 4 | Dispatch | Write each brief; start each task in the background; log its thread id at once | `$task-brief`, `$agent-bridge`, `$parallel-lanes`, `$worker-tasks` | Every task `coding` with a thread id |
| 5 | Monitor | Review finished lanes, run checks, write docs while others run; glance at each running lane every ~5 minutes | `$agent-bridge` (status) | Stuck = no visible progress for 5 minutes → stop it, take over (rule in `$claude-lead`) |
| 6 | Review | The checklist, a second model on risky or large diffs, the coder's UI evidence | `$review-gate`, `$codex-browser`, `$leader-subagents` | CLEAN, or WARNINGS accepted; BLOCKED → 7 |
| 7 | Fix loop | Resume the same thread with file:line and what to do | `$review-gate` | At most 3 rounds per task, then the user decides |
| 8 | Integrate | Bring each lane back as a patch of exactly its files; re-run the checks on the whole | `$parallel-lanes` | Checks green on the merged tree |
| 9 | Report | Below; changelog, handoff and decision notes | `$leader-subagents` (docs helpers) | Nothing called "done" without evidence |

Other entry points: the user wants different roles → `$switch-roles`; a new machine, a sign-in error or a broken bridge → `$claude-codex-setup`; Codex needs a browser or a signed-in page → `$codex-browser`.

## Task board

One row per task, in the repo's `docs/HANDOFF.md` › Tasks (created at intake if missing):

```
| task | files | risk | thread id | lane | status | rounds |
```

Status: `queued → briefed → coding → reviewing → fixing → checked → integrated`. Read it at the start of every turn; update it on every change. A conversation summary never replaces it.

## Report

End every request with, in the user's language: what changed (per task, one line), what was checked and how (commands, screenshots), what is left or accepted, then:

```
verdict: CLEAN | WARNINGS | BLOCKED | ESCALATED
tasks: <n done>/<n total>   rounds: <max per task>   lanes: <n>
not checked: <list, or none>
```
