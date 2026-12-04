# dotfiles

My configuration files, kept in a bare git repo (`~/.dotfiles`) whose work tree
is `$HOME`. The same repo serves desktops (sway, waybar, theming) and headless
machines (servers), which only get the shared command-line setup.

## Installation

Desktop (everything):

```sh
curl -Lks https://raw.githubusercontent.com/Bonnee/dotfiles/master/.local/bin/dot-install.sh | sh
```

Headless machine (shell, editor, git, htop, ssh, CLI scripts; no desktop):

```sh
curl -Lks https://raw.githubusercontent.com/Bonnee/dotfiles/master/.local/bin/dot-install.sh | sh -s -- --headless
```

The script clones the bare repo, sets up `origin/master` tracking, hides
untracked files from `status`, and checks the files out into `~`. Files that
already exist and would be overwritten are moved to `~/.dotfiles-backup/<date>/`.

## Daily use

`.zshrc` defines the `dots` alias (`git --git-dir=$HOME/.dotfiles --work-tree=$HOME`):

```sh
dots pull                      # update
dots status                    # only tracked files are shown
dots add .config/foo/bar.conf  # new files must be added explicitly
dots commit && dots push
```

## Headless machines: sparse checkout

Headless machines use git's *sparse checkout*: the whole repo is cloned, but
only the paths matching a pattern list are written to `~`. Everything else
(sway, waybar, kitty, matugen, desktop units and scripts...) stays in the repo
and never appears on disk. `dots pull` only touches the checked-out files, so
desktop changes never conflict on a server. Desktops have no pattern list and
check out everything.

The list is [`.config/dotfiles/headless.sparse`](.config/dotfiles/headless.sparse)
(gitignore syntax, "non-cone" mode: start from everything, exclude the desktop).
When adding something desktop-only to the repo, add it there too.

The patterns are stored per clone (`~/.dotfiles/info/sparse-checkout`), so a
change to the list reaches a server only when it re-applies it:

```sh
dots pull
dots sparse-checkout set --no-cone --stdin < ~/.config/dotfiles/headless.sparse
```

Convert an existing full checkout to headless with the same `set` command
(excluded files are removed from `~`; locally modified ones are kept and
reported). Go back to a full checkout with `dots sparse-checkout disable`.
Check what is excluded with `dots ls-files -t | grep '^S'`.

Sparse checkout needs git 2.25 or newer.

## Conventions

- **Per host, not per branch.** Everything lives on `master`. Host-specific
  sway config goes in `.config/sway/<hostname>/`, included via `$(hostname)`.
- **systemd user units are tracked, their enablement is not.**
  `*.wants/` links are ignored; enable units by hand on each machine.
- **No secrets.** Tokens and keys (rclone.conf, Sunshine credentials, Home
  Assistant tokens in `~/.config/timew-hass/config`) stay untracked.
- **Login shells must work everywhere.** `.zprofile` only starts the Wayland
  session where uwsm is installed, so servers and ssh logins stay plain shells.
- Generated files (matugen colour files, `~/.cache/theme`) are not tracked.
