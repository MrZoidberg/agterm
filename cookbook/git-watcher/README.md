# Git watcher

A standalone watcher polls Git status for local agterm sessions, including ordinary shells. It checks the last directory reported to the terminal, usually by the shell, so it can pick up Git changes while a shell is idle. If an agent switches worktrees without reporting the new directory to the terminal, the watcher remains on the old checkout; agent Git-info hooks read the agent's own working directory. Use the watcher for shell sessions and [hooks](../multi-agent-git-info/) for agent sessions, with one info-line writer per session.

Author: [@MrZoidberg](https://github.com/MrZoidberg)

## What it does

The watcher polls Git and displays branch and worktree status on each selected session’s sidebar line.

## Requirements

- agterm 0.40.0 or later, which added `session info`.
- Python 3.9 or later, Git 2.15 or later, and `agtermctl` on PATH.

## Setup

From the root of this checkout, run the watcher with Python 3 and `agtermctl` on PATH:

```sh
python3 cookbook/git-watcher/watch.py --all --interval 5
```

Or use one or more full session IDs from `agtermctl tree --json`:

```sh
python3 cookbook/git-watcher/watch.py --target SESSION_UUID --interval 5
```

Repeat `--target` for more sessions. `--once` performs a single scan. If needed, use `--socket PATH` and set `AGTERMCTL` to the binary path. Stop with Ctrl-C; its lines expire after three polling intervals (at least 15 seconds).

### Automatic startup with an agterm hook

For an AI agent setting this up: on agterm versions that support `app.launched`, install the script at a stable absolute path. Add a line to `~/.config/agterm/hooks.conf`, preserving existing hooks and replacing the paths below:

```sh
on app.launched /usr/bin/python3 /absolute/path/to/watch.py --all --interval 5 --socket "$AGT_SOCKET" </dev/null >>/absolute/path/to/watcher.log 2>&1 &
```

Reload hooks with `agtermctl hooks reload`; the launch event fires on the next app launch, so start the watcher manually for the current run. Check `agtermctl hooks list --json` for diagnostics. The hook environment must find `git` and `agtermctl`; set `AGTERMCTL` to an absolute path in the command if necessary. Use `--target SESSION_UUID` instead of `--all` when agent sessions use their own Git-info hooks: each session should have one writer.

The watcher retries after a failed scan, but the hook does not restart it if the process exits. Check the log and run the command in the foreground when troubleshooting. The `app.launched` event is not available in every agterm version; check the installed version's hook documentation. On older versions, start the watcher manually or use a shell startup hook.

## Usage

Open a shell in a Git worktree and leave the watcher running. Its sidebar line refreshes as files or branches change, even while the shell is idle. **Settings ▸ Interface ▸ Session info** controls whether the line is displayed.

Run the regression checks from the checkout root with `python3 cookbook/git-watcher/test_watch.py`.

## How it works

The watcher scans open windows, reads each primary and split pane's reported directory, deduplicates worktrees within a session, and uses `git status --porcelain=v2`. Updates include uncommitted files and locally known upstream divergence. A hidden split participates when agterm reports its directory. Scratch and remote panes are excluded. Agterm may report a stale directory if shell integration is not reporting changes.

The sidebar uses a styled Git status line: 🌿 marks a branch with an upstream, 🌱 a local-only branch, and 📍 a detached HEAD. Orange 📄 counts changed files, green ✓ means clean, blue ↑ counts commits ahead, and purple ↓ counts commits behind. Branch names are bold; local-only and detached labels are dim. Two different worktrees are labelled L and R. Very long lines fall back to plain text to stay within agterm's 512-byte limit.

## Limits

The watcher does not close sessions, change repositories, or modify agent configuration.

The watcher skips any session that already has an info line it did not write. This check is not atomic: another writer can update between the tree read and the write. A restart does not reclaim a still-visible line until it expires. Duplicate-process locking covers identical target sets, not overlapping sets; run only one watcher for a given session. A failed session info write is reported and skipped without stopping updates to other sessions. Each agterm CLI call can take up to ten seconds, so large or slow repositories and many sessions can delay updates. Polling uses no fetch and has no event-driven watcher or automatic startup yet.
