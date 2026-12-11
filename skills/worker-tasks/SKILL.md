---
name: worker-tasks
description: "Delegate non-code work to the worker of the roles switch (usually Codex): storyboards and scripts, images, research notes, downloads from sites, data prep, renders. What Codex can and can't do as the worker (network, headless browsers, connectors), what the leader does instead, output folders and backups, and how the leader checks every output. Use when a request needs work that isn't code, such as making a video, images or a research pack."
---

# Worker tasks

Non-code work goes to the **worker** (`$claude-lead` switch) with a brief (`$task-brief`: "Folders you may write" instead of files), in lanes when there are several (`$parallel-lanes`), and through the same review (`$review-gate`).

## What Codex can do as the worker

Check again when its sandbox or tools change.

| Task | Codex | Else |
| --- | --- | --- |
| Storyboards, scripts, labels, research notes from given sources | yes | — |
| Create or redraw images | yes (its image tool) | — |
| Pick and download from a site (stock sound, footage) | yes, in the user's Chrome via `playwright-chrome` (`$codex-browser`) | Claude in Chrome |
| Fetch data or files from the network (APIs, datasets, `curl`) | only if the user turned on network for its sandbox | Claude fetches, puts the file in the folder, names it in the brief |
| Render with local tools (ffmpeg, image scripts) | yes | — |
| Render that launches a headless browser (e.g. Remotion, Puppeteer) | no (the sandbox blocks Chromium) | Claude renders |
| Figma, Notion, deploys, artifacts | no | Claude |
| Many tasks at once | yes, one run per lane | — |

A cloud session (Claude Code on the web) can't reach a local Codex: run the request on the user's machine when Codex is the worker.

## Outputs

- Saved only where the brief says; earlier outputs are never overwritten (move them to a dated backup folder first).
- The worker's report lists every file it made, with what it is.
- The leader opens every image, plays every audio or video, and reads storyboards against the script before calling the task done.
