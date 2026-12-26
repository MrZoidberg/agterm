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

### Automatic startup from a shell hook

For an AI agent setting this up: agterm's agent lifecycle hooks belong to the agent, not to the app, and do not start for plain shells. A zsh startup hook can start a watcher when an interactive agterm shell opens. Install the script at a stable path, then add the following to the user's `~/.zshrc` (preserving existing configuration):

```sh
mkdir -p "$HOME/.local/bin"
cp cookbook/git-watcher/watch.py "$HOME/.local/bin/agterm-git-watch.py"
```

```zsh
if [[ -o interactive && -n ${AGTERM_SESSION_ID:-} && -n ${AGTERM_SOCKET:-} ]]; then
  nohup python3 "$HOME/.local/bin/agterm-git-watch.py" \
    --target "$AGTERM_SESSION_ID" --socket "$AGTERM_SOCKET" --interval 5 \
    </dev/null >/dev/null 2>&1 &
  disown
fi
```

Run the copy command from the checkout root. Ensure `python3`, `git`, and `agtermctl` are on the shell's PATH; export `AGTERMCTL` before this block if the CLI needs an absolute path. Start a new shell in agterm to activate it. The watcher lock prevents duplicate processes for the same session and socket, including when a split opens another shell. Remove this block from shells used for agent sessions if those sessions use Git-info hooks: both writers share one line.

This is a shell startup hook, not an agterm app-launch hook: it runs only when an interactive zsh starts, not when agterm starts without one. A detached watcher can outlive its shell or agterm; stop it separately when disabling this setup. For troubleshooting, run the manual command in the foreground to see errors.

## Usage

Open a shell in a Git worktree and leave the watcher running. Its sidebar line refreshes as files or branches change, even while the shell is idle. **Settings ▸ Interface ▸ Session info** controls whether the line is displayed.

Run the regression checks from the checkout root with `python3 cookbook/git-watcher/test_watch.py`.

## How it works

The watcher scans open windows, reads each primary and split pane's reported directory, deduplicates worktrees within a session, and uses `git status --porcelain=v2`. Updates include uncommitted files and locally known upstream divergence. A hidden split participates when agterm reports its directory. Scratch and remote panes are excluded. Agterm may report a stale directory if shell integration is not reporting changes.

The sidebar uses a styled Git status line: 🌿 marks a branch with an upstream, 🌱 a local-only branch, and 📍 a detached HEAD. Orange 📄 counts changed files, green ✓ means clean, blue ↑ counts commits ahead, and purple ↓ counts commits behind. Branch names are bold; local-only and detached labels are dim. Two different worktrees are labelled L and R. Very long lines fall back to plain text to stay within agterm's 512-byte limit.

## Limits

The watcher does not close sessions, change repositories, or modify agent configuration.

The watcher skips any session that already has an info line it did not write. This check is not atomic: another writer can update between the tree read and the write. A restart does not reclaim a still-visible line until it expires. Duplicate-process locking covers identical target sets, not overlapping sets; run only one watcher for a given session. A failed session info write is reported and skipped without stopping updates to other sessions. Each agterm CLI call can take up to ten seconds, so large or slow repositories and many sessions can delay updates. Polling uses no fetch and has no event-driven watcher or automatic startup yet.
