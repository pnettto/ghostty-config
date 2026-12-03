"""Move one slot in the nearest horizontal split (tmux JSON layout v2)."""
import json
import shutil
import subprocess
import sys


def move(node, pane, step):
    """Return (contains pane, handled); a row edge must not wrap outward."""
    if node['t'] == 'p':
        return node['I'] == pane, False
    children = node['c']
    for i, child in enumerate(children):
        found, handled = move(child, pane, step)
        if not found:
            continue
        if handled or node['t'] != 'h':
            return True, handled
        j = i + step
        if 0 <= j < len(children):
            children[i], children[j] = children[j], children[i]
            fit(node, node['x'], node['w'])
        return True, True
    return False, False


def down_target(root, pane):
    """For a full-height column, find the adjoining column's lower corner."""
    columns = root.get('c', [])
    for i, column in enumerate(columns):
        if root['t'] != 'h' or column.get('I') != pane or len(columns) < 2:
            continue
        neighbor = columns[i - 1 if i else 1]
        if neighbor['t'] == 'p':
            return '-v', neighbor['I']  # Create a stack with the neighbor above.
        while neighbor['t'] != 'p':
            last = neighbor['t'] == 'v' or i > 0
            neighbor = neighbor['c'][-1 if last else 0]
        return ('-h' if i else '-hb'), neighbor['I']
    return None


def fit(node, x, width):
    node.update(x=x, w=width)
    children = node.get('c', [])
    if node['t'] == 'h':
        base, extra = divmod(width - len(children) + 1, len(children))
        for i, child in enumerate(children):
            w = base + (i < extra)
            if w < 1:
                raise ValueError('not enough space to balance columns')
            fit(child, x, w)
            x += w + 1
    else:
        for child in children:
            fit(child, x, width)


if __name__ == '__main__':
    pane, direction = sys.argv[1:]
    # Ghostty can launch Homebrew tmux by absolute path without putting
    # Homebrew on the server's PATH. Match its macOS startup fallbacks.
    tmux = next((path for name in ('tmux', '/opt/homebrew/bin/tmux', '/usr/local/bin/tmux')
                 if (path := shutil.which(name))), None)
    if not tmux:
        sys.exit('Cannot find tmux on PATH or in either Homebrew prefix.')
    raw = subprocess.check_output([tmux, 'display', '-p', '-t', pane, '#{window_layout}'], text=True)
    if not raw.startswith('{'):
        sys.exit('Column moves require tmux with JSON layout support (tested on 3.8).')
    layout = json.loads(raw)
    if direction == 'down':
        target = down_target(layout['L'], pane)
        if target:
            flag, dest = target
            subprocess.run([tmux, 'move-pane', flag, '-s', pane, '-t', dest], check=True)
        sys.exit(0)
    before = json.dumps(layout)
    move(layout['L'], pane, {'left': -1, 'right': 1}[direction])
    if json.dumps(layout) != before:
        subprocess.run([tmux, 'select-layout', '-t', pane, json.dumps(layout, separators=(',', ':'))], check=True)
