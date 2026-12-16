# agterm Git watcher prototype

A standalone, agent-independent polling experiment. It uses `agtermctl` and Git to display branch and worktree status for selected local agterm sessions. It is not installed and does not change agterm or agent configuration.

Run it from this checkout with Python 3 and `agtermctl` on PATH:

```sh
python3 prototypes/agterm-git-watcher/watch.py --all --interval 5
```

Or use one or more full session IDs from `agtermctl tree --json`:

```sh
python3 prototypes/agterm-git-watcher/watch.py --target SESSION_UUID --interval 5
```

Repeat `--target` for more sessions. `--once` performs a single scan. If needed, use `--socket PATH` and set `AGTERMCTL` to the binary path. Stop with Ctrl-C; its lines expire after three polling intervals (at least 15 seconds).

The watcher scans open windows, reads each primary and split pane's reported directory, deduplicates worktrees within a session, and uses `git status --porcelain=v2`. Updates include uncommitted files and locally known upstream divergence. A hidden split participates when agterm reports its directory. Scratch and remote panes are excluded. Agterm may report a stale directory if shell integration is not reporting changes.

The sidebar uses the multi-agent recipe's styled line: 🌿 marks a branch with an upstream, 🌱 a local-only branch, and 📍 a detached HEAD. Orange 📄 counts changed files, green ✓ means clean, blue ↑ counts commits ahead, and purple ↓ counts commits behind. Branch names are bold; local-only and detached labels are dim. Two different worktrees are labelled L and R. Very long lines fall back to plain text to stay within agterm's 512-byte limit.

The watcher skips any session that already has an info line it did not write. Disable other writers for sessions you want it to manage, including the multi-agent Git info hooks. This check is not atomic: another writer can update between the tree read and the write. A restart does not reclaim a still-visible line until it expires. Duplicate-process locking covers identical target sets, not overlapping sets; run only one watcher for a given session. A Git read can take up to three seconds per command and worktree, so large or slow repositories and many sessions can delay updates. Polling uses no fetch and has no event-driven watcher or automatic startup yet.

Run checks with `python3 prototypes/agterm-git-watcher/test_watch.py`.
