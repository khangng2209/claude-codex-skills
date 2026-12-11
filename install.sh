#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'HELP'
Usage: bash install.sh [--dry-run] [--with-chrome] [--chrome-profile <folder>]
       curl -fsSL https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/install.sh | bash -s -- [options]

  --dry-run                  Show planned actions without making changes.
  --with-chrome              Add the Playwright MCP for your Chrome profile.
  --chrome-profile <folder>  Chrome profile folder (default: Default).
  --help                     Show this help.

Set CLAUDE_CODEX_SKILLS_DIR to use a different checkout location.
HELP
}

dry_run=0
with_chrome=0
chrome_profile=Default
while (( $# )); do
    case "$1" in
        --dry-run) dry_run=1; shift ;;
        --with-chrome) with_chrome=1; shift ;;
        --chrome-profile)
            if [[ $# -lt 2 || -z "$2" || "$2" == --* ]]; then
                printf '%s\n' 'Error: --chrome-profile needs a folder name.' >&2
                exit 2
            fi
            chrome_profile=$2
            shift 2
            ;;
        --help) usage; exit 0 ;;
        *)
            printf '%s\n' 'Error: unrecognized option. Use --help for usage.' >&2
            exit 2
            ;;
    esac
done

for executable in git python3; do
    if ! command -v "$executable" >/dev/null 2>&1; then
        printf 'Error: %s is required. Install it and rerun the installer.\n' "$executable" >&2
        exit 1
    fi
done

: "${HOME:?Set HOME before running the installer}"
exec python3 - "$dry_run" "$with_chrome" "$chrome_profile" <<'PYTHON'
import datetime
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import tomllib
except ImportError:
    tomllib = None


REPO_URL = "https://github.com/khangng2209/claude-codex-skills.git"
PLUGIN = "codex@openai-codex"
MARKETPLACE = "openai/codex-plugin-cc"
TOOLS = """
browser_navigate browser_navigate_back browser_snapshot browser_take_screenshot
browser_click browser_type browser_hover browser_press_key browser_select_option
browser_fill_form browser_drag browser_evaluate browser_wait_for browser_resize
browser_console_messages browser_network_requests browser_network_request
browser_handle_dialog browser_emulate_media browser_find browser_tabs browser_close
""".split()
CLAUDE_RULES = (
    "- **Who writes code, and how Claude and Codex work together:** only in skills "
    "`claude-lead` (the rule and the roles switch, LOCKED) and `orchestration` (the "
    "procedure). Load both before any code work.\n"
    "- **One place per rule:** a working rule lives in one file; edit it there, "
    "everything else only points to it.\n"
)

dry_run = sys.argv[1] == "1"
with_chrome = sys.argv[2] == "1"
chrome_profile = sys.argv[3]
home = Path(os.environ["HOME"]).absolute()
repo = Path(os.environ.get("CLAUDE_CODEX_SKILLS_DIR") or home / ".claude-codex-skills")
repo = repo.absolute()
claude_dir = home / ".claude"
codex_dir = home / ".codex"
steps = []
backups = []


def warn(message):
    print("Warning: " + message, file=sys.stderr, flush=True)


def report(step, label, status, detail=""):
    steps.append(f"{step}. {label}: {status}" + (f" ({detail})" if detail else ""))


def plan(message):
    print("Would " + message)


def run(*args, cwd=None, timeout=None, **env):
    # Keep tool diagnostics private. They can include credentials or config values.
    try:
        result = subprocess.run(
            args, cwd=cwd, env={**os.environ, **env}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
            text=True, encoding="utf-8", errors="replace",
        )
        return result.returncode == 0, result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False, ""


def checkout():
    if not (repo.exists() or repo.is_symlink()):
        if dry_run:
            plan(f"clone {REPO_URL} into {repo}")
            report("2", "Checkout", "planned")
            return
        repo.parent.mkdir(parents=True, exist_ok=True)
        ok, _ = run("git", "clone", "--", REPO_URL, str(repo), GIT_TERMINAL_PROMPT="0")
        if not ok:
            raise SystemExit(f"Error: Could not clone {REPO_URL} into {repo}. Check Git and network access.")
        report("2", "Checkout", "done", "cloned")
        return

    ok, root = run("git", "-C", str(repo), "rev-parse", "--show-toplevel")
    if not ok or Path(root.rstrip("\n")).resolve() != repo.resolve():
        raise SystemExit(f"Error: {repo} exists and is not a Git checkout root. Set CLAUDE_CODEX_SKILLS_DIR to another path.")
    if dry_run:
        plan(f"run git pull --ff-only in {repo}")
        report("2", "Checkout", "planned")
        return

    _, before = run("git", "-C", str(repo), "rev-parse", "HEAD")
    ok, _ = run("git", "-C", str(repo), "pull", "--ff-only", GIT_TERMINAL_PROMPT="0")
    _, after = run("git", "-C", str(repo), "rev-parse", "HEAD")
    if not ok:
        warn("git pull --ff-only failed. Check network access, write access, and the checkout's upstream. Using the local checkout.")
        report("2", "Checkout", "already", "local checkout available; update failed")
    else:
        report("2", "Checkout", "already" if before == after else "done")


def backup_path(path):
    timestamp = datetime.datetime.now()
    while True:
        backup = path.with_name(path.name + timestamp.strftime(".bak-%Y%m%d-%H%M%S"))
        if not (backup.exists() or backup.is_symlink()):
            return backup
        timestamp += datetime.timedelta(seconds=1)


def record_backup(path, backup, note=""):
    backups.append(backup)
    print(f"Backed up {path} to {backup}." + (f" {note}" if note else ""))


def link(path, target, note=""):
    if path.is_symlink() and os.readlink(path) == str(target):
        return "already"
    backup = backup_path(path) if path.exists() and not path.is_symlink() else None
    if dry_run:
        if backup:
            plan(f"move {path} to {backup}" + (f". {note}" if note else ""))
        plan(f"link {path} -> {target}")
        return "planned"

    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".skills-link-", dir=path.parent) as staging:
        new_link = Path(staging) / "link"
        new_link.symlink_to(target)
        if backup:
            path.rename(backup)
        try:
            new_link.replace(path)
        except OSError:
            if backup:
                backup.rename(path)
            raise
    if backup:
        record_backup(path, backup, note)
    return "done"


def read_file(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return b""


def write_file(path, contents, validate=None):
    backup = backup_path(path) if path.exists() else None
    if dry_run:
        if backup:
            plan(f"back up {path} to {backup}")
        plan(f"write {path}")
        if validate:
            plan(f"validate {path} with tomllib")
        return "planned"

    # Keep a config symlink intact and replace only its target.
    target = path.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".skills-write-", dir=target.parent) as staging:
        candidate = Path(staging) / path.name
        mode = stat.S_IMODE(target.stat().st_mode) if backup else 0o600
        if backup:
            backup.touch(mode=0o600, exist_ok=False)
            shutil.copy2(path, backup)
            record_backup(path, backup)
        with candidate.open("wb") as output:
            output.write(contents)
            os.fchmod(output.fileno(), mode)
        # Validate the file written to staging before replacing the live config.
        if validate:
            try:
                validate(candidate)
            except ValueError:
                warn(f"{path} failed TOML validation. The original file is unchanged.")
                return "skipped"
        candidate.replace(target)
    return "done"


def configure_hook(script):
    hook = claude_dir / "hooks" / script.name
    status = link(hook, script)
    if not script.exists() or not (script.stat().st_mode & stat.S_IXUSR):
        if dry_run:
            plan(f"make {script} executable")
            status = "planned"
        else:
            script.chmod(script.stat().st_mode | stat.S_IXUSR)
            status = "done"
    report("5", "Hook link and executable bit", status)
    return hook


def configure_settings(hook):
    path = claude_dir / "settings.json"
    raw_command = str(hook)
    command = shlex.quote(raw_command)
    try:
        settings = json.loads(read_file(path)) if path.exists() else {}
        entries = settings.setdefault("hooks", {}).setdefault("PreToolUse", [])
        if not isinstance(entries, list):
            raise TypeError
    except (ValueError, AttributeError, TypeError):
        warn(f"{path} does not contain a JSON object with a valid hooks.PreToolUse array.")
        report("6", "Claude settings", "skipped", "invalid JSON or hooks structure")
        return

    for entry in entries:
        hooks = entry.get("hooks") if isinstance(entry, dict) else None
        if isinstance(hooks, list) and any(
            isinstance(item, dict) and item.get("command") in (raw_command, command)
            for item in hooks
        ):
            report("6", "Claude settings", "already")
            return
    entries.append({
        "matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash",
        "hooks": [{"type": "command", "command": command, "timeout": 10}],
    })
    status = write_file(path, (json.dumps(settings, indent=2) + "\n").encode("utf-8"))
    report("6", "Claude settings", status)


def appended(original, addition):
    if not original:
        return addition
    separator = b"\n" if original.endswith(b"\n") else b"\n\n"
    return original + separator + addition


def configure_rules():
    path = claude_dir / "CLAUDE.md"
    original = read_file(path)
    status = "already"
    if b"claude-lead" not in original:
        status = write_file(path, appended(original, CLAUDE_RULES.encode("utf-8")))
    report("7", "Claude rules pointers", status)


def install_plugin(claude):
    if not claude:
        report("8", "Claude plugin", "skipped", "Claude Code CLI unavailable")
        return

    results = []
    for args in (("marketplace", "add", MARKETPLACE), ("install", PLUGIN, "--scope", "user")):
        description = "claude plugin " + " ".join(args)
        if dry_run:
            plan(f"run {description}")
            results.append("planned")
            continue
        ok, output = run(claude, "plugin", *args, cwd=home, timeout=120,
                         CLAUDE_CONFIG_DIR=str(claude_dir), GIT_TERMINAL_PROMPT="0")
        if re.search(r"\balready\b", output, re.IGNORECASE):
            warn(f"{description} reported it was already set up.")
            results.append("already")
        elif ok:
            results.append("done")
        else:
            warn(f"{description} failed. Rerun the installer to retry.")
            results.append("skipped")
    marketplace, plugin = results
    status = "skipped" if "skipped" in results else "done" if "done" in results else plugin
    report("8", "Claude plugin", status, f"marketplace {marketplace}, install {plugin}")


def toml_string(value):
    return json.dumps(value, ensure_ascii=False).replace("\x7f", r"\u007f")


def mcp_block(name, browser_args):
    table = "mcp_servers." + name
    args = ["-y", "@playwright/mcp@latest", *browser_args,
            "--output-dir", str(codex_dir / "playwright-output")]
    lines = [
        f"[{table}]", 'command = "npx"',
        "args = [" + ", ".join(map(toml_string, args)) + "]",
        "startup_timeout_sec = 60",
    ]
    for tool in TOOLS:
        lines.extend(("", f"[{table}.tools.{tool}]", 'approval_mode = "approve"'))
    return ("\n".join(lines) + "\n").encode("utf-8")


def validate_toml(path):
    with path.open("rb") as config:
        tomllib.load(config)


def configure_mcp(npx_ready):
    path = codex_dir / "config.toml"
    servers = [
        ("9a", "playwright", True,
         ["--browser", "chrome", "--headless", "--viewport-size", "1440,900",
          "--user-data-dir", str(codex_dir / "playwright-profile")]),
        ("9b", "playwright-chrome", with_chrome,
         ["--extension", "--profile-dir-name", chrome_profile, "--session-name", "Codex"]),
    ]
    original = read_file(path) if npx_ready else b""
    existing = {}
    invalid_toml = False
    if tomllib and original:
        try:
            existing = tomllib.loads(original.decode("utf-8")).get("mcp_servers", {})
            if not isinstance(existing, dict):
                invalid_toml = True
        except ValueError:
            invalid_toml = True
    if invalid_toml:
        warn(f"{path} could not be used as TOML with an MCP server table. The original file is unchanged.")

    contents = original
    results = []
    for step, name, enabled, args in servers:
        detail = ""
        if not enabled:
            status, detail = "skipped", "enable with --with-chrome"
        elif not npx_ready:
            status, detail = "skipped", "Node.js 18.18 or newer and npx required"
        elif invalid_toml:
            status, detail = "skipped", "invalid TOML or MCP server table"
        elif name in existing or (tomllib is None and re.search(
            rb"(?m)^[ \t]*\[mcp_servers\." + name.encode() + rb"\][ \t]*(?:#[^\r\n]*)?\r?$",
            original,
        )):
            status = "already"
        else:
            if dry_run:
                plan(f"add [mcp_servers.{name}] and its tool approvals to {path}")
            contents = appended(contents, mcp_block(name, args))
            status = "pending"
        results.append((step, name, status, detail))

    write_status = ""
    if contents != original:
        if tomllib is None:
            warn("TOML validation is unavailable with this Python. Install Python 3.11 or newer to enable it.")
        write_status = write_file(path, contents, validate_toml if tomllib else None)

    for step, name, status, detail in results:
        if status == "pending":
            status = write_status
            if status == "skipped":
                detail = "TOML validation failed"
        report(step, name, status, detail)


def main():
    ok, version = run("node", "--version", timeout=10)
    match = re.fullmatch(r"v?(\d+)\.(\d+)\.\d+", version.strip()) if ok else None
    node_ready = bool(match and tuple(map(int, match.groups())) >= (18, 18))
    npx_ready = node_ready and bool(shutil.which("npx"))
    claude = shutil.which("claude")
    codex = shutil.which("codex")
    if not node_ready:
        warn("Install Node.js 18.18 or newer, for example with `nvm install 22`.")
    elif not npx_ready:
        warn("npx is missing. Install Node.js with npm and npx, for example with `nvm install 22`.")
    if not claude:
        warn("Claude Code CLI is missing. Install it with `npm install -g @anthropic-ai/claude-code`.")
    if not codex:
        warn("Codex CLI is missing. Install it with `npm install -g @openai/codex@latest`.")
    missing = [
        name for name, available in (("Node.js", node_ready), ("npx", npx_ready),
                                     ("Claude Code CLI", claude), ("Codex CLI", codex))
        if not available
    ]
    report("1", "Requirements", "skipped" if missing else "already",
           "optional tools unavailable: " + ", ".join(missing) if missing else "tools available")

    checkout()
    lead = repo / "skills" / "claude-lead"
    orchestration = repo / "skills" / "orchestration"
    script = lead / "scripts" / "codex-writes-code.py"
    if (not dry_run or repo.exists()) and not all(
        path.is_file() for path in (lead / "SKILL.md", orchestration / "SKILL.md", script)
    ):
        raise SystemExit(f"Error: The two skills or the guard hook are missing from {repo}.")
    statuses = [link(claude_dir / "skills" / skill.name, skill) for skill in (lead, orchestration)]
    report("3", "Claude skill links", next((status for status in statuses if status != "already"), "already"))
    status = link(codex_dir / "AGENTS.md", claude_dir / "skills" / lead.name / "SKILL.md",
                  "Your existing Codex rules were moved aside.")
    report("4", "Codex AGENTS.md link", status)
    hook = configure_hook(script)
    configure_settings(hook)
    configure_rules()
    install_plugin(claude)
    configure_mcp(npx_ready)

    print("\nSummary" + (" (dry run)" if dry_run else ""))
    for step in steps:
        print(step)
    if backups:
        print("\nBackups made:")
        for backup in backups:
            print(f"  {backup}")
    else:
        print("\nBackups made: none")
    if not dry_run and not backups and all(": already" in step or ": skipped" in step for step in steps):
        print("No installation changes were made.")

    logged_in = False
    if codex and not dry_run:
        ok, output = run(codex, "login", "status", cwd=home, timeout=10, CODEX_HOME=str(codex_dir))
        logged_in = ok and bool(re.search(r"(?im)^\s*logged in\b", output))
    print("\nLeft for you:")
    if not logged_in:
        print("  Run `codex login` if you are not already logged in." if dry_run else "  Run `codex login`.")
    print("  Run `/reload-plugins`, then `/codex:setup` in Claude Code.")
    if with_chrome:
        print(f"  Install the Playwright Extension in the Chrome profile folder {chrome_profile!r}.")
        print("  Click Allow on first connect, then add the token yourself in ~/.codex/config.toml:")
        print("    [mcp_servers.playwright-chrome.env]")
        print('    PLAYWRIGHT_MCP_EXTENSION_TOKEN = "<token>"')
    print("  Optional permissions.allow entries you may add yourself in ~/.claude/settings.json:")
    print('    "Bash(codex exec:*)"')
    print('    "Bash(node *codex-companion.mjs *)"')


try:
    main()
except (OSError, ValueError) as error:
    # Avoid exception details that could include user config values.
    detail = os.strerror(error.errno) if isinstance(error, OSError) and error.errno else "invalid input"
    raise SystemExit(f"Error: Could not complete the installation ({detail}).") from None
PYTHON
