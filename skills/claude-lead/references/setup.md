# One-time setup on a machine

Needs: Claude Code, Node.js 18.18+, the Codex CLI (`npm install -g @openai/codex@latest`, then `codex login`).

## 1. Install the skill

```bash
npx skills add khangng2209/claude-codex-skills --skill claude-lead -g -a claude-code
```

To edit the rule later in one place, keep a clone of this repo and link it instead:

```bash
ln -sfn "<clone>/skills/claude-lead" ~/.claude/skills/claude-lead
```

## 2. Codex reads the same file

```bash
ln -sfn ~/.claude/skills/claude-lead/SKILL.md ~/.codex/AGENTS.md
```

(If `~/.codex/AGENTS.md` already has your own global rules, move them into a repo's `AGENTS.md` first: the symlink replaces it.)

## 3. Point Claude Code at the skill

`~/.claude/CLAUDE.md`:

```markdown
- **Who writes code, and how Claude and Codex work together:** only in skill `claude-lead` (LOCKED). Load it before any code work.
- **One place per rule:** a working rule lives in one file; edit it there, everything else only points to it.
```

## 4. The OpenAI plugin (the bridge)

In Claude Code:

```bash
claude plugin marketplace add openai/codex-plugin-cc
claude plugin install codex@openai-codex --scope user
```

Then `/reload-plugins` and `/codex:setup` (it should say `Status: ready`). Leave the review gate off.

## 5. The hook that guards the rule

```bash
mkdir -p ~/.claude/hooks
ln -sfn ~/.claude/skills/claude-lead/scripts/codex-writes-code.py ~/.claude/hooks/codex-writes-code.py
chmod +x ~/.claude/skills/claude-lead/scripts/codex-writes-code.py
```

`~/.claude/settings.json`:

```json
{
  "permissions": {
    "allow": ["Bash(codex exec:*)", "Bash(node *codex-companion.mjs *)"]
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash",
        "hooks": [{ "type": "command", "command": "~/.claude/hooks/codex-writes-code.py", "timeout": 10 }]
      }
    ]
  }
}
```

The hook reads the `Claude writes code: yes|no` line of `SKILL.md`; it asks before Claude edits a code file only while it says `no`.

## 6. Codex's browser for UI checks (Playwright MCP)

Codex's sandbox can't launch a browser from the shell; an MCP server runs outside it. `~/.codex/config.toml`:

```toml
[mcp_servers.playwright]
command = "npx"
args = ["-y", "@playwright/mcp@latest", "--browser", "chrome", "--headless", "--viewport-size", "1440,900", "--user-data-dir", "~/.codex/playwright-profile", "--output-dir", "~/.codex/playwright-output"]
startup_timeout_sec = 60
```

A kept profile (no `--isolated`) keeps the HTTP cache between runs. Use absolute paths if your Codex version doesn't expand `~`.

`codex exec` can't ask anyone to approve a tool, so approve the ones Codex uses unattended (one block per tool):

```toml
[mcp_servers.playwright.tools.browser_navigate]
approval_mode = "approve"
```

Tools to approve: `browser_navigate browser_navigate_back browser_snapshot browser_take_screenshot browser_click browser_type browser_hover browser_press_key browser_select_option browser_fill_form browser_drag browser_evaluate browser_wait_for browser_resize browser_console_messages browser_network_requests browser_network_request browser_handle_dialog browser_emulate_media browser_find browser_tabs browser_close`. Leave `browser_file_upload`, `browser_drop` and `browser_run_code_unsafe` unapproved.

## 7. Codex in the user's Chrome (signed-in pages)

Install the ChatGPT Chrome extension in **the same Chrome profile** as Claude in Chrome and sign in there. It serves Codex runs started **inside the ChatGPT desktop app**: the app hands Codex the extension's bridge (`BROWSER_USE_ACCESS_*`). A Codex run started from the CLI (the plugin, `codex exec`) doesn't get it and reports "browser access host unavailable", so in Claude-led work Claude does the signed-in steps with Claude in Chrome.

## Check

- `codex exec --skip-git-repo-check -s read-only "From your global instructions only: who writes the code?" < /dev/null` → "Codex writes 100% of the code."
- Ask Claude to edit a `.ts` file: the hook asks you first.
