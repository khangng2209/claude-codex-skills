---
name: plan-review
description: "Fail-closed review of a work plan before any code is written: two reviewers of the other agent at the fast and standard tiers check completeness, alignment with the repo rules and risk; a reasoning-tier juror settles disagreements; quorum and juror failures block; 3 rounds at most; a JSON verdict. Use when a request has 3+ tasks, touches a risk marker, adds a page or flow, or the user asks to review the plan."
---

# Plan review panel

**When:** a request with 3 or more tasks, any risk marker (`$review-gate`), a new page or flow, or the user asks. Skip for quick fixes.

## Steps

1. **Write the plan** to `$S/plan-<request>.md`: the request in the user's words, the task board, every brief in full. Never trimmed: a reviewer that sees a summary flags false gaps.
2. **Two reviewers, same prompt** ([references/plan-reviewer.md](references/plan-reviewer.md)), read-only, in parallel: tier `fast` and tier `standard` of the **other** agent (Claude leads → Codex reviews; Codex leads → Claude reviews; Claude leads Claude → Claude subagents). Models and commands: `$agent-bridge`. The repo's standing rules go in as `[REPO_RULES]`.
   - Codex: `codex exec --skip-git-repo-check -s read-only -m <model> -c model_reasoning_effort=<effort> -o "$S/plan-review-<tier>.md" - < prompt.md`
   - Claude: the Agent tool with `model: <tier>`, or `claude -p --model <tier> --permission-mode plan`
3. **Compare.** A finding in both reports at the same severity is accepted. At different severities, or in only one report: **contested**.
4. **Juror**, only if something is contested: tier `reasoning`, prompt [references/juror.md](references/juror.md). Its rulings are final; `DROP` removes a finding.
5. **Fail-closed:**
   - a reviewer with no `FINDINGS:` line did not answer; one answered = carry on with a WARNING "partial panel"; none = **halt** and tell the user;
   - the juror fails or has no `RULINGS:` line = every contested finding becomes a BLOCKER;
   - an empty panel never reads as CLEAN.
6. **Gate:** any BLOCKER → fix the plan and run the panel again; WARNINGS → fix them or accept them in the report; CLEAN → dispatch. **3 rounds at most**, then the user decides (go on with the issues noted, or stop).
7. **Verdict** at the end of the plan file, for the next turn and the report:
   `{"verdict": "CLEAN|WARNINGS|BLOCKED|HALTED", "blockers": [], "warnings": [], "round": 1}`

`--fast` (the user asks for a quicker review): the `fast` reviewer only, no juror; refused when the plan touches a risk marker.
