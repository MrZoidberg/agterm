#!/usr/bin/env python3
"""Prototype: poll selected agterm sessions and publish their Git status."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def call(args, timeout=10):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=timeout).stdout


def status(cwd):
    try:
        root = call(['git', '-C', cwd, 'rev-parse', '--show-toplevel']).strip()
        records = call(['git', '--no-optional-locks', '-C', root, 'status', '--porcelain=v2',
                        '--branch', '--untracked-files=all', '-z']).split('\0')
    except (OSError, subprocess.SubprocessError):
        return None
    headers, changed = {}, 0
    it = iter(records)
    for row in it:
        if row.startswith('# '):
            key, _, value = row[2:].partition(' ')
            headers[key] = value
        elif row.startswith(('1 ', '2 ', 'u ', '? ')):
            changed += 1
            if row.startswith('2 '):
                next(it, None)
    head = headers.get('branch.head', '?')
    detached = head == '(detached)'
    if detached:
        head = headers.get('branch.oid', '?')[:7] + ' detached'
    head = ''.join(c for c in head if c.isprintable())[:80]
    line = f'{head} ' + (f'📄 {changed}' if changed else '✓')
    if 'branch.ab' in headers:
        ahead, behind = headers['branch.ab'].split()
        if int(ahead):
            line += f' ↑{int(ahead)}'
        if int(behind):
            line += f' ↓{abs(int(behind))}'
    if not detached and 'branch.upstream' not in headers:
        line += ' local only'
    return os.path.realpath(root), line


def escape(text):
    return re.sub(r'([\\`*_\[\]{}()<>#+!|~^&.\-])', r'\\\1', text)


def colorize(line):
    head, _, tail = line.partition(' ')
    icon = '📍' if tail.startswith('detached ') else '🌱' if tail.endswith('local only') else '🌿'
    result = f'{icon} **{escape(head)}** '
    colors = {'✓': 'green', '📄': 'orange', '↑': 'blue', '↓': 'purple'}
    for token in re.split(r'(✓|📄 \d+|↑\d+|↓\d+|local only|detached)', tail):
        if not token:
            continue
        if token[0] in colors:
            result += f'^[{token}](color: "{colors[token[0]]}")'
        elif token in {'local only', 'detached'}:
            result += f'^[{token}](dim: true)'
        else:
            result += escape(token)
    return result


def summaries(node):
    panes = [('L', node.get('cwd'))]
    if node.get('hasSplit') or node.get('split'):
        panes.append(('R', node.get('splitCwd')))
    roots = {}
    for role, cwd in panes:
        if not cwd:
            continue
        result = status(cwd)
        if result:
            root, line = result
            roots.setdefault(root, [[], line])[0].append(role)
    if not roots:
        return '', []
    plain, styled = [], []
    for root, (roles, line) in roots.items():
        prefix = f'{"/".join(roles)} {Path(root).name}: ' if len(roots) > 1 else ''
        plain.append(prefix + line)
        styled.append(escape(prefix) + colorize(line))
    markup = ' | '.join(styled)
    return (markup, ['--markdown']) if len(markup.encode()) <= 512 else (clip(' | '.join(plain)), [])


def clip(value):
    value = ''.join(c for c in value if c.isprintable())
    encoded = value.encode()
    return value if len(encoded) <= 512 else encoded[:509].decode(errors='ignore') + '…'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    select = parser.add_mutually_exclusive_group(required=True)
    select.add_argument('--target', action='append', help='Full session UUID; repeatable')
    select.add_argument('--all', action='store_true', help='Watch every local session')
    parser.add_argument('--interval', type=float, default=5)
    parser.add_argument('--socket', default=os.environ.get('AGTERM_SOCKET'))
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    if args.interval < 1:
        parser.error('--interval must be at least 1 second')
    ctl = [os.environ.get('AGTERMCTL', 'agtermctl')]
    sock = ['--socket', args.socket] if args.socket else []
    targets = {s.upper() for s in (args.target or [])}
    key = hashlib.sha256((str(args.socket) + '\0' + ('all' if args.all else ','.join(sorted(targets)))).encode()).hexdigest()
    lock = open(Path(tempfile.gettempdir()) / ('agterm-git-watch-' + key + '.lock'), 'a')  # noqa: SIM115
    for attempt in range(6):
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            if attempt == 5:
                sys.exit('A watcher for these targets is already running.')
            time.sleep(1)
    owned = {}
    while True:
        try:
            windows = json.loads(call(ctl + ['window', 'list', '--json'] + sock))['result']['windows']
            for window in windows:
                if not window.get('open'):
                    continue
                tree = json.loads(call(ctl + ['tree', '--json', '--window', window['id']] + sock))['result']['tree']
                for workspace in tree['workspaces']:
                    for node in workspace['sessions']:
                        sid = node['id'].upper()
                        if (not args.all and sid not in targets) or node.get('remoteHost') or node.get('replica'):
                            continue
                        current = node.get('info')
                        if current and current != owned.get(sid):
                            print(f'{sid}: info line already in use; skipping', file=sys.stderr)
                            owned.pop(sid, None)
                            continue
                        line, options = summaries(node)
                        if line:
                            # Expiry limits stale lines if the watcher stops unexpectedly.
                            try:
                                call(ctl + ['session', 'info', line, *options, '--hide-after', str(max(15, int(args.interval * 3))),
                                            '--target', sid] + sock)
                            except (OSError, subprocess.SubprocessError) as exc:
                                print(f'{sid}: session info update failed; skipping: {exc}', file=sys.stderr)
                                owned.pop(sid, None)
                                continue
                            owned[sid] = line
                        elif current and current == owned.get(sid):
                            try:
                                call(ctl + ['session', 'info', '--clear', '--target', sid] + sock)
                            except (OSError, subprocess.SubprocessError) as exc:
                                print(f'{sid}: session info clear failed; skipping: {exc}', file=sys.stderr)
                                owned.pop(sid, None)
                                continue
                            owned.pop(sid, None)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            print(f'watch: {exc}', file=sys.stderr)
            return
        if args.once:
            return
        time.sleep(args.interval)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
