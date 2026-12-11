#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'HELP'
Usage: bash <path>/install.sh [options]
       bash <path>/install.sh --doctor [--no-ping] [--deep]

  --dry-run                  Show planned actions without making changes.
  --with-chrome              Add the Playwright MCP for your Chrome profile.
  --approve-browser-tools    Approve the supported tools on installed Playwright servers.
  --chrome-profile <folder>  Chrome profile folder (default: Default).
  --doctor                   Check the existing setup without installing anything.
  --no-ping                  Skip the Codex and Claude reply checks in doctor mode.
  --deep                     Also test the Chrome extension in doctor mode.
  --help                     Show this help.

Set CLAUDE_CODEX_SKILLS_DIR to use a different checkout location.
HELP
}

dry_run=0
with_chrome=0
approve_browser_tools=0
chrome_profile=Default
doctor=0
no_ping=0
deep=0
while (( $# )); do
    case "$1" in
        --dry-run) dry_run=1; shift ;;
        --with-chrome) with_chrome=1; shift ;;
        --approve-browser-tools) approve_browser_tools=1; shift ;;
        --doctor) doctor=1; shift ;;
        --no-ping) no_ping=1; shift ;;
        --deep) deep=1; shift ;;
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

if (( ! doctor && (no_ping || deep) )); then
    printf '%s\n' 'Error: --no-ping and --deep require --doctor.' >&2
    exit 2
fi

if (( doctor )) && ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' '✗ 1. Tools — python3 is missing. Fix: install Python 3 to run the remaining checks.' \
        '0 ok, 0 warnings, 1 broken' \
        "More fixes: ${HOME}/.claude/skills/claude-codex-setup/references/troubleshooting.md"
    exit 1
fi

required=(python3)
if (( ! doctor )); then
    required=(git python3)
fi
for executable in "${required[@]}"; do
    if ! command -v "$executable" >/dev/null 2>&1; then
        printf 'Error: %s is required. Install it and rerun the installer.\n' "$executable" >&2
        exit 1
    fi
done

: "${HOME:?Set HOME before running the installer}"
exec python3 "$(dirname -- "$0")/install.py" "$dry_run" "$with_chrome" "$chrome_profile" "$doctor" "$no_ping" "$deep" "$approve_browser_tools"
