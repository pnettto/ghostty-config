# Ghostty config

One-way, copy-based deployment of my Ghostty preferences, ten Hawk themes, and tmux session policy.
No symlinks, background sync, deployment history, backups, or runtime state in
this repository. Requires Git and Python 3; no Python packages to install.

## Where to make changes

| To change… | Edit |
| --- | --- |
| Font size, spacing, transparency, or shared shortcuts | `config/common.ghostty` |
| macOS window restore or Option key behavior | `config/macos.ghostty` |
| Which theme is selected | `DEFAULT_THEME` in `setup.py` |
| A theme's text, cursor, selection, or ANSI colors | The matching file in `themes/` |
| How files are copied and included in Ghostty's config | `setup.py` (launched by `setup.sh`) |

Edit the checkout, not the deployed copies under `repo-managed/`. Run
`./setup.sh apply` and reload Ghostty to see your changes.

## First use

```sh
git clone https://github.com/pnettto/ghostty-config.git
cd ghostty-config
./setup.sh apply
```

The repository can live anywhere. Reload Ghostty afterward (Command+Shift+R
with this configuration on macOS); some options require restarting Ghostty.

## Update

```sh
git pull --ff-only
./setup.sh apply
```

Git operations are explicit: the installer never pulls, commits, or pushes.
To change the shared setup, edit the repository's source files, commit and push.
Nothing from the installed configuration is ever copied back into the repo.

## Unapply

```sh
./setup.sh unapply
```

Reload Ghostty. Only our exact optional include line and our dedicated
`repo-managed/` directory are removed. Existing settings and themes remain.
If apply created a previously nonexistent config file, unapply leaves it empty:
without keeping state, we deliberately do not guess whether it predated us.
Keep the config path unchanged between apply and unapply, or supply the original
path explicitly. Unapply before moving your Ghostty config directory.

## Boundaries

- Your existing Ghostty config is changed **only** by adding/removing this line:
  `config-file = ?/absolute/path/to/repo-managed/config.ghostty`.
- Your other config bytes and unrelated files are preserved, including themes.
- `repo-managed/` beside the selected config is reserved entirely for this tool.
  Apply replaces that folder; unapply deletes it. **Do not store local edits or
  preexisting files there.** There is no backup or merge mechanism.
- Configs and themes are ordinary copies. Removing or moving the checkout does
  not affect an applied setup.
- Repeating either command is safe under these ownership rules.
- There is no manifest, tracking database, or saved deployment state anywhere.
- Do not run deployment concurrently or while another program edits the config.

### Precedence (important)

Ghostty loads includes **after** the containing file, regardless of where the
include line appears. While applied, repo settings therefore win over conflicting
settings in that file. Unapply restores the original behavior. Keybindings and
other additive settings follow Ghostty's own merge rules.

Existing additional includes are preserved; their order can affect precedence.
This tool does not rewrite them or implement automatic local overrides.

## Paths and platforms

On macOS and Linux, the script discovers `config` or `config.ghostty` only in
`$XDG_CONFIG_HOME/ghostty/` (default `~/.config/ghostty/`). Apply and unapply
refuse destinations under `~/Library`, including paths reached through symlinks.
An older Ghostty config in `~/Library` is not migrated or removed and may still
affect the settings Ghostty loads.

If multiple configs exist, it stops rather than guessing. Specify the actual
entry-point file in that case, using the same option for both commands:

```sh
./setup.sh apply --config "$HOME/.config/ghostty/config.ghostty"
./setup.sh unapply --config "$HOME/.config/ghostty/config.ghostty"
```

Symlinked entry-point files or managed directories are refused. macOS-only
preferences are deployed only on macOS. Compositor support determines whether
Linux supports global shortcuts, blur, and the quick terminal; Linux deployment
is unit-tested, not tested on a live Linux desktop.

## Drop-down terminal (macOS)

Cmd+´ opens the quick terminal from the top, horizontally centered. On
[Ghostty 1.2 or newer](https://ghostty.org/docs/install/release-notes/1-2-0),
`50%,1200px` requests half the screen height and a 1200px starting width;
it is not a hard limit on manual resizing.

If it still opens full-width or off-center, run `./setup.sh apply` **on the
Mac**, then fully quit and reopen Ghostty rather than just reloading the config.
Check what the app is loading with `ghostty +show-config | grep '^quick-terminal-'`.
If the position and size are correct there but the old frame persists, macOS
may be [restoring the previous geometry](https://github.com/ghostty-org/ghostty/discussions/8419).
After saving your work, temporarily set `window-save-state = never` in
`config/macos.ghostty`, apply, and quit and reopen Ghostty. This also disables
restoration of ordinary windows; revert to `always` and apply again once the
quick terminal opens at the intended size.

## Shell keybindings

On macOS, Cmd+Up and Cmd+Down send `ESC [ 1 ; 9 A` and `ESC [ 1 ; 9 B`
to the shell. tmux forwards those exact bytes to the active pane. The companion `zsh-config` repo binds these sequences to substring
history search with match highlighting. This repo only configures the terminal's
key translation; shell widgets and startup files remain owned by `zsh-config`.
Without a matching shell binding, these shortcuts will not perform history search.

## tmux session behavior

`./setup.sh apply` copies `tmux/session-policy.conf` into `repo-managed/` and
prepends one `source-file` line to your tmux config. Later local settings can
override the policy. `unapply` removes the line and the deployed copy, preserving
other settings (a newly created config is left empty). Both commands detect
`~/.tmux.conf` or an existing XDG tmux config; use `--tmux-config PATH` on both
commands for a custom path or if more than one exists.

This takes effect when the next tmux server starts, in any terminal app. Closing
the last attached terminal ends the session **and its running programs**. To keep
it instead, press the tmux prefix (normally Ctrl-b), then `d`. Reconnect with
`tmux attach`. Once kept, that session stays persistent after you reconnect.
Extended keys are enabled so apps that request them, such as Pi, can distinguish
Shift+Enter from Enter without a custom Ghostty binding.
Mouse support is on by default: drag the border between panes to resize them.

On macOS, new Ghostty terminals start a fresh tmux session automatically. Install
tmux separately; if missing, Ghostty opens your login shell instead. Cmd+D and
Cmd+Shift+D split right and down inside tmux. Cmd+Option+Shift+Left/Right switches to
the previous/next tmux window (tab). Cmd+Shift+Arrow focuses a pane in any
direction. Cmd+Option+Arrow swaps the active pane with its neighbor in that
direction; at the edge it does nothing. Cmd+Option+Shift+Up/Down still swaps panes vertically.

For a three-pane layout, Ctrl+Option+Cmd+Up promotes the active pane to a
full-height column. Down puts a full-height pane below its immediate left
neighbor (right neighbor at the left edge). If that neighbor is already a
stack, Down tucks the pane beside its bottom pane instead. Other stacks don't affect the move.
Left/Right swaps adjacent columns in the focused pane’s nearest horizontal
split and evens their widths. A column containing stacked panes moves as a
unit, so a stack elsewhere never makes the focused column jump to the edge.
Down and Left/Right use Python 3 and tmux JSON layouts (tested on tmux 3.8).
At the edge it does nothing. Focus follows the active pane. The status bar is hidden by default.
Cmd+Option+Shift+N toggles it for the current tmux session. Existing tabs are not converted.
If tmux was already running before apply, reload its config in that server
(e.g. `tmux source-file ~/.tmux.conf`) before using the shortcuts.

### tmux theme picker

Press **prefix → Shift+T**, then **1–6**: Studio (default, slate and gold),
Graphite, Matcha, Ember, After Hours, or Rice Paper. The choice updates pane
borders and status-bar colors across the current server, without changing
Ghostty’s background or making a hidden status bar visible. The picker saves
your choice in `${XDG_STATE_HOME:-~/.local/state}/ghostty-config/tmux-theme`.
In the same picker, press **h** for a heavy divider or **d** for a
double line (default). This choice is independent of the colors and saved alongside the
theme in `tmux-border`. New servers and config reloads restore both choices;
`unapply` leaves these preferences alone.

## What `apply` installs

```text
<Ghostty config directory>/
├── config or config.ghostty       Your existing file, with one optional include
└── repo-managed/
    ├── config.ghostty             Generated entry point; selects the theme
    ├── theme.sh                   tmux theme picker helper
    ├── session-policy.conf        Sourced by the tmux config
    ├── common.ghostty             Shared settings, copied from the repo
    ├── macos.ghostty              Copied only on macOS
    └── themes/                    Copies of the Hawk themes
```

The generated entry point selects `Hawk Gruvbox Dark` by absolute path and
includes `common.ghostty`, then `macos.ghostty` on macOS. Ghostty's normal theme
directory is untouched.

## Checks

```sh
python3 -B -m unittest discover -s tests -v
```

Tests use temporary directories, not your live Ghostty config. To validate a
deployed config with Ghostty:

```sh
ghostty +validate-config --config-file="/path/to/repo-managed/config.ghostty"
```
