---
name: codex-browser
description: "Which browser Codex (or a Claude coder) uses and how: the headless Playwright MCP for local and public pages and UI checks, the playwright-chrome MCP for pages behind the user's sign-ins in their own Chrome profile (Playwright Extension, own tab group), why the ChatGPT extension doesn't reach CLI runs, and the UI-check evidence the leader reviews. Use when a brief has a UI check or a signed-in page, or a browser step fails."
---

# Codex's browsers

Codex's sandbox can't launch a browser from the shell; MCP servers run outside it. Setup of both servers: `$claude-codex-setup` › setup.

| Page | Server | Where it runs |
| --- | --- | --- |
| Local dev server, public pages, UI checks | `playwright` (headless, kept profile `~/.codex/playwright-profile`) | its own headless Chrome |
| Behind the user's sign-ins (GitHub, staging, dashboards) | `playwright-chrome` (Playwright MCP `--extension`) | the user's own Chrome profile, the one Claude in Chrome uses, in a tab group "Codex" |

## Signed-in pages (rule 5 of `$claude-lead`)

- Only in the user's own Chrome profile; never another profile or a fresh signed-out browser.
- Codex works only in its own tab group "Codex", never in the user's other tabs, and closes the tabs it opened.
- The brief names the page and exactly what may be done there; anything else is skipped and reported.
- First connect: the extension opens a Connect page; the user clicks **Allow** within 30 s, or the token is in Codex's config (the user puts it there; no agent reads or writes it).
- If `playwright-chrome` can't connect, the step is skipped and said so; Claude does it with Claude in Chrome in the same profile.
- The ChatGPT Chrome extension serves only Codex runs inside the ChatGPT app ("browser access host is unavailable" from the CLI): don't use it for Claude-led work.

## UI check (the coder's evidence)

For a visible change, the coder opens the URL the brief gives, on the port the brief names (never starts or stops the user's own dev server), at the brief's viewport, screenshots every listed state (light / dark if asked), reads the console, and reports the screenshot paths and console errors. The leader reviews that evidence and re-checks what matters (`$review-gate`).
