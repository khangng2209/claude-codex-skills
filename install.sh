#!/usr/bin/env bash
set -euo pipefail

if [[ -f "${BASH_SOURCE[0]:-}" ]]; then
    installer="$(dirname -- "${BASH_SOURCE[0]}")/skills/claude-codex-setup/scripts/install.sh"
    if [[ -f "$installer" ]]; then
        exec bash -- "$installer" "$@"
    fi
fi

installer="$(mktemp "${TMPDIR:-/tmp}/claude-codex-installer.XXXXXXXX")"
trap 'rm -f -- "$installer"' EXIT
curl -fsSL 'https://raw.githubusercontent.com/khangng2209/claude-codex-skills/main/skills/claude-codex-setup/scripts/install.sh' -o "$installer"
bash -- "$installer" "$@"
