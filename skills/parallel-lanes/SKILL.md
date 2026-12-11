---
name: parallel-lanes
description: "Run several coder or worker tasks at once, one git worktree per lane: create the lane, copy dependencies and env files, run the task with the lane as its working folder, give it its own dev-server port, bring the result back as a patch of exactly its files, handle conflicts, remove the lane. Max 4 lanes. Use when an orchestrated request has two or more tasks whose files don't overlap, or the user sends many edits in a row."
---

# Parallel lanes

Tasks whose files don't overlap run at the same time, each in its own lane. A task that touches a running lane's files queues behind it, or goes to that lane's thread when it is the same screen.

## Steps

1. **Create:** one git worktree per lane, off the working branch, in the scratchpad: `git -C "$REPO" worktree add --detach "$L" <base>`.
2. **Prepare:** dependencies by copy-on-write clone (`cp -cR "$REPO/node_modules" "$L/node_modules"`, never a fresh install into a shared folder); env files copied in for the checks and removed after. Uncommitted work the task builds on: `git -C "$REPO" diff -- <files> | git -C "$L" apply`.
3. **Run:** the task with the lane as its working folder (`$agent-bridge`: the plugin's `--cwd "$L"`, where `--resume-last` resumes that lane's own thread; a Claude subagent with `isolation: "worktree"`).
4. **Its own port:** the lane's dev server on a port of its own, never the user's running server; that port goes into the brief's UI check.
5. **Bring back:** `git -C "$L" diff -- <files> | git -C "$REPO" apply --3way`, exactly the task's files. A conflict goes back to the lane's thread; never hand-merge silently. Re-run the checks on the merged tree.
6. **Remove:** the env files, then the worktree, once integrated.

At most **4 lanes** at once (rate limits and review time); the rest wait on the task board as `queued`.

Check `git rev-parse --show-toplevel` before any git command in a lane, so nothing runs in the wrong tree. Never `git stash` or `git reset` in the shared tree to compare: other sessions edit it.
