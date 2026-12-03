import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("setup", Path(__file__).parents[1] / "setup.py")
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class DeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ghostty test ")
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name) / "config.ghostty"

    def test_roundtrip_preserves_bytes_and_unrelated_files(self):
        for original in (b"", b"font-size = 19", b"# local\r\nfont-size = 19\r\n"):
            with self.subTest(original=original):
                self.config.write_bytes(original)
                other = self.config.parent / "themes/my-theme"
                other.parent.mkdir(exist_ok=True)
                other.write_text("untouched")
                managed = setup.deploy("apply", self.config)
                first = self.config.read_bytes()
                setup.deploy("apply", self.config)
                self.assertEqual(self.config.read_bytes(), first)
                self.assertTrue(first.endswith(original))
                self.assertFalse((managed / "common.ghostty").is_symlink())
                (managed / "stale").touch()
                setup.deploy("apply", self.config)
                self.assertFalse((managed / "stale").exists())
                setup.deploy("unapply", self.config)
                setup.deploy("unapply", self.config)
                self.assertEqual(self.config.read_bytes(), original)
                self.assertFalse(managed.exists())
                self.assertEqual(other.read_text(), "untouched")

    def test_tmux_roundtrip(self):
        tmux = self.config.parent / "tmux config"
        original = b"# local\r\nset -g mouse on"
        tmux.write_bytes(original)
        for _ in range(2):
            managed = setup.deploy("apply", self.config, tmux_config=tmux)
            policy = managed / "session-policy.conf"
            self.assertTrue(policy.read_bytes().endswith((setup.ROOT / "tmux/session-policy.conf").read_bytes()))
            self.assertTrue((managed / "theme.sh").is_file())
            self.assertEqual(tmux.read_bytes(), f"source-file '{policy}'\n".encode() + original)
        for _ in range(2):
            setup.deploy("unapply", self.config, tmux_config=tmux)
            self.assertEqual(tmux.read_bytes(), original)
            self.assertFalse(policy.exists())

    def test_invalid_tmux_path_refused_before_apply(self):
        link = self.config.parent / '.tmux.conf'
        link.symlink_to(self.config)
        for path in [link, self.config, self.config.parent / 'repo-managed/tmux.conf']:
            with self.assertRaises(ValueError):
                setup.deploy('apply', self.config, tmux_config=path)
            self.assertFalse(self.config.exists())

    def test_library_never_selected_or_written(self):
        home = self.config.parent
        library = home / 'Library'
        old = library / 'Application Support/com.mitchellh.ghostty/config'
        old.parent.mkdir(parents=True)
        old.write_text('leave alone')
        alias = home / 'alias'
        alias.symlink_to(old.parent, target_is_directory=True)
        with patch.object(Path, 'home', return_value=home), patch.dict(setup.os.environ, XDG_CONFIG_HOME=''):
            self.assertEqual(setup.default_config(), home / '.config/ghostty/config.ghostty')
            for action in ('apply', 'unapply'):
                for ghost, tmux in [(old, None), (alias / 'config', None), (self.config, old)]:
                    with self.assertRaisesRegex(ValueError, 'Library'):
                        setup.deploy(action, ghost, tmux_config=tmux)
        self.assertEqual(old.read_text(), 'leave alone')
        self.assertFalse(self.config.exists())

    def test_missing_config(self):
        setup.deploy("unapply", self.config)
        self.assertFalse(self.config.exists())
        setup.deploy("apply", self.config)
        setup.deploy("unapply", self.config)
        self.assertEqual(self.config.read_bytes(), b"")

    def test_symlinks_refused(self):
        target = self.config.parent / "original"
        target.write_text("untouched")
        self.config.symlink_to(target)
        with self.assertRaises(ValueError):
            setup.deploy("apply", self.config)
        self.assertEqual(target.read_text(), "untouched")
        self.config.unlink()
        (self.config.parent / "repo-managed").symlink_to(self.config.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            setup.deploy("unapply", self.config)

    def test_macos_deploys_shell_history_keybindings(self):
        managed = setup.deploy("apply", self.config, platform="darwin")
        self.assertIn("config-file = macos.ghostty", (managed / "config.ghostty").read_text())
        macos = (managed / "macos.ghostty").read_text()
        self.assertIn(r"keybind = super+up=text:\x1b[1;9A", macos.splitlines())
        self.assertIn(r"keybind = super+down=text:\x1b[1;9B", macos.splitlines())

    def test_macos_tmux_startup_and_shortcuts(self):
        import shlex
        import subprocess
        managed = setup.deploy('apply', self.config, platform='darwin',
                               tmux_config=self.config.parent / '.tmux.conf')
        lines = (managed / 'macos.ghostty').read_text().splitlines()
        command, = [line.removeprefix('command = ') for line in lines if line.startswith('command = ')]
        stub = self.config.parent / 'tmux'
        stub.write_text('#!/bin/sh\nprintf "%s" "$1"')
        stub.chmod(0o755)
        result = subprocess.check_output(shlex.split(command), env={'PATH': str(stub.parent)})
        self.assertEqual(result, b'new-session')
        policy = (managed / 'session-policy.conf').read_text()
        keys = ['super+d', 'super+shift+d'] + [f'super+alt+shift+{d}' for d in ('left', 'right', 'up', 'down')]
        keys += [f'super+shift+{d}' for d in ('left', 'right', 'up', 'down')]
        keys.append("super+alt+shift+n")
        for idx, final in [(11, 'A'), (12, 'B')]:
            self.assertIn(fr'set -s user-keys[{idx}] "\e[1;9{final}"', policy.splitlines())
            raw = f'\x1b[1;9{final}'.encode().hex(' ')
            self.assertIn(f'bind -n User{idx} send-keys -H {raw}', policy.splitlines())
        self.assertIn("set-option -s extended-keys on", policy.splitlines())
        self.assertIn("set-option -g status off", policy.splitlines())
        self.assertIn("bind -n User10 set-option status", policy.splitlines())
        self.assertIn("bind -n User2 previous-window", policy.splitlines())
        self.assertIn("bind -n User3 next-window", policy.splitlines())
        for i, direction in enumerate("LRUD", 6):
            self.assertIn(f"bind -n User{i} select-pane -{direction}", policy.splitlines())
        for i, direction, edge in [(13, 'left', 'left'), (14, 'right', 'right'),
                                   (4, 'up', 'top'), (5, 'down', 'bottom')]:
            self.assertIn(fr'keybind = super+alt+{direction}=text:\x1b[{9000+i}~', lines)
            self.assertIn(fr'set -s user-keys[{i}] "\e[{9000+i}~"', policy.splitlines())
            self.assertIn(f"bind -n User{i} if-shell -F '#{{!=:#{{pane_at_{edge}}},1}}' "
                          f"'swap-pane -d -t \"{{{direction}-of}}\"'", policy.splitlines())
        for i, key in enumerate(keys):
            self.assertIn(fr'keybind = {key}=text:\x1b[{9000+i}~', lines)
            self.assertIn(fr'set -s user-keys[{i}] "\e[{9000+i}~"', policy)
            self.assertIn(f'bind -n User{i} ', policy)

    def test_deploys_half_screen_quick_terminal_with_swedish_shortcut(self):
        managed = setup.deploy("apply", self.config, platform="darwin")
        common = (managed / "common.ghostty").read_text().splitlines()
        self.assertIn("keybind = global:super+equal=toggle_quick_terminal", common)
        self.assertNotIn("keybind = global:super+zero=toggle_quick_terminal", common)
        self.assertIn("quick-terminal-position = top", common)
        self.assertIn("quick-terminal-size = 50%,1200px", common)

    def test_unapply_preserves_other_includes(self):
        local_include = b"config-file = ?local.ghostty\n"
        self.config.write_bytes(local_include)
        setup.deploy("apply", self.config)
        setup.deploy("unapply", self.config)
        self.assertEqual(self.config.read_bytes(), local_include)

    def test_macos_entry_loads_shared_then_platform_settings(self):
        managed = setup.deploy("apply", self.config, platform="darwin")
        entry_lines = (managed / "config.ghostty").read_text().splitlines()
        theme = managed / "themes" / setup.DEFAULT_THEME
        self.assertTrue(theme.is_file())
        self.assertEqual(entry_lines, [
            f"theme = {theme}",
            "config-file = common.ghostty",
            "config-file = macos.ghostty",
        ])
        self.assertTrue((managed / "macos.ghostty").is_file())

    def test_linux_omits_macos_settings(self):
        managed = setup.deploy("apply", self.config, platform="linux")
        self.assertNotIn("macos", (managed / "config.ghostty").read_text())
        self.assertFalse((managed / "macos.ghostty").exists())


if __name__ == "__main__":
    unittest.main()
