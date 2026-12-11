# One-time setup on a machine

**You don't do these by hand:** after `npx skills add`, Claude runs the bundled installer ([../scripts/install.sh](../scripts/install.sh)) on first use (skill › First use on a machine), or run `curl -fsSL https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/install.sh | bash`. It does steps 1–6 (and 7 with `--with-chrome`); the steps below say what it does.

Needs: Claude Code, Node.js 18.18+, the Codex CLI (`npm install -g @openai/codex@latest`, then `codex login`).

## 1. Install the skill

```bash
npx skills add khangng2209/claude-codex-skills --skill claude-lead --skill orchestration -g -a claude-code
```

To edit the rule later in one place, keep a clone of this repo and link it instead:

```bash
ln -sfn "<clone>/skills/claude-lead" ~/.claude/skills/claude-lead
ln -sfn "<clone>/skills/orchestration" ~/.claude/skills/orchestration
```

## 2. Codex reads the same file

```bash
[ -e ~/.codex/AGENTS.md ] && [ ! -L ~/.codex/AGENTS.md ] && mv ~/.codex/AGENTS.md ~/.codex/AGENTS.md.bak-"$(date +%Y%m%d-%H%M%S)"
ln -sfn ~/.claude/skills/claude-lead/SKILL.md ~/.codex/AGENTS.md
```

An existing `~/.codex/AGENTS.md` (your own global Codex rules) is moved to a dated backup first, never overwritten; the installer does the same. Move anything you still want from it into a repo's `AGENTS.md`.

## 3. Point Claude Code at the skill

`~/.claude/CLAUDE.md`:

```markdown
- **Who writes code, and how Claude and Codex work together:** only in skills `claude-lead` (the rule, LOCKED) and `orchestration` (the procedure). Load both before any code work.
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

The hook reads the `Leader:` / `Coder:` lines of `SKILL.md`: it asks before Claude edits a code file when Claude leads (on the main thread only when Claude subagents code), and stays quiet when Claude is the coder.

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

A Codex run started from the CLI (the plugin, `codex exec`) doesn't get the ChatGPT extension's bridge ("browser access host unavailable"); that one only serves Codex inside the ChatGPT app. For Claude-led work, use the Playwright MCP's extension mode:

1. In the Chrome profile Claude in Chrome uses, install the **Playwright Extension** from the Chrome Web Store.
2. `~/.codex/config.toml` (profile folder name from `chrome://version` › Profile Path, e.g. `Default`):

   ```toml
   [mcp_servers.playwright-chrome]
   command = "npx"
   args = ["-y", "@playwright/mcp@latest", "--extension", "--profile-dir-name", "Default", "--session-name", "Codex"]
   startup_timeout_sec = 60
   ```

   Approve its tools as in step 6 (`[mcp_servers.playwright-chrome.tools.<tool>]`).
3. The first run opens a Connect page in Chrome: click **Allow** within 30 s. The extension then shows a token; put it in the config so later runs connect without a click:

   ```toml
   [mcp_servers.playwright-chrome.env]
   PLAYWRIGHT_MCP_EXTENSION_TOKEN = "<token from the extension>"
   ```

   The token opens your signed-in browser to whoever has it: keep it only in this file, never in a repo or a chat.

Codex works in its own tab group ("Codex"), not in your other tabs.

## 8. Switching roles

Ask the agent to change roles ("đổi vai", "cho Codex làm phim", "change roles"): it asks a short questionnaire (who leads, who codes, who does the non-code work, network for Codex) and writes the `Leader:` / `Coder:` / `Worker:` lines in the skill itself. Nothing else changes: the hook and both agents read them.

- **Codex leads, Claude codes:** Codex calls `claude -p`, which needs the network and writes to `~/.claude`, so it runs outside Codex's sandbox and the user approves each call. Check first that `claude -p "Reply OK"` works in a terminal (a Claude subscription that is past due or signed out fails here even when the desktop app works).
- **Claude leads, Claude codes:** no extra setup; the coders are Claude subagents at the tier `models.json` names.
- Models per tier: `skills/orchestration/models.json` (Codex ids are in `~/.codex/models_cache.json`).

When something fails, or before the first led request on a machine: [troubleshooting.md](troubleshooting.md) (preflight, sign-in without the terminal, known errors).

## Check

- `codex exec --skip-git-repo-check -s read-only "From your global instructions only: who writes the code?" < /dev/null` → "Codex writes 100% of the code."
- Ask Claude to edit a `.ts` file: the hook asks you first.
