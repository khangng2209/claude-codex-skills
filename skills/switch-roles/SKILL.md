---
name: switch-roles
description: "Change who leads, who codes and who does the non-code work (Claude or Codex) with a four-question questionnaire, then write the answer into the Leader / Coder / Worker lines of skill claude-lead, log it in its Rule history and re-run the preflight. Use when the user asks to change roles (\"đổi vai\", \"cho Codex làm…\", \"Codex leads\", \"Claude codes\") or when the switch lines are missing."
---

# Switch roles

The switch lives only in `$claude-lead` › "Roles (the switch)". The user never edits it by hand: the leader asks, then writes it. Asked once per change, never on every request.

## The questionnaire

Claude asks it with its question tool (one card, up to four questions); Codex asks the same in chat. Recommended answer first:

1. **Who leads?** (plans, reviews, talks to you) Claude (Recommended) / Codex
2. **Who writes the code?** Codex (Recommended) / Claude
3. **Who does the non-code work?** (images, storyboards, research, downloads, renders) Codex (Recommended) / Claude
4. **Codex needs the network for downloads and data?** No, Claude fetches (Recommended) / Yes, turn on network in Codex's sandbox (the user switches it: `sandbox_workspace_write.network_access = true` in `~/.codex/config.toml`)

## Then

1. Write the three lines in `$claude-lead` exactly as `Leader: claude|codex`, `Coder: claude|codex`, `Worker: claude|codex`, and add a dated line to its "Rule history".
2. Run the preflight for the agents now in use (`$claude-codex-setup`).
3. Tell the user the new roles in one line and only what they must do themselves:
   - Codex leads, Claude codes: each `claude -p` call needs their approval in Codex, unless they add a Codex allow rule themselves (`$claude-codex-setup` › rules an agent never adds).
   - Claude codes or works: no setup; Claude subagents at the tier `$agent-bridge` names.
   - Network for Codex: they change the config line themselves.
