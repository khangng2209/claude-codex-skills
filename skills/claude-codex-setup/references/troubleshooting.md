# Preflight and fixes: sign-in, approvals, browsers

Read at the start of a led request (skill `orchestration` › Intake runs the preflight) and whenever a call to the other agent fails. Each fix says what the **agent** does and what only the **user** does.

## Preflight (once per session, before the first dispatch)

| Check | Command | Pass |
| --- | --- | --- |
| Codex signed in | `codex login status` | `Logged in …` |
| Codex answers | `codex exec --skip-git-repo-check -s read-only -c model_reasoning_effort=low -o "$S/ping.md" "Reply OK" < /dev/null` | `OK` in the file |
| Claude CLI signed in, same account as the app | `claude auth status` (compare `email` with the account the app uses; never print it to a third party) | `loggedIn: true`, same account |
| Claude CLI answers (only when Claude is the coder or a reviewer through `claude -p`) | `claude -p --model haiku "Reply OK"` | `OK` |
| Codex reaches the user's Chrome (only when a signed-in page is in the plan) | a read-only `playwright-chrome` task: open the page, report the signed-in user | the user's account |

The same checks, and more (links, hook, roles, plugin, Codex config, risky Codex rules), run in one read-only command: `bash ~/.claude/skills/claude-codex-setup/scripts/install.sh --doctor`.

A failed check is fixed **before** dispatch, with the table below. Never dispatch into a broken bridge and call the empty result "clean".

## Sign-in without the terminal (for users who don't use one)

The user only picks an account and clicks **Authorize** in the browser; the agent does the rest:

1. Say in one line what is wrong and which account to pick (the one the app uses), e.g. "Claude in the terminal is signed in to another account; I'll open the sign-in page, choose X and click Authorize".
2. Switching accounts signs the old one out: get the user's yes first.
3. Run the sign-in where the user can see it:
   - Claude desktop app: its Terminal panel (`run_in_terminal`), so the user watches it and the browser opens by itself;
   - Codex app: its terminal;
   - otherwise ask the user to open Terminal and run the command shown (the agent doesn't script other apps to do it).
4. Commands: Claude `claude auth logout`, then `claude auth login --email <the app's account>` (pre-fills the account); Codex `codex login` (ChatGPT sign-in in the browser).
5. The browser opens in the user's default Chrome profile, which may be signed in to a different account: tell the user to switch accounts on that page if it shows the wrong one.
6. Re-run the preflight row; report pass or the exact error.

The agent never types a password, a one-time code or a token, and never reads one back. Files that hold one (`~/.codex/config.toml` once it has the Chrome token, `~/.codex/auth.json`, Claude's credentials) are never opened or edited by an agent: the installer and `--doctor` only parse them and report a line number; the user makes any change by hand.

## Known failures

| Symptom | Cause | Agent does | User does |
| --- | --- | --- | --- |
| `claude -p`: "can't use your Claude subscription … payment is past due" while the app works | the CLI is signed in to another account (its own sign-in, separate from the app), or that account's billing is due | `claude auth status`: compare the account with the app's; open the sign-in (above) or the billing page `https://claude.ai/settings/billing` with `open <url>` | picks the right account and authorizes, or pays |
| `claude -p`: not logged in / login expired | no CLI sign-in | sign-in flow (above) | authorizes |
| `codex`: not logged in / 401 | Codex signed out | `codex login` in a visible terminal | authorizes with ChatGPT |
| Codex leader: `claude -p` fails with "approval request failed" | `codex exec` runs with no one to approve; `claude` needs the network and `~/.claude`, outside Codex's sandbox | run the Codex leader in the Codex app / TUI, where the user approves each call | to skip the prompt, adds the rule file below **themselves** |
| `codex exec` hangs, "Reading additional input from stdin" | prompt passed as an argument, stdin left open | add `< /dev/null` | — |
| `codex exec -o`: "no-follow filesystem operations require a normalized path" | the output path has `..` or a symlink | pass a plain absolute path | — |
| Codex MCP tool "cancelled", "interactive approval is unavailable in exec mode" | the tool needs approval | tell the user; the leader does that step itself, or the user approves the tools (setup step 6, `install.sh --approve-browser-tools`) | approves them, if they want unattended UI checks |
| Codex: `ENOTFOUND` on npm / npx / curl / gh | Codex's sandbox has no network | the leader (Claude) does network steps | — |
| Codex can't launch Chromium (`bootstrap_check_in … Permission denied`) | sandbox | use the Playwright MCP, not a Playwright script | — |
| `playwright-chrome`: "Playwright Extension not found in … /Default" | extension missing in that profile, or the wrong profile folder | check `--profile-dir-name` against `chrome://version` › Profile Path | installs the Playwright Extension in that profile |
| `playwright-chrome`: "did not connect within 30s" | no token, nobody clicked Allow | ask the user to click **Allow** when the connect page opens | copies the token from the extension into `~/.codex/config.toml` (quoted) |
| Codex config fails to load after a manual edit | an unquoted value (e.g. the token) | run `install.sh --doctor --no-ping` and tell the user the line it names; never open, print or edit `~/.codex/config.toml` while it holds a token | puts the value in double quotes on that line |
| ChatGPT extension: "browser access host is unavailable" | that bridge serves only Codex runs inside the ChatGPT app | use `playwright-chrome` | — |
| Claude Code: a new allow rule or a hook change is refused ("Undermining Oversight") | agents may not widen their own permissions | say what rule and why, and stop | adds it in `~/.claude/settings.json` if they want it |

## Rules an agent never adds by itself

Permission widenings are the user's call, written by the user: Claude Code allow rules, Codex `prefix_rule(... decision="allow")` files, sandbox or network switches. The agent names the exact line and the risk; the user adds it.

- Codex leading, Claude coding, without a prompt per call: `~/.codex/rules/claude-coder.rules` with
  `prefix_rule(pattern=["claude", "-p"], decision="allow")`. Risk: Codex can then start Claude Code, with Claude's own permissions, on any prompt.
- Review `~/.codex/rules/*.rules` from time to time: old approvals stay. An allow on `git push origin main` lets Codex release without asking.
