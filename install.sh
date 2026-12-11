#!/usr/bin/env bash
set -euo pipefail

if [[ -f "${BASH_SOURCE[0]:-}" ]]; then
    installer="$(dirname -- "${BASH_SOURCE[0]}")/skills/claude-codex-setup/scripts/install.sh"
    if [[ -f "$installer" ]]; then
        exec bash -- "$installer" "$@"
    fi
fi

printf '%s\n' 'Run this from a clone: git clone https://github.com/khangng2209/claude-codex-skills' >&2
exit 1
