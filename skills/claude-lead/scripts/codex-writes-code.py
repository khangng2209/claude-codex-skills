#!/usr/bin/python3
"""Rule claude-lead (~/.claude/skills/claude-lead/SKILL.md): Codex writes all the code.

PreToolUse hook on Edit / Write / MultiEdit / NotebookEdit / Bash: asks the user
before Claude itself changes a code file. Only while the rule file says "Claude writes code: no".
Docs, data, and paths under ~/.claude,
~/.codex, the scratchpad or /tmp pass silently.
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

# The switch lives in the rule's one file: "Claude writes code: yes|no".
# yes, or the line missing / unreadable -> never ask (the rule file decides, not this hook).
RULE = os.path.expanduser("~/.claude/skills/claude-lead/SKILL.md")
try:
    m = re.search(r"^Claude writes code:\s*(yes|no)\s*$", open(RULE).read(), re.M | re.I)
except OSError:
    m = None
if not m or m.group(1).lower() != "no":
    sys.exit(0)

d = json.load(sys.stdin)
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
    "permissionDecisionReason": f"Rule claude-lead: Codex writes all the code. Claude may edit {names} only when a Codex round has been stuck 5 minutes (and says so). Otherwise brief Codex.",
}}))
