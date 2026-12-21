# Git watcher

A standalone watcher displays Git status for local agterm sessions, including ordinary shells.

Author: [@MrZoidberg](https://github.com/MrZoidberg)

## What it does

The watcher polls Git and displays branch and worktree status on each selected session’s sidebar line.

Use the watcher for shell sessions and agent Git-info hooks for agent sessions. The watcher checks Git status in the last directory agterm reported for each pane, usually from shell integration. If an agent switches worktrees without reporting the change to the terminal, the watcher stays on the old checkout; hooks read the agent's own working directory. Use one info-line writer per session.

## Requirements

- agterm 0.40.0 or later, which added `session info`.
- Python 3.9 or later, Git 2.15 or later, and `agtermctl` on PATH.

## Setup

Run it from this checkout with Python 3 and `agtermctl` on PATH:

```sh
python3 cookbook/git-watcher/watch.py --all --interval 5
```

Or use one or more full session IDs from `agtermctl tree --json`:

```sh
python3 cookbook/git-watcher/watch.py --target SESSION_UUID --interval 5
```

Repeat `--target` for more sessions. `--once` performs a single scan. If needed, use `--socket PATH` and set `AGTERMCTL` to the binary path. Stop with Ctrl-C; its lines expire after three polling intervals (at least 15 seconds).

## Usage

Run checks with `python3 cookbook/git-watcher/test_watch.py`.

## How it works

The watcher scans open windows, reads each primary and split pane's reported directory, deduplicates worktrees within a session, and uses `git status --porcelain=v2`. Updates include uncommitted files and locally known upstream divergence. A hidden split participates when agterm reports its directory. Scratch and remote panes are excluded. Agterm may report a stale directory if shell integration is not reporting changes.

The sidebar uses a styled Git status line: 🌿 marks a branch with an upstream, 🌱 a local-only branch, and 📍 a detached HEAD. Orange 📄 counts changed files, green ✓ means clean, blue ↑ counts commits ahead, and purple ↓ counts commits behind. Branch names are bold; local-only and detached labels are dim. Two different worktrees are labelled L and R. Very long lines fall back to plain text to stay within agterm's 512-byte limit.

## Limits

The watcher does not close sessions, change repositories, or modify agent configuration.

The watcher skips any session that already has an info line it did not write. This check is not atomic: another writer can update between the tree read and the write. A restart does not reclaim a still-visible line until it expires. Duplicate-process locking covers identical target sets, not overlapping sets; run only one watcher for a given session. Each agterm CLI call can take up to ten seconds, so large or slow repositories and many sessions can delay updates. Polling uses no fetch and has no event-driven watcher or automatic startup yet.
