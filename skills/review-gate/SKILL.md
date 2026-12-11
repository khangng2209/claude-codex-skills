---
name: review-gate
description: "Fail-closed review of the coder's or worker's result before anything is called done: risk markers that raise effort and checks, the review checklist, a second model on risky or large diffs, BLOCKER / WARNING / OBS severities, missing evidence as a blocker, and the fix loop capped at 3 rounds before the user decides. Use when a task comes back, when planning (to mark risk), and before reporting."
---

# Review gate

## Risk markers

A task is **high risk** when it touches any of: sign-in or permissions, secrets, payments or billing, data migrations or deletion, production infrastructure or releases, anything the repo's rules mark as safety-critical.

High risk means: tier `reasoning` and effort `high` (`$agent-bridge`), no quick-fix path, full checks (not only the changed file), an adversarial review by the other agent on top of the normal review, and the user sees the plan before dispatch if the repo's rules ask for it.

## Checklist

1. Every changed file is one the brief allowed; the whole diff read.
2. The repo's rules followed (components, styling, copy, layering, links).
3. Checks run and pass; the leader runs what the coder's sandbox can't (browser tests, temp-file tests, anything needing the network).
4. UI: the coder's screenshots cover every state the brief listed; the leader re-checks the ones that matter (`$codex-browser`).
5. Worker outputs: every file opened, played or read against the brief (`$worker-tasks`).
6. The report has every section the brief asked for.

**Second model:** for a high-risk task, or a diff over ~300 lines, also run the other agent's review (`/codex:review --background`, or the `diff-reviewer` subagent when Codex coded) and compare. UI, kit and taste checks can go to helpers (`$leader-subagents`).

## Severity and verdict

**BLOCKER** (can't ship: wrong behaviour, broken rule, failing check, missing evidence), **WARNING** (likely rework), **OBS** (a note).

- **Fail-closed:** a missing report section, a check that didn't run, or a screenshot that isn't there is a BLOCKER, never "probably fine". Nothing is called CLEAN on partial evidence.
- **Reviewers disagree:** the leader decides with evidence (re-run the check, open the page, read the code); if it stays unclear on a high-risk task, run `/codex:adversarial-review` on that point and take the stricter result.
- **Verdict:** BLOCKED (any blocker) → fix loop; WARNINGS → fix them or list them in the report as accepted; CLEAN → integrate.

## Fix loop

- Each round: resume the same thread with file:line, what is wrong, what to do; count it on the task board.
- **Cap: 3 rounds per task.** After the third, stop sending fixes and tell the user in a few lines: what still fails, what was tried, and the options (take over the remaining part, change the approach, or accept with the issue noted).
- An override the user accepts is written in the report and in the repo's handoff notes.
- The coder's report is never proof on its own.
