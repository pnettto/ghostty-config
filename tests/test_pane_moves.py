from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


@unittest.skipUnless(shutil.which('tmux'), 'tmux not installed')
class PaneMoveTests(unittest.TestCase):
    def test_horizontal_moves(self):
        with tempfile.TemporaryDirectory() as directory:
            def tmux(*args):
                return subprocess.check_output(['tmux', '-S', directory + '/socket', *args], text=True).strip()

            def press(key):
                # Run the installed binding body on the isolated server.
                binding = tmux('list-keys', '-T', 'root', key).split(key, 1)[1]
                commands = Path(directory) / 'press.conf'
                commands.write_text(binding.strip() + '\n')
                tmux('source-file', str(commands))

            def check_row(order):
                rows = tmux('list-panes', '-F', '#{pane_left} #{pane_id} #{pane_width}').splitlines()
                panes = sorted((int(x), p, int(w)) for x, p, w in (r.split() for r in rows))
                self.assertEqual([p for _, p, _ in panes], order)
                widths = [w for _, _, w in panes]
                self.assertLessEqual(max(widths) - min(widths), 2)
                self.assertEqual(tmux('display', '-p', '#{pane_id}'), a)

            tmux('-f', '/dev/null', 'new-session', '-d', '-x', '120', '-y', '40', 'sleep 60')
            try:
                tmux('setenv', '-g', 'GHOSTTY_TMUX_THEME_HELPER', '/dev/null')
                policy = Path(__file__).resolve().parents[1] / 'tmux/session-policy.conf'
                # macOS GUI sessions may not have Homebrew on PATH.
                if shutil.which('tmux') in ('/opt/homebrew/bin/tmux', '/usr/local/bin/tmux'):
                    tmux('setenv', '-g', 'PATH', '/usr/bin:/bin')
                tmux('setenv', '-g', 'GHOSTTY_TMUX_MOVE', str(policy.with_name('move-column.py')))
                tmux('source-file', str(policy), ';', 'set', '-g', 'destroy-unattached', 'off')
                pi = tmux('display', '-p', '#{pane_id}')
                a = tmux('splitw', '-hP', '-F', '#{pane_id}', 'sleep 60')
                b = tmux('splitw', '-hP', '-F', '#{pane_id}', 'sleep 60')
                tmux('selectp', '-t', a)
                press('User17'); check_row([a, pi, b])
                press('User17'); check_row([a, pi, b])
                press('User18'); check_row([pi, a, b])
                press('User18'); check_row([pi, b, a])
                # Screenshot: [pi/C] | b | a. Move a one slot, not to the edge.
                # Start with pi | c | b | a. Down should put c below pi.
                c = tmux('splitw', '-hP', '-t', pi, '-F', '#{pane_id}', 'sleep 60')
                press('User16')
                self.assertEqual(tmux('display', '-p', '#{pane_id} #{pane_at_left}#{pane_at_top}#{pane_at_bottom}'), c + ' 101')
                self.assertEqual(tmux('display', '-p', '-t', pi, '#{pane_at_left}#{pane_at_top}#{pane_at_bottom}'), '110')
                # Add a full column between b and a: [pi/c] | b | d | a.
                # Down on d must stack it under b, ignoring the distant stack.
                d = tmux('splitw', '-hP', '-t', b, '-F', '#{pane_id}', 'sleep 60')
                press('User16')
                self.assertEqual(tmux('display', '-p', '#{pane_id} #{pane_at_bottom}#{pane_at_top}'), d + ' 10')
                self.assertEqual(tmux('display', '-p', '-t', b, '#{pane_left} #{pane_width}'),
                                 tmux('display', '-p', '-t', d, '#{pane_left} #{pane_width}'))
                self.assertEqual(tmux('display', '-p', '-t', a, '#{pane_at_top}#{pane_at_bottom}'), '11')
                tmux('kill-pane', '-t', d)
                tmux('selectp', '-t', c)
                layout = tmux('display', '-p', '#{window_layout}')
                press('User16')
                self.assertEqual(tmux('display', '-p', '#{window_layout}'), layout)
                tmux('selectp', '-t', a)
                press('User17')
                def geometry(p):
                    return tuple(map(int, tmux('display', '-p', '-t', p, '#{pane_left} #{pane_width}').split()))
                self.assertEqual(geometry(pi), geometry(c))
                columns = list(map(geometry, (pi, a, b)))
                self.assertEqual(columns, sorted(columns))
                self.assertLessEqual(max(w for _, w in columns) - min(w for _, w in columns), 1)
                self.assertEqual(tmux('display', '-p', '#{pane_id}'), a)
                press('User17')
                self.assertLess(geometry(a)[0], geometry(pi)[0])
                self.assertEqual(geometry(pi), geometry(c))
                press('User18'); press('User18')
                tmux('kill-pane', '-t', c)
                # Stack pi and b; crossing the stack must not flatten it.
                tmux('move-pane', '-v', '-s', b, '-t', pi)
                tmux('selectp', '-t', a)
                press('User17')
                self.assertEqual(tmux('display', '-p', '#{pane_id} #{pane_at_left}#{pane_at_top}#{pane_at_bottom}'), a + ' 111')
                self.assertEqual(tmux('display', '-p', '-t', b, '#{pane_left}'), tmux('display', '-p', '-t', pi, '#{pane_left}'))
                # Leftmost of two columns falls back to stacking under the right.
                tmux('kill-pane', '-t', b)
                press('User16')
                self.assertEqual(tmux('display', '-p', '#{pane_id} #{pane_at_top}#{pane_at_bottom}'), a + ' 01')
                self.assertEqual(tmux('display', '-p', '-t', pi, '#{pane_at_top}#{pane_at_bottom}'), '10')
            finally:
                tmux('kill-server')
