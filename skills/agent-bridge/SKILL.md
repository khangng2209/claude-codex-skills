---
name: agent-bridge
description: "How the leader calls the coder or worker for each pairing of the roles switch: Claude → Codex (the OpenAI plugin codex@openai-codex first, codex exec for screenshots or an older thread), Codex → Claude (claude -p), Claude → Claude subagents. Also model tiers per agent (models.json: fast / standard / reasoning), effort, thread ids, follow-ups, quick fixes, background status and the known codex exec traps. Use whenever a task is dispatched, resumed, checked on or cancelled."
---

# Call the other agent

## Pick the row of the roles switch (`$claude-lead`)

| Leader → coder | Task | Follow-up | Review |
| --- | --- | --- | --- |
| claude → codex | the plugin, else `codex exec` (below) | `--resume` / `codex exec resume` | `/codex:review` |
| codex → claude | `claude -p --model <tier> --permission-mode acceptEdits --output-format json "<brief>"` in the repo or lane (runs outside Codex's sandbox: the user approves it) | `claude -p --resume <session_id> "<fix>"` (`session_id` from the JSON) | `claude -p --model <tier> --permission-mode plan "<review brief>"` |
| claude → claude | the Agent tool, `model: <tier>`, the brief as prompt; a lane: `isolation: "worktree"` | SendMessage to the same agent | a fresh subagent with the diff (not the coder) |

## Model tiers

Steps name a **tier**, never a model. The models per agent live only in [models.json](models.json): change a model there.

| Tier | Used for | Effort |
| --- | --- | --- |
| `fast` | quick fixes; the first plan reviewer | `low` |
| `standard` | normal tasks; the second plan reviewer; code review | config default |
| `reasoning` | high-risk tasks; the plan-review juror (never lower) | `high` |

Read a tier: `jq -r '.codex.standard' <this skill>/models.json`. The user naming a model wins.

## Codex as the coder or worker

Two bridges to the same local Codex (same install, login and `~/.codex/config.toml`). **Plugin first**; `codex exec` only where the plugin can't.

**1. The OpenAI plugin `codex@openai-codex`** (app server: no new process per call, no quoting traps, background jobs with status and cancel).

| Need | Use |
| --- | --- |
| A task that writes | `/codex:rescue --write [--background] [--effort high] <brief>` or the `codex:codex-rescue` agent; shell: `node "$CP" task --write --cwd "$R" --model <model> --effort <effort> --prompt-file "$S/<task>-brief.md" [--background]` |
| Read-only (diagnose, research) | the same without `--write` |
| Follow-up on the repo's / lane's latest thread | `/codex:rescue --resume <what to fix>` (shell: `task --resume-last --cwd "$R" ...`) |
| Review of uncommitted work or a branch | `/codex:review [--base <ref>] [--background]` |
| Challenge a design or risk area | `/codex:adversarial-review [--base <ref>] <focus>` |
| Background jobs | `/codex:status`, `/codex:result [job]`, `/codex:cancel [job]` (`--cwd` for a lane) |

`CP` = `~/.claude/plugins/cache/openai-codex/codex/<version>/scripts/codex-companion.mjs`. The thread id is printed as `Thread ready (<id>)`; log it on the task board at once. The plugin's review gate is the user's choice (it reviews on every stop and uses Codex quota); the leader doesn't turn it on or off.

**2. `codex exec`, only for** screenshots (`-i`), resuming a **specific** older thread, or when the plugin fails.

```bash
codex exec -C "$R" -s workspace-write -m <model> -c model_reasoning_effort=<effort> --json -o "$S/<task>.md" -i a.png - < "$S/<task>-brief.md" > "$S/<task>.jsonl"
codex exec resume <thread-id> -o "$S/<task>-2.md" "<what is wrong, file:line, what to do>" < /dev/null
```

- `-i` eats a prompt written after it: brief on stdin. With the prompt as an argument, close stdin (`< /dev/null`) or `codex exec` waits for input.
- `-o` needs a plain absolute path (no `..`, no symlink).
- The thread id is `thread_id` of the `thread.started` line in the `--json` stream.
- `codex exec` can't ask for approvals, so it cancels an MCP tool that needs one. Only the user pre-approves tools (`$claude-codex-setup`); until then, the leader does those steps itself.
- Codex's sandbox has no network and can't launch a browser from the shell: network steps stay with Claude; browsers go through MCP (`$codex-browser`).

## Quick fixes

Resume the thread that built that screen, low effort, in the background, with the one-line brief from `$task-brief`: `/codex:rescue --resume --write --effort low <brief>` (or `codex exec resume <thread-id> -c model_reasoning_effort=low ...` when it isn't the latest thread). The leader's check: the diff, typecheck, lint on the file, the coder's screenshot if visual; full checks before a commit.

## Never

- The coder never calls the leader back, and never starts other agents.
- No polling loops: background jobs notify when they end.
