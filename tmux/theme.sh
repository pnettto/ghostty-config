#!/bin/sh
# Called by tmux run-shell; its TMUX environment selects the current server.
set -eu
# Ghostty may have launched Homebrew's tmux by absolute path. Its server
# then inherits a PATH without Homebrew; extend only this helper's lookup.
export PATH="${PATH:+$PATH:}/opt/homebrew/bin:/usr/local/bin"
state_dir=${XDG_STATE_HOME:-"$HOME/.local/state"}/ghostty-config
state=$state_dir/tmux-theme
mode=${1:-restore}
save_choice() {
    umask 077
    mkdir -p "$state_dir"
    tmp=$(mktemp "$1.XXXXXX")
    trap 'rm -f "$tmp"' EXIT
    printf '%s\n' "$2" > "$tmp"
    mv -f "$tmp" "$1"
}

border_state=$state_dir/tmux-border
case $mode in
    heavy|double)
        tmux set-window-option -g pane-border-lines "$mode"
        save_choice "$border_state" "$mode"
        exit 0 ;;
    restore)
        border=double
        if [ -r "$border_state" ]; then IFS= read -r border < "$border_state" || border=double; fi
        case $border in heavy) ;; *) border=double ;; esac
        tmux set-window-option -g pane-border-lines "$border" ;;
esac

if [ "$mode" = restore ]; then
    theme=studio
    if [ -r "$state" ]; then IFS= read -r theme < "$state" || theme=studio; fi
else
    theme=$mode
fi

case $theme in
    graphite)   set -- '#6e7985' '#94c8ed' '#28313b' '#d6dbe2' ;;
    matcha)     set -- '#748376' '#afd49b' '#2d3b30' '#dde6d8' ;;
    ember)      set -- '#92796a' '#efb477' '#392c26' '#efdfcb' ;;
    after-hours) set -- '#817991' '#c4a8eb' '#322d41' '#e1dbea' ;;
    rice-paper) set -- '#98978b' '#28685f' '#dedfd3' '#303832' ;;
    *) theme=studio; set -- '#78838d' '#e6b84d' '#232830' '#f8f9fc' ;;
esac

tmux set -g pane-border-style "fg=$1" \; \
     set -g pane-active-border-style "fg=$2" \; \
     set -g status-style "bg=$3,fg=$4" \; \
     set -g status-left "#[bg=$2,fg=$3,bold] #S #[default] " \; \
     set -g window-status-current-style "fg=$2,bold" \; \
     set -g status-right " $theme  %H:%M "

if [ "$mode" != restore ]; then
    save_choice "$state" "$theme"
fi
