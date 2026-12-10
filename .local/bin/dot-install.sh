#!/bin/sh
# dot-install.sh [--headless] - set up the dotfiles bare repo (~/.dotfiles, work tree ~).
#
#   curl -Lks https://raw.githubusercontent.com/Bonnee/dotfiles/master/.local/bin/dot-install.sh | sh
#   curl -Lks https://raw.githubusercontent.com/Bonnee/dotfiles/master/.local/bin/dot-install.sh | sh -s -- --headless
#
# --headless: servers. Sparse checkout with .config/dotfiles/headless.sparse,
# so only the shared CLI setup is written to ~ (no sway/waybar/theming).
# Pre-existing files that would be overwritten are moved to ~/.dotfiles-backup/<date>/.
# DOTFILES_REPO overrides the clone URL (e.g. a local mirror).

set -eu

repo=${DOTFILES_REPO:-https://github.com/Bonnee/dotfiles.git}
dotdir=$HOME/.dotfiles
dots() { git --git-dir="$dotdir" --work-tree="$HOME" "$@"; }

headless=no
[ "${1:-}" = --headless ] && headless=yes

if [ -e "$dotdir" ]; then
	echo "dot-install: $dotdir already exists" >&2
	exit 1
fi

git clone --bare "$repo" "$dotdir"
# A bare clone has no fetch refspec: without it `dots fetch` never updates
# origin/master and `dots pull` has nothing to merge.
dots config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*'
dots fetch -q origin
dots branch -q --set-upstream-to=origin/master master
dots config status.showUntrackedFiles no

if [ "$headless" = yes ]; then
	dots show HEAD:.config/dotfiles/headless.sparse |
		dots sparse-checkout set --no-cone --stdin
fi

if ! dots checkout 2>/dev/null; then
	backup=$HOME/.dotfiles-backup/$(date +%Y%m%d-%H%M%S)
	echo "dot-install: moving pre-existing files to $backup"
	# git lists the conflicting paths tab-indented
	dots checkout 2>&1 | sed -n 's/^\t//p' | while IFS= read -r f; do
		mkdir -p "$backup/$(dirname "$f")"
		mv "$HOME/$f" "$backup/$f"
	done
	dots checkout
fi

echo "dot-install: done. Use: alias dots='git --git-dir=\$HOME/.dotfiles --work-tree=\$HOME'"
