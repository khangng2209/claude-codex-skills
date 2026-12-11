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
import json, os, re, sys

CODE = re.compile(r"\.(ts|tsx|js|jsx|mjs|cjs|css|scss|sass|less|html|vue|svelte|py|sql|sh|go|rs|swift|kt|java|rb|php|c|cc|cpp|h|m)$")
SKIP = re.compile(r"(/\.claude/|/\.codex/|^/private/tmp/|^/tmp/|/scratchpad/)")
VARIABLE = re.compile(r"\$\{([a-zA-Z_][a-zA-Z_0-9]*)\}|\$([a-zA-Z_][a-zA-Z_0-9]*)")
ASSIGNMENT = re.compile(r"([a-zA-Z_][a-zA-Z_0-9]*)=(.*)")
SHELL_WORD = r"""(?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^\s;&|<>'"\\])+"""
SHELL_PART = r"""(?:'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^;&|\n'"\\])+"""

def is_code(p):
    p = p.strip("'\"")
    return bool(CODE.search(p)) and not SKIP.search(p)

def expand_word(word, variables):
    pieces = re.findall(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^'"\\]+""", word)
    expanded = []
    for piece in pieces:
        if piece.startswith("'"):
            expanded.append(piece[1:-1])
            continue
        if piece.startswith('"'):
            piece = piece[1:-1]
        expanded.append(re.sub(
            r"\\.|" + VARIABLE.pattern,
            lambda m: variables.get(m[1] or m[2], m[0]) if m[1] or m[2] else m[0][1:],
            piece,
        ))
    return os.path.expanduser("".join(expanded))

def bash_targets(cmd):
    hits = []
    variables = dict(os.environ)
    for part in re.findall(SHELL_PART, cmd):
        words = list(re.finditer(SHELL_WORD, part))
        if not words:
            continue
        assignments = words[1:] if words[0][0] == "export" else words
        if assignments and all(ASSIGNMENT.fullmatch(word[0]) for word in assignments):
            for word in assignments:
                name, value = ASSIGNMENT.fullmatch(word[0]).groups()
                variables[name] = expand_word(value, variables)
            continue
        def add_target(word):
            target = expand_word(word, variables)
            if target and not VARIABLE.search(target):
                target = os.path.normpath(target)
            if is_code(target) or (VARIABLE.search(target) and CODE.search(target)):
                hits.append(target)

        # in-place editors: every code file they name
        for i, word in enumerate(words):
            w = word[0]
            args = [arg[0] for arg in words[i+1:]]
            if (w in ("sed", "gsed") and any(x.startswith("-i") or x == "--in-place" for x in args)
                    or w == "perl" and any(re.match(r"-\w*i", x) for x in args)
                    or w == "tee"):
                for arg in args:
                    if not arg.startswith("-"):
                        add_target(arg)
        # redirects into a code file
        for m in re.finditer(r"(?<![0-9&])>>?\s*(" + SHELL_WORD + ")", part):
            add_target(m[1])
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
