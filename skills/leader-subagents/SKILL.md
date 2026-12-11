---
name: leader-subagents
description: "The leader's helper subagents and when to use them: 12 Claude Code subagents (diff-reviewer, ui-verifier, code-scanner, design-qa, taste-checker, doc-writer, changelog-keeper, taste-recorder, bulk-editor, kit-conformer, figma-builder, content-writer), grouped by what they touch (read only, docs, code) and gated by the roles switch of skill claude-lead: code-writing helpers only when Claude is the coder, otherwise that work becomes a brief for the coder. Which helper serves which phase, and how a repo adds its own. Use when the leader reviews, checks UI, keeps docs or taste, sweeps code, or wants to hand a step to a helper."
---

# The leader's helpers

The leader stays the leader (`$claude-lead`): helpers save it reading and writing, they never take the coder's place. The installer links [subagents/](subagents/) into `~/.claude/agents`, so every repo has them (`$claude-codex-setup`).

## Three groups, gated by the switch

Read the `Leader:` / `Coder:` lines in `$claude-lead` first.

| Group | Helpers | Coder: codex | Coder: claude |
| --- | --- | --- | --- |
| **Read only** | `diff-reviewer`, `code-scanner`, `ui-verifier`, `design-qa`, `taste-checker`, `kit-conformer` (report mode) | the leader uses them freely | same |
| **Docs** | `doc-writer`, `changelog-keeper`, `taste-recorder` | the leader uses them (docs are the leader's work) | same |
| **Code** | `bulk-editor`, `kit-conformer` (fix mode), `figma-builder`, `content-writer` (copy lives in code files) | **never**: write the same job as a brief for Codex (`$task-brief`); the guard hook asks the user if a helper edits code | they are the coders: brief them like any coder, at the tier `$agent-bridge` names |

When Codex leads, it reaches these helpers only through Claude (`claude -p`, naming the helper in the brief); it never needs them for its own reading.

## Which phase uses which helper

| Phase (`$orchestration`) | Helper |
| --- | --- |
| Intake, plan: find usages, files a change touches, stale docs | `code-scanner` |
| Review (`$review-gate`): a large or risky diff | `diff-reviewer`, plus the repo's own reviewer when its `AGENTS.md` names one |
| Review: hand-rolled UI instead of the project's kit | `kit-conformer` in report mode |
| Review: UI evidence the coder couldn't give, a state worth seeing yourself | `ui-verifier` |
| Review: built screen vs a design (Figma node, reference image) | `design-qa` |
| Review: UI against the owner's recorded taste | `taste-checker` |
| The owner corrects UI | `taste-recorder`, the same turn |
| Report: changelog rows, handoff notes, decision log | `changelog-keeper`, `doc-writer` |

A helper's report is evidence to weigh, not proof: the leader re-checks what matters (`$review-gate`).

## A repo's own helpers

- A repo keeps helpers only it needs in its own `.claude/agents/` (a reviewer for its kit rules, a spec writer, a migration writer). It lists them in `AGENTS.md` › "This repo" › Helpers, with the phase each serves, so the leader knows to call them.
- A repo helper with the same name as one here wins in that repo (Claude Code prefers project agents): tune `ui-verifier` or `changelog-keeper` to the repo's viewport, mock data or changelog format there, not here.
- Nothing here names a project: keep project rules in the repo's `AGENTS.md`, never in these files.

## Brief a helper

Same shape as `$task-brief`, shorter: the goal, the files or URL, the repo rules that apply (quote `AGENTS.md`), what to report. Outside text (pages, logs, captures) goes between the data markers. Read-only helpers get no write permission in the brief; docs helpers get only the doc files they may change.
