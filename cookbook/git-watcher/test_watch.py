#!/usr/bin/env python3
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import mock_open, patch

spec = importlib.util.spec_from_file_location('watch', Path(__file__).with_name('watch.py'))
watch = importlib.util.module_from_spec(spec)
spec.loader.exec_module(watch)


class WatchTest(unittest.TestCase):
    def test_transient_tree_failure_is_retried(self):
        windows = json.dumps({'result': {'windows': []}})
        with patch.object(sys, 'argv', ['watch.py', '--all']), \
                patch('builtins.open', mock_open()), \
                patch.object(watch.fcntl, 'flock'), \
                patch.object(watch, 'call', side_effect=[subprocess.TimeoutExpired('agtermctl', 10), windows]) as call, \
                patch.object(watch.time, 'sleep', side_effect=[None, KeyboardInterrupt]), \
                patch('sys.stderr'):
            with self.assertRaises(KeyboardInterrupt):
                watch.main()
        self.assertEqual(call.call_count, 2)

    def test_failed_session_write_does_not_stop_other_sessions(self):
        windows = {'result': {'windows': [{'id': 'window', 'open': True}]}}
        tree = {'result': {'tree': {'workspaces': [{'sessions': [
            {'id': 'gone', 'cwd': '/repo'}, {'id': 'remaining', 'cwd': '/repo'}
        ]}]}}}
        writes = []

        def call(args):
            if args[1:3] == ['window', 'list']:
                return json.dumps(windows)
            if args[1] == 'tree':
                return json.dumps(tree)
            sid = args[args.index('--target') + 1]
            writes.append(sid)
            if sid == 'GONE':
                raise subprocess.CalledProcessError(1, args)
            return ''

        with patch.object(sys, 'argv', ['watch.py', '--all', '--once']), \
                patch('builtins.open', mock_open()), \
                patch.object(watch.fcntl, 'flock'), \
                patch.object(watch, 'call', side_effect=call), \
                patch.object(watch, 'summaries', return_value=('status', [])), \
                patch('sys.stderr'):
            watch.main()
        self.assertEqual(writes, ['GONE', 'REMAINING'])

    def test_real_git_tracks_worktree_edits_and_detached_head(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*args):
                return subprocess.run(['git', '-C', d, *args], check=True, capture_output=True, text=True).stdout
            git('init', '-q')
            git('config', 'user.name', 'Test')
            git('config', 'user.email', 'test@example.invalid')
            Path(d, 'tracked').write_text('original')
            git('add', 'tracked')
            git('commit', '-qm', 'initial')
            self.assertIn('✓ local only', watch.status(d)[1])
            Path(d, 'new\nfile').write_text('new')
            self.assertIn('📄 1', watch.status(d)[1])
            git('checkout', '--detach', '-q')
            self.assertIn('detached 📄 1', watch.status(d)[1])

    def test_two_panes_deduplicate_and_show_distinct_roots(self):
        with patch.object(watch, 'status', side_effect=lambda cwd: (cwd, cwd + ' ✓')):
            line, options = watch.summaries({'cwd': '/a', 'split': True, 'splitCwd': '/a'})
            self.assertEqual(line, '🌿 **/a** ^[✓](color: "green")')
            self.assertEqual(options, ['--markdown'])
            line, options = watch.summaries({'cwd': '/a', 'split': True, 'splitCwd': '/b'})
            self.assertEqual(line, 'L a: 🌿 **/a** ^[✓](color: "green") | '
                                   'R b: 🌿 **/b** ^[✓](color: "green")')

    def test_icons_color_and_safe_names(self):
        self.assertEqual(watch.colorize('feat_test 📄 2 ↑1 local only'),
                         '🌱 **feat\\_test** ^[📄 2](color: "orange") '
                         '^[↑1](color: "blue") ^[local only](dim: true)')
        self.assertTrue(watch.colorize('abc detached ✓').startswith('📍 **abc**'))

    def test_byte_limit(self):
        self.assertLessEqual(len(watch.clip('界' * 300).encode()), 512)


if __name__ == '__main__':
    unittest.main()
