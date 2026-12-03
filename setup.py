#!/usr/bin/env python3
"""One-way deployment. Only our include line and dedicated directory are managed."""
import argparse
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent
CONFIG_NAMES = ("config", "config.ghostty")
MANAGED_DIR = "repo-managed"
MANAGED_ENTRY = "config.ghostty"
DEFAULT_THEME = "Hawk Gruvbox Dark"


def config_search_dirs():
    xdg_home = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return [xdg_home / "ghostty"]


def refuse_library(path):
    library = (Path.home() / "Library").resolve()
    target = path.resolve()
    for parent in (target, *target.parents):
        if parent == library or (library.exists() and parent.exists() and parent.samefile(library)):
            raise ValueError(f"Refusing destination under ~/Library: {path}")


def default_config():
    """Use the sole existing config, or the preferred path for a new one."""
    folders = config_search_dirs()
    candidates = [folder / name for folder in folders for name in CONFIG_NAMES]
    existing = [path for path in candidates if path.exists()]
    if len(existing) > 1:
        raise ValueError("Multiple Ghostty configs found; choose one with --config PATH.")
    return existing[0] if existing else folders[0] / MANAGED_ENTRY


def default_tmux_config():
    home = Path.home()
    xdg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    candidates = [home / ".tmux.conf", xdg / "tmux/tmux.conf", home / ".config/tmux/tmux.conf"]
    existing = [p for p in dict.fromkeys(candidates) if p.exists() or p.is_symlink()]
    if len(existing) > 1:
        raise ValueError("Multiple tmux configs found; choose one with --tmux-config PATH.")
    return existing[0] if existing else candidates[0]


def install_managed_files(managed, platform):
    """Replace the reserved directory with copies and a generated entry point."""
    if managed.exists():
        shutil.rmtree(managed)
    managed.mkdir(parents=True)

    themes = managed / "themes"
    shutil.copytree(ROOT / "themes", themes)
    config_files = ["common.ghostty"]
    if platform == "darwin":
        config_files.append("macos.ghostty")

    # Ghostty resolves the includes relative to the generated entry point.
    lines = [f"theme = {themes / DEFAULT_THEME}"]
    for name in config_files:
        shutil.copyfile(ROOT / "config" / name, managed / name)
        lines.append(f"config-file = {name}")
    (managed / MANAGED_ENTRY).write_text("\n".join(lines) + "\n")


def update_include(config, original, include, *, apply):
    """Add or remove the exact include line without reformatting local settings."""
    lines = original.splitlines(keepends=True)
    if apply:
        if include not in lines:
            # Prepending also preserves an existing file without a final newline.
            config.write_bytes(include + original)
        return

    remaining = b"".join(line for line in lines if line != include)
    if remaining != original:
        config.write_bytes(remaining)


def deploy(action, config, platform=None, tmux_config=None):
    # Make the include absolute without following symlinks before the safety check.
    config = Path(os.path.abspath(config.expanduser()))
    managed = config.parent / MANAGED_DIR
    refuse_library(config)
    refuse_library(managed)
    if config.is_symlink() or managed.is_symlink():
        raise ValueError("Refusing symlinked config or managed directory.")
    if any(char in str(managed) for char in ('\n', '\r', '"')):
        raise ValueError("Unsupported characters in config path.")

    # Read the local config before replacing the managed files.
    original = config.read_bytes() if config.exists() else b""
    include = f"config-file = ?{managed / MANAGED_ENTRY}\n".encode()
    if tmux_config is not None:
        tmux_config = Path(os.path.abspath(tmux_config.expanduser()))
        refuse_library(tmux_config)
        if (tmux_config.is_symlink() or tmux_config.resolve() == config.resolve()
                or managed.resolve() in tmux_config.resolve().parents
                or tmux_config.resolve() == managed.resolve()):
            raise ValueError("Refusing symlinked or overlapping tmux config.")
        if any(c in str(managed) for c in "'*?[]\\\\"):
            raise ValueError("Unsupported characters in tmux source path.")
        tmux_original = tmux_config.read_bytes() if tmux_config.exists() else b""
        policy = managed / "session-policy.conf"
        tmux_include = f"source-file '{policy}'\n".encode()
    if action == "apply":
        install_managed_files(managed, platform or sys.platform)
        if tmux_config is not None:
            shutil.copyfile(ROOT / "tmux/theme.sh", managed / "theme.sh")
            shutil.copyfile(ROOT / 'tmux/move-column.py', managed / 'move-column.py')
            policy.write_text(f"set-environment -g GHOSTTY_TMUX_MOVE '{managed / 'move-column.py'}'\n"
                              f"set-environment -g GHOSTTY_TMUX_THEME_HELPER '{managed / 'theme.sh'}'\n"
                              + (ROOT / "tmux/session-policy.conf").read_text())
            tmux_config.parent.mkdir(parents=True, exist_ok=True)
            update_include(tmux_config, tmux_original, tmux_include, apply=True)
        update_include(config, original, include, apply=True)
    else:
        if tmux_config is not None:
            update_include(tmux_config, tmux_original, tmux_include, apply=False)
        update_include(config, original, include, apply=False)
        if managed.exists():
            shutil.rmtree(managed)
    return managed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("apply", "unapply"))
    parser.add_argument("--config", type=Path, help="Ghostty config file (otherwise auto-detected)")
    parser.add_argument("--tmux-config", type=Path, help="tmux config file (otherwise auto-detected)")
    args = parser.parse_args()
    try:
        config = args.config if args.config is not None else default_config()
        tmux_config = args.tmux_config or default_tmux_config()
        managed = deploy(args.action, config, tmux_config=tmux_config)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Error: {error}\n")
    print(f"{args.action}: {config}\ntmux: {tmux_config}\nManaged directory: {managed}\nReload Ghostty to apply the change.")


if __name__ == "__main__":
    main()
