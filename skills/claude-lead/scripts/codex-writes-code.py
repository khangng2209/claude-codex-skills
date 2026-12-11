#!/usr/bin/python3
"""Rule claude-lead (~/.claude/skills/claude-lead/SKILL.md): the leader writes no code.

PreToolUse hook on Edit / Write / MultiEdit / NotebookEdit / Bash. It reads the roles
switch in the rule file ("Leader: claude|codex" / "Coder: claude|codex") and asks the
user before a Claude that is not the coder changes a code file:
  Leader claude, Coder codex  -> ask for every Claude edit (main thread and subagents)
  Leader claude, Coder claude -> ask only on the main thread; Claude subagents are the coders
  Leader codex,  Coder claude -> never ask (Claude is the coder)
Docs, data, and paths under ~/.claude, ~/.codex, the scratchpad or /tmp pass silently.
Switch missing or unreadable -> never ask (the rule file decides, not this hook).
"""
import json, os, re, shlex, sys

CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|css|scss|sass|less|html|vue|svelte|py|sql|sh|go|rs|swift|kt|java|rb|php|c|cc|cpp|h|m)$")
SKIP = re.compile(r"(/\.claude/|/\.codex/|^/private/tmp/|^/tmp/|/scratchpad/)")

def is_code(p):
    p = p.strip("'\"")
    return bool(CODE.search(p)) and not SKIP.search(p)

def bash_targets(cmd):
    hits = []
    for part in re.split(r"&&|\|\||;|\n", cmd):
        try:
            words = shlex.split(part, posix=True)
        except ValueError:
            words = part.split()
        if not words:
            continue
        # in-place editors: every code file they name
        for i, w in enumerate(words):
            if w in ("sed", "gsed") and any(x.startswith("-i") or x == "--in-place" for x in words[i+1:]):
                hits += [x for x in words[i+1:] if is_code(x)]
            if w == "perl" and any(re.match(r"-\w*i", x) for x in words[i+1:]):
                hits += [x for x in words[i+1:] if is_code(x)]
            if w == "tee":
                hits += [x for x in words[i+1:] if not x.startswith("-") and is_code(x)]
        # redirects into a code file
        for m in re.finditer(r"(?<![0-9&])>>?\s*([^\s;&|]+)", part):
            if is_code(m.group(1)):
                hits.append(m.group(1))
    return hits

RULE = os.path.expanduser("~/.claude/skills/claude-lead/SKILL.md")
try:
    text = open(RULE).read()
except OSError:
    sys.exit(0)
lead = re.search(r"^Leader:\s*(claude|codex)\s*$", text, re.M | re.I)
code = re.search(r"^Coder:\s*(claude|codex)\s*$", text, re.M | re.I)
if not lead or not code:
    sys.exit(0)
leader, coder = lead.group(1).lower(), code.group(1).lower()
if coder == "claude" and leader == "codex":
    sys.exit(0)

d = json.load(sys.stdin)
if coder == "claude" and d.get("agent_id"):
    sys.exit(0)  # a Claude subagent is the coder
tool, ti = d.get("tool_name", ""), d.get("tool_input", {}) or {}
if tool == "Bash":
    hits = bash_targets(ti.get("command", ""))
else:
    p = ti.get("file_path") or ti.get("notebook_path") or ""
    hits = [p] if is_code(p) else []
if not hits:
    sys.exit(0)
names = ", ".join(dict.fromkeys(h.strip("'\"") for h in hits))
print(json.dumps({"hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "ask",
    "permissionDecisionReason": (f"Rule claude-lead: the coder is {coder}, the leader writes no code. Claude may edit {names} only when a coder round has been stuck 5 minutes (and says so). Otherwise brief the coder."
                                 if coder == "codex" else
                                 f"Rule claude-lead: Claude leads and Claude subagents code. Brief a subagent for {names} instead of editing it on the main thread (or a coder round stuck 5 minutes, said so)."),
}}))
