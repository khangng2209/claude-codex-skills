import ast
import datetime
import json
import os
import re
import shlex
import shutil
import signal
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
BROWSER_APPROVAL_HINT = (
    "Codex will ask before each browser action; in unattended `codex exec` runs those actions are cancelled. "
    "To allow them: re-run with --approve-browser-tools"
)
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
approve_browser_tools = sys.argv[7] == "1"
home = Path(os.environ["HOME"]).absolute()
repo = Path(os.environ.get("CLAUDE_CODEX_SKILLS_DIR") or home / ".claude-codex-skills")
repo = repo.absolute()
claude_dir = home / ".claude"
codex_dir = home / ".codex"
running_setup = Path(__file__).resolve().parent.parent
steps = []
backups = {}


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
    directory = path.parent
    for kind in ("skills", "agents"):
        if (claude_dir / kind) in path.parents:
            directory = claude_dir / "backups" / kind
            break
    timestamp = datetime.datetime.now()
    while True:
        backup = directory / (path.name + timestamp.strftime(".bak-%Y%m%d-%H%M%S"))
        if not (backup.exists() or backup.is_symlink()):
            return backup
        timestamp += datetime.timedelta(seconds=1)


def record_backup(path, backup, note=""):
    backups[path.parent.resolve() / path.name] = backup
    print(f"Backed up {path} to {backup}." + (f" {note}" if note else ""))


def link(path, target, note="", *, backup_symlink=False, managed_roots=()):
    is_symlink = path.is_symlink()
    if is_symlink and os.readlink(path) == str(target):
        return "already"
    if is_symlink and backup_symlink:
        try:
            current = path.resolve()
            if current == target.resolve():
                return "already"
            if any(root in current.parents for root in managed_roots):
                backup_symlink = False
        except (OSError, RuntimeError):
            pass
    needs_backup = backup_symlink if is_symlink else path.exists()
    backup = backup_path(path) if needs_backup else None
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
            backup.parent.mkdir(parents=True, exist_ok=True)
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


def checkout_skills():
    return [marker.parent for marker in sorted((repo / "skills").glob("*/SKILL.md")) if marker.is_file()]


def configure_skill_links(skills):
    directory = claude_dir / "skills"
    if not skills and dry_run:
        plan(f"link every skill from {repo / 'skills'} after cloning")
        report("3", "Claude skill links", "planned")
        return

    configure_links("3", "Claude skill links", directory, skills, (repo / "skills",), "skills")


def configure_links(step, label, directory, sources, managed_roots, item_name, *, backup_symlink=False):
    managed_roots = {root.resolve() for root in managed_roots}
    statuses = [link(directory / source.name, source, backup_symlink=backup_symlink, managed_roots=managed_roots)
                for source in sources]
    stale = []
    for path in sorted(directory.glob("*")):
        if not path.is_symlink() or path.exists():
            continue
        try:
            target = path.resolve()
        except (OSError, RuntimeError):
            continue
        if managed_roots.isdisjoint(target.parents) or target.exists():
            continue
        if dry_run:
            plan(f"remove stale link {path}")
        else:
            path.unlink()
        stale.append(path.name)
    status = next((status for status in statuses if status != "already"), "already")
    detail = f"{len(sources)} {item_name}"
    if stale:
        status = "planned" if dry_run else "done"
        action = "would remove stale links" if dry_run else "removed stale links"
        detail += f"; {action}: {', '.join(stale)}"
    report(step, label, status, detail)


def shipped_subagents():
    checkout_skills_dir = repo / "skills"
    local_skills_dir = running_setup.parent
    candidates = sorted(checkout_skills_dir.glob("*/subagents/*.md"))
    if not any(path.is_file() for path in candidates):
        candidates = [
            path for skill in sorted(local_skills_dir.glob("*"))
            for path in sorted((backups.get(skill, skill) / "subagents").glob("*.md"))
        ]
    definitions = {}
    for path in candidates:
        if not path.is_file():
            continue
        if path.name in definitions:
            warn(f"Duplicate subagent {path.name}: using {definitions[path.name]}; ignoring {path}.")
        else:
            definitions[path.name] = path
    return list(definitions.values()), (checkout_skills_dir, local_skills_dir)


def configure_subagent_links():
    agents, managed_roots = shipped_subagents()
    if not agents and dry_run and not repo.exists():
        plan(f"link shipped subagents from {repo / 'skills'} after cloning")
        report("3b", "Claude subagent links", "planned")
        return
    configure_links("3b", "Claude subagent links", claude_dir / "agents", agents, managed_roots,
                    "subagents", backup_symlink=True)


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
    return ("\n".join(lines) + "\n").encode("utf-8")


def browser_approvals(name, configured_tools):
    return "".join(
        f"[mcp_servers.{name}.tools.{tool}]\napproval_mode = \"approve\"\n\n"
        for tool in TOOLS if tool not in configured_tools
    ).encode("utf-8")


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
        configured = name in existing or (tomllib is None and re.search(
            rb"(?m)^[ \t]*\[mcp_servers\." + name.encode() + rb"\][ \t]*(?:#[^\r\n]*)?\r?$",
            original,
        ))
        enabled = enabled or (approve_browser_tools and configured)
        if not enabled:
            status, detail = "skipped", "enable with --with-chrome"
        elif not npx_ready:
            status, detail = "skipped", "Node.js 18.18 or newer and npx required"
        elif invalid_toml:
            status, detail = "skipped", "invalid TOML or MCP server table"
        else:
            status = "already"
            if not configured:
                if dry_run:
                    plan(f"add [mcp_servers.{name}] to {path}")
                contents = appended(contents, mcp_block(name, args))
                status = "pending"
            if approve_browser_tools:
                if configured and tomllib is None:
                    warn(f"Install Python 3.11 or newer to add browser approvals to the existing {name} server.")
                    status, detail = "skipped", "TOML parser required to preserve existing tool settings"
                else:
                    approvals = browser_approvals(name, table(table(existing, name), "tools"))
                    if approvals:
                        if dry_run:
                            plan(f"add {name} tool approvals to {path}")
                        contents = appended(contents, approvals.rstrip() + b"\n")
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


def doctor_text(path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return None


def json_object(text):
    try:
        value = json.loads(text or "")
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def table(parent, name):
    value = parent.get(name)
    return value if isinstance(value, dict) else {}


def doctor_command(args, timeout=10, payload=None):
    try:
        with subprocess.Popen(
            args, start_new_session=True,
            stdin=subprocess.PIPE if payload is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
        ) as process:
            try:
                output, errors = process.communicate(payload, timeout=timeout)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    process.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                return False, "", ""
            return process.returncode == 0, output, errors
    except OSError:
        return False, "", ""


def doctor_tools(emit):
    install = {
        "git": "install Git with your package manager",
        "python3": "install Python 3 with your package manager",
        "node": "install Node.js 18.18 or newer, e.g. `nvm install 22`",
        "npx": "install Node.js with npm and npx, e.g. `nvm install 22`",
        "claude": "run `npm install -g @anthropic-ai/claude-code`",
        "codex": "run `npm install -g @openai/codex@latest`",
    }
    paths, versions, fixes = {}, [], []
    for name, fix in install.items():
        path = shutil.which(name)
        if not path:
            versions.append(f"{name} missing")
            fixes.append(fix)
            continue
        paths[name] = os.path.abspath(path)
        ok, stdout, stderr = doctor_command([paths[name], "--version"])
        first = next(iter((stdout or stderr).splitlines()), "")
        # Only display version data, even if a wrapper emits unexpected diagnostics.
        version = re.fullmatch(
            r"(?:(?:git version|Python|node|npx|claude|codex(?:-cli)?) )?"
            r"v?(\d+)\.(\d+)(?:\.\d+)?(?:[.a-zA-Z0-9+-]*)"
            r"(?: \((?:Claude Code|Apple Git-\d+(?:\.\d+)*)\))?", first.strip(),
        )
        if not ok or not version:
            versions.append(f"{name} version unavailable")
            fixes.append(fix)
        else:
            versions.append(f"{name} {first.strip()}")
            if name == "node" and tuple(map(int, version.groups())) < (18, 18):
                fixes.append(fix)
    emit("1", "Tools", "broken" if fixes else "ok", ", ".join(versions), "; ".join(fixes))
    return paths


def doctor_codex_exec(codex, output, prompt, timeout):
    ok, _, _ = doctor_command(
        [codex, "exec", "--skip-git-repo-check", "-s", "read-only",
         "-c", "model_reasoning_effort=low", "-o", str(output), prompt],
        timeout=timeout,
    )
    return ok, doctor_text(output) or ""


def doctor_claude_identity(status):
    email = status.get("email") or status.get("emailAddress")
    masked = "account unavailable"
    if isinstance(email, str):
        match = re.fullmatch(r"([\w.+-]+)@([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)*)", email)
        if match:
            local, domain = match.groups()
            masked = f"{local[:4]}…@{domain}"
    plan = status.get("subscriptionType") or status.get("planTier")
    if isinstance(plan, str) and re.fullmatch(
        r"(?:pro|free|team|enterprise|max(?:[_-]?(?:5x|20x))?|api|unknown|tier[_-]?[1-5])",
        plan, re.IGNORECASE,
    ):
        masked += f", plan {plan}"
    else:
        masked += ", plan unavailable"
    return masked + " (must be the same account your Claude app uses)"


def doctor_auth_and_replies(emit, paths, scratch, no_ping):
    codex, claude = paths.get("codex"), paths.get("claude")
    if codex:
        ok, output, errors = doctor_command([codex, "login", "status"])
        signed_in = ok and re.search(r"(?im)^\s*logged in\b", output + "\n" + errors)
        emit("2", "Codex sign-in", "ok" if signed_in else "broken",
             "Logged in" if signed_in else "login could not be confirmed",
             "run `codex login` (opens the browser; pick your account)")
    else:
        emit("2", "Codex sign-in", "broken", "CLI missing", "install Codex, then run `codex login`")

    if not no_ping:
        ok, reply = doctor_codex_exec(
            codex, scratch / "codex.txt", "Reply exactly: OK", 180
        ) if codex else (False, "")
        answered = ok and bool(re.search(r"\bOK\b", reply))
        emit("3", "Codex reply", "ok" if answered else "broken", "OK" if answered else "no OK reply",
             "install Codex if missing, check sign-in and network access, then rerun doctor")

    if claude:
        ok, output, _ = doctor_command([claude, "auth", "status"])
        status = json_object(output) or {}
        if ok and status.get("loggedIn") is True:
            emit("4", "Claude sign-in", "ok", doctor_claude_identity(status))
        else:
            emit("4", "Claude sign-in", "broken", "login could not be confirmed",
                 "run `claude auth login` with the account your Claude app uses")
    else:
        emit("4", "Claude sign-in", "broken", "CLI missing", "install Claude Code, then run `claude auth login`")

    if not no_ping:
        ok, output, errors = doctor_command(
            [claude, "-p", "--model", "haiku", "Reply exactly: OK"], timeout=180,
        ) if claude else (False, "", "")
        if re.search(r"subscription|payment", output + "\n" + errors, re.IGNORECASE):
            emit("5", "Claude reply", "broken", "subscription or payment issue",
                 "the terminal is signed in to another account or its billing is due: run "
                 "`claude auth logout` then `claude auth login` and pick the account your app uses, "
                 "or pay at https://claude.ai/settings/billing")
        else:
            answered = ok and bool(re.search(r"\bOK\b", output))
            emit("5", "Claude reply", "ok" if answered else "broken", "OK" if answered else "no OK reply",
                 "install Claude Code if missing, check sign-in and network access, then rerun doctor")


def doctor_hook_decision(hook, file_path, agent_id=None):
    payload = {"tool_name": "Edit", "tool_input": {"file_path": file_path}}
    if agent_id:
        payload["agent_id"] = agent_id
    ok, output, _ = doctor_command([str(hook)], payload=json.dumps(payload))
    if not ok:
        return "failed"
    if not output.strip():
        return "pass"
    detail = table(json_object(output) or {}, "hookSpecificOutput")
    return "ask" if detail.get("permissionDecision") == "ask" else "invalid output"


def doctor_links_roles_and_hook(emit):
    lead = claude_dir / "skills" / "claude-lead" / "SKILL.md"
    agents = codex_dir / "AGENTS.md"
    hook = claude_dir / "hooks" / "codex-writes-code.py"
    try:
        agents_match = agents.is_file() and agents.resolve() == lead.resolve()
    except (OSError, RuntimeError):
        agents_match = False
    hook_ready = hook.is_file() and os.access(hook, os.X_OK)
    skills = checkout_skills()
    issues = [message for ok, message in (
        (skills, "checkout skills unavailable"),
        (lead.is_file(), "claude-lead skill missing"),
        (agents_match, "AGENTS.md does not resolve to claude-lead"),
        (hook_ready, "hook missing or not executable"),
    ) if not ok]
    for skill in skills:
        installed = claude_dir / "skills" / skill.name
        try:
            present = (installed / "SKILL.md").is_file() and (
                not installed.is_symlink() or installed.resolve() == skill.resolve()
            )
        except (OSError, RuntimeError):
            present = False
        if not present:
            issues.append(f"{skill.name} skill missing or linked to a different folder")
    emit("6", "Links", "broken" if issues else "ok",
         ", ".join(issues) if issues else f"all {len(skills)} checkout skills present, AGENTS.md and executable hook resolve",
         "re-run the installer")

    agents, _ = shipped_subagents()
    missing_agents = [agent.name for agent in agents if not (claude_dir / "agents" / agent.name).is_file()]
    emit("6b", "Claude subagents", "warning" if missing_agents else "ok",
         f"missing: {', '.join(missing_agents)}" if missing_agents else f"{len(agents)} shipped subagents present",
         "re-run the installer")

    contents = doctor_text(lead) or ""
    roles = {}
    for role in ("Leader", "Coder", "Worker"):
        match = re.search(rf"^{role}:[ \t]*(claude|codex)[ \t]*$", contents, re.MULTILINE)
        roles[role] = match.group(1) if match else None
    leader, coder = roles["Leader"], roles["Coder"]
    severity = "broken" if not (leader and coder) else "warning" if not roles["Worker"] else "ok"
    emit("7", "Roles", severity, ", ".join(f"{role}: {value or 'missing'}" for role, value in roles.items()),
         "ask the agent to change roles; it sets them by questionnaire")
    return hook, hook_ready, leader, coder


def doctor_hook_settings_and_plugin(emit, hook, hook_ready, leader, coder):
    expected = (
        "ask" if coder == "codex" or leader == coder == "claude" else "pass",
        "pass",
        "ask" if coder == "codex" else "pass",
    )
    if hook_ready and leader and coder:
        actual = (
            doctor_hook_decision(hook, "/x/src/a.tsx"),
            doctor_hook_decision(hook, "/x/README.md"),
            doctor_hook_decision(hook, "/x/src/a.tsx", "a1"),
        )
        emit("8", "Hook behaviour", "ok" if actual == expected else "broken",
             f"TSX main {actual[0]}, README {actual[1]}, TSX subagent {actual[2]}",
             "re-run the installer and verify the hook matches the configured roles")
    else:
        emit("8", "Hook behaviour", "broken", "hook or required roles unavailable",
             "re-run the installer and restore the Leader and Coder roles")

    settings = json_object(doctor_text(claude_dir / "settings.json"))
    pre_tool = table(settings or {}, "hooks").get("PreToolUse")
    installed = False
    if isinstance(pre_tool, list):
        for entry in pre_tool:
            hooks = entry.get("hooks") if isinstance(entry, dict) else None
            for item in hooks if isinstance(hooks, list) else ():
                command = item.get("command") if isinstance(item, dict) else None
                if isinstance(command, str):
                    try:
                        installed |= command == str(hook) or shlex.split(command) == [str(hook)]
                    except ValueError:
                        continue
    emit("9", "Claude settings", "ok" if installed else "broken",
         "PreToolUse hook registered" if installed else "invalid JSON or PreToolUse hook missing",
         "re-run the installer")

    pointers = "claude-lead" in (doctor_text(claude_dir / "CLAUDE.md") or "")
    emit("10", "Claude rules", "ok" if pointers else "warning",
         "claude-lead pointer present" if pointers else "claude-lead pointer missing", "re-run the installer")

    registry = json_object(doctor_text(claude_dir / "plugins" / "installed_plugins.json")) or {}
    enabled = table(settings or {}, "enabledPlugins").get(PLUGIN) is not False
    present = PLUGIN in table(registry, "plugins")
    emit("11", "Claude plugin", "ok" if present and enabled else "broken",
         f"{PLUGIN} installed and enabled" if present and enabled else f"{PLUGIN} missing or disabled",
         "re-run the installer, then `/reload-plugins` and `/codex:setup` in Claude Code")


def doctor_mcp(emit):
    content = doctor_text(codex_dir / "config.toml")
    if content is None:
        emit("12", "Codex config", "broken", "config.toml missing or unreadable", "re-run the installer")
        return
    if tomllib is None:
        emit("12", "Codex config", "warning", "TOML validation unavailable", "install Python 3.11 or newer")
        return
    try:
        config = tomllib.loads(content)
    except tomllib.TOMLDecodeError as error:
        line = getattr(error, "lineno", None)
        if line is None:
            # Older tomllib versions expose the position only in the message.
            message = str(error)
            match = re.search(r"\(at line ([0-9]+), column [0-9]+\)$", message)
            if match:
                line = int(match.group(1))
            elif message.endswith("(at end of document)"):
                line = content.count("\n") + 1
        detail = "config.toml does not parse"
        fix = "fix the TOML or restore a backup"
        if line is not None:
            detail += f" at line {line}"
            fix = "put the value on that line in double quotes, or restore a backup"
        emit("12", "Codex config", "broken", detail, fix)
        return
    servers = table(config, "mcp_servers")
    headless = table(servers, "playwright")
    has_chrome = "playwright-chrome" in servers
    details = ["headless Playwright server present" if headless else "headless Playwright server missing"]
    fixes = [] if headless else ["re-run the installer"]
    severity = "ok" if headless else "broken"
    for name in ("playwright", "playwright-chrome"):
        server = table(servers, name)
        if server and any(
            table(table(server, "tools"), tool).get("approval_mode") != "approve"
            for tool in ("browser_navigate", "browser_take_screenshot")
        ):
            details.append(f"{name} tool approvals missing")
            if BROWSER_APPROVAL_HINT not in fixes:
                fixes.append(BROWSER_APPROVAL_HINT)
            if severity == "ok":
                severity = "warning"
    if has_chrome:
        chrome = table(servers, "playwright-chrome")
        args = chrome.get("args")
        profile = None
        if isinstance(args, list):
            for flag, value in zip(args, args[1:]):
                if flag == "--profile-dir-name" and isinstance(value, str):
                    profile = value
                    break
            if profile is None:
                profile = next((arg.partition("=")[2] for arg in args if isinstance(arg, str)
                                and arg.startswith("--profile-dir-name=")), None)
        token = table(chrome, "env").get("PLAYWRIGHT_MCP_EXTENSION_TOKEN")
        token = token if isinstance(token, str) and token.strip() else None
        profile_display = json.dumps(profile) if profile and not (token and token in profile) else "unavailable"
        details.append(f"Chrome profile {profile_display}")
        if not token:
            details.append("extension token missing")
            fixes.append("click Allow on each connect, or add the token")
            if severity == "ok":
                severity = "warning"
    emit("12", "Codex config", severity, ", ".join(details), "; ".join(fixes))
    return has_chrome


def doctor_chrome(emit, codex, scratch):
    fix = "install the Playwright Extension in that Chrome profile and click Allow"
    if not codex:
        emit("12b", "Chrome extension", "broken", "Codex CLI missing", "install Codex, then " + fix)
        return
    ok, reply = doctor_codex_exec(
        codex, scratch / "chrome.txt",
        "Use only the MCP server playwright-chrome: open https://example.com in a new tab, "
        "reply with the page title only, then close only that tab.", 240,
    )
    if ok and "Example Domain" in reply:
        emit("12b", "Chrome extension", "ok", "Example Domain")
    else:
        first = next(iter(reply.splitlines()), "").strip()
        # Model replies may contain browser data or credentials. Only show known
        # harmless diagnostics verbatim.
        safe_replies = {"Access denied", "Connection refused", "Connection timed out",
                        "Extension not connected", "No response", "Timed out", "No browser connected",
                        "Could not connect to the extension", "Could not connect to Chrome"}
        diagnostic = first if first in safe_replies else "[redacted]" if first else "[no reply]"
        emit("12b", "Chrome extension", "broken", f"reply first line: {diagnostic}", fix)


def doctor_risky_rules(emit):
    found = False
    for path in sorted((codex_dir / "rules").glob("*.rules")):
        content = doctor_text(path)
        try:
            syntax = ast.parse(content) if content is not None else None
        except (ValueError, SyntaxError):
            syntax = None
        if syntax is None:
            emit("13", "Codex rules", "warning", f"could not scan {path}", "check that the rules file is readable and valid")
            found = True
            continue
        calls = (node for node in ast.walk(syntax) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id == "prefix_rule")
        for call in sorted(calls, key=lambda node: node.lineno):
            options = {kw.arg: kw.value for kw in call.keywords}
            try:
                decision = ast.literal_eval(options["decision"])
                pattern = ast.literal_eval(options["pattern"])
            except (KeyError, ValueError, SyntaxError):
                continue
            if decision != "allow" or not isinstance(pattern, (list, tuple)):
                continue
            choices = [part if isinstance(part, (list, tuple)) else [part] for part in pattern]
            pushes = len(choices) >= 2 and "git" in choices[0] and "push" in choices[1]
            targets = any(
                isinstance(word, str) and re.search(r"(?:^|/)(?:main|release|deploy)(?:$|/)", word)
                for part in choices for word in part
            )
            if pushes or targets:
                emit("13", "Codex rules", "warning", f"{path}:{call.lineno}",
                     "Codex can run this without asking; remove the line if you don't want that")
                found = True
    if not found:
        emit("13", "Codex rules", "ok", "no matching allow rules")


def doctor(no_ping, deep):
    counts = {"ok": 0, "warning": 0, "broken": 0}
    symbols = {"ok": "✓", "warning": "!", "broken": "✗"}

    def emit(step, label, status, detail, fix=""):
        counts[status] += 1
        suffix = f" Fix: {fix}." if status != "ok" else ""
        print(f"{symbols[status]} {step}. {label} — {status}: {detail}.{suffix}", flush=True)

    with tempfile.TemporaryDirectory(prefix="claude-codex-doctor-") as temp:
        scratch = Path(temp).resolve()
        paths = doctor_tools(emit)
        doctor_auth_and_replies(emit, paths, scratch, no_ping)
        hook_check = doctor_links_roles_and_hook(emit)
        doctor_hook_settings_and_plugin(emit, *hook_check)
        has_chrome = doctor_mcp(emit)
        if deep and has_chrome:
            doctor_chrome(emit, paths.get("codex"), scratch)
        doctor_risky_rules(emit)
    print(f"{counts['ok']} ok, {counts['warning']} warnings, {counts['broken']} broken")
    if counts["warning"] or counts["broken"]:
        setup = claude_dir / "skills" / "claude-codex-setup"
        try:
            setup = setup.resolve()
        except (OSError, RuntimeError):
            pass
        print(f"More fixes: {setup / 'references' / 'troubleshooting.md'}")
    return int(counts["broken"] > 0)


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
    script = lead / "scripts" / "codex-writes-code.py"
    if (not dry_run or repo.exists()) and not ((lead / "SKILL.md").is_file() and script.is_file()):
        raise SystemExit(f"Error: The claude-lead skill or guard hook is missing from {repo}.")
    configure_skill_links(checkout_skills())
    configure_subagent_links()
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
        for backup in backups.values():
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
    if not approve_browser_tools:
        print(f"  {BROWSER_APPROVAL_HINT}.")


try:
    if sys.argv[4] == "1":
        sys.exit(doctor(sys.argv[5] == "1", sys.argv[6] == "1"))
    main()
except (OSError, ValueError) as error:
    # Avoid exception details that could include user config values.
    detail = os.strerror(error.errno) if isinstance(error, OSError) and error.errno else "invalid input"
    raise SystemExit(f"Error: Could not complete the installation ({detail}).") from None
