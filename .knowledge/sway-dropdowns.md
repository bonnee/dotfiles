# Sway drop-down (scratchpad) windows — t490

_Last verified: 2026-11-11._

## What they are

Hidden floating windows, marked, shown with a binding:

| mark | window | binding |
|---|---|---|
| `dropterm` | `dropwin dropterm` (footclient) | `$mod+t` |
| `dropnote` | `dropwin dropnote -e nvim` | `$mod+n` |
| `dropmath` | `dropwin dropmath -e qalc` | `$mod+r` |
| `music` | Spotify, placed by a `for_window` rule | `$mod+x` |

Drop-down sizes: terminals 1820x900, Spotify 1600x900, centred. Terminals are
started from `sway/config.d/80_autostart.conf`.

The marks are used by `[con_mark="…"] scratchpad show` bindings
(`$mod+t/n/r`, and `$mod+x` for Spotify). Spotify has no launcher: the
`[app_id="spotify"]` rule in `50_rules.conf` floats the window, sizes it to
1600x900, marks it `music` and moves it to the scratchpad.

That rule contains `move to scratchpad`, so it carries the re-fire hazard
described below: after a `reload` the next title change (Spotify changes track →
title change) can pull a visible Spotify window back into the scratchpad.

## Terminal

Terminals are `foot` 1.28, launched as `footclient` against a `foot --server`
run as the **systemd user service** `foot-server.service` (enabled through
`sway-session.target`, so it starts after uwsm imported `WAYLAND_DISPLAY`).
The server keeps the font and glyph cache warm: a new window maps in ~45 ms,
versus ~160 ms for a fresh `foot` and ~370 ms for Alacritty (low-power CPU
profile). `$term` is `footclient` (`sway/config.d/10_general.conf`),
`$TERMINAL` in `~/.zprofile` matches. `~/.config/foot/foot.ini` keeps
`term=xterm-256color` so remote hosts get the terminfo they know.

The packaged unit is socket-activated on `%t/foot.sock`, which would force
`--server-socket=%t/foot.sock` into every invocation (`$term`, `dropwin`,
`$TERMINAL`, `j4-dmenu-desktop --term`). The drop-in
`~/.config/systemd/user/foot-server.service.d/default-socket.conf` therefore
drops the socket dependency and runs `foot --server`, which uses the default
`$XDG_RUNTIME_DIR/foot-$WAYLAND_DISPLAY.sock` that `footclient` expects.

## Placement: a rule with a transient title

| Script | Role |
|---|---|
| `~/.local/bin/dropwin <app_id> [cmd…]` | Spawns the terminal with the app_id and a start-up title `boot-<pid>` (`footclient --app-id <app_id> -T boot-<pid> -w 1820x900`), waits for it, and respawns it 0.5 s after it exits. One `flock` per app_id. It does not place the window — the `for_window` rule does. |

`sway/config.d/50_rules.conf`:

```
[app_id="dropterm" title="^boot-"] floating enable, move position center, mark "dropterm", move to scratchpad
```

Sway applies the rule at map time, before the window is drawn, so the drop-down
is floated, marked and hidden in the scratchpad without ever appearing on the
workspace. Placing it from outside (`swaymsg` on the `new` event) cannot win
that race: the window is drawn for a frame or two at the tiled size (the flash),
and the tiling helper's resize can land after the window was hidden, leaving it
at the workspace size (1920x1048).

The rule does **not** set a size. The window keeps what foot derives from
`footclient -w 1820x900`, i.e. 1824x908 — a whole number of character cells.
A pixel-based `resize set` in the rule (or any `swaymsg resize set`) bypasses
foot's size hints and produces a window whose height is not a multiple of the
line height; foot then renders its grid smaller than the window and with
`alpha=0.85` that leftover is visible as transparent padding between the last
text row and the border. `resize-by-cells=yes` in `foot.ini` states the intent
(foot's default) — it only constrains sizes the compositor asks about.

The `title="^boot-"` part is what makes the rule safe. A rule that matches for
the window's whole life fires again on later title changes once its per-view
guard is gone (any `reload`, and wpgtk/pywal reload on every palette change),
and `move to scratchpad` then pulls a *visible* drop-down back into the
scratchpad. dropwin therefore starts each terminal with a throwaway title
(`-T boot-<pid>`) and a wrapper (`sh -c 'printf "\033]2;%s\007" …; exec …'`)
that sets a real title immediately afterwards, so the criteria stop matching as
soon as the window exists.

Consequence: `dropmath`/`dropnote` show the app_id as their title (`qalc` and
`nvim` do not set one), `dropterm` shows the shell's title.

Verification (2026-11-10): spawn, `swaymsg reload` and kill/respawn all leave
the three drop-downs hidden at 1824x908; a 60 fps screen recording of a respawn
shows no change on screen; `qalc`, `nvim` and the shell still start.


`for_window` rules with side effects were removed on purpose:

- Sway re-runs `for_window` criteria on **every window title/app_id change**
  (`handle_set_title` in `sway/desktop/xdg_shell.c`). A per-view guard
  (`view->executed_criteria`, pointer comparison) normally suppresses the
  second run, but the guard is lost after any `reload` (rules are re-created
  with new pointers) and after an unmap/remap (`view_unmap` clears it). From
  then on the next title change re-fires the rule — starting htop/nvim, or
  Spotify changing track — and `move scratchpad` pulls the window away. That
  is the "the drop term jumps back into the scratchpad when I open something,
  only sometimes" bug.
- `swaymsg reload` is issued silently by `pywal`/`wpgtk` on every
  wallpaper/palette change (`wpg.conf: reload = true`), so the bug appeared at
  seemingly random moments.
- Sway skips resizing scratchpad-hidden windows (`view_autoconfigure` returns
  early), so `resize set` *after* `move to scratchpad` never reached the
  client: the windows kept their default size (1539x834 for Alacritty's 80x24,
  1533x909 for Spotify) instead of 1820x900 / 1600x900.

The Spotify rules are the exception: they do hide the window
(`[app_id="spotify" title="^(?!Open File$)"] … move scratchpad, mark "music"`),
because Spotify has no helper process that could do it. That is exactly the
pattern described above, so a Spotify window can be pulled into the scratchpad
while it is visible, once a reload has happened and the title changes.

General rule: keep `for_window` for idempotent properties only. Nothing in it
should move, kill, exec or stick a window, because it can fire again later.

## Verification

```sh
# all drop-downs hidden in the scratchpad, marked, correct size
swaymsg -t get_tree -r | jq -c '.. | objects
  | select(.app_id == "spotify" or (.app_id? // "" | startswith("drop")))
  | {app_id, marks, visible, rect}'

# after a reload + title change nothing must jump around
swaymsg reload
```

## Gotchas

- `mark "x"` moves the mark to a new window with the same `app_id` (sway
  unmarks the old container). A stray second `alacritty --class dropterm`
  therefore takes over `$mod+t` — `dropwin` guards against this.
- `footclient`'s `-e` exists only for xterm compatibility and swallows the
  command: `footclient -e qalc` starts a plain shell. `dropwin` strips the `-e`
  and passes the command as trailing arguments.
- Only one `dropwin` may run per app_id (`flock` on
  `$XDG_RUNTIME_DIR/dropwin-<app_id>.lock`); a second one races the first to
  spawn and respawn the window.
- `/usr/bin/spotify` is the distro wrapper that adds
  `~/.config/spotify-flags.conf` (Ozone/Wayland flags), so sway sees
  `app_id="spotify"` rather than an XWayland window with a class.
