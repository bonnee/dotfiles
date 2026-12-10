# Time tracking (Timewarrior) — t490 / arch23

_Last verified: 2026-12-04._

Per-project work hours are tracked with Timewarrior (`timew` 1.9.1, Arch `extra`).
Only one interval runs at a time: `timew start X` closes the running one.
An interval with several tags counts its full duration for each tag.

## Layout

| Path | Role |
|---|---|
| `~/.local/share/timewarrior/` | Database (XDG location); Syncthing folder `timewarrior` |
| `~/.local/share/timewarrior/data/YYYY-MM.data` | Intervals, one file per month |
| `~/.local/share/timewarrior/projects` | Project list shown by `timew-menu` (synced, one per line) |
| `~/.local/share/timewarrior/.stignore` | Ignores `data/undo.data` (undo history stays per machine) |
| `~/.config/timewarrior/timewarrior.cfg` | Config, empty (defaults); not synced |
| `~/.local/bin/timew-menu` | bemenu picker: start a project, `■ stop` while running |
| `~/.local/bin/timesheet` | CSV report from `timew export` |
| `~/.config/waybar/scripts/timew-status.sh` | Waybar `custom/timew` module |
| `~/.local/share/applications/timew-menu.desktop` | "Time tracker" entry in the `$mod+d` launcher |

The three scripts, the `.desktop` file, the Waybar configs (`t490`, `arch23`) and
`style.css` are tracked in the dotfiles repo. The database, `projects`, `.stignore`
and `timewarrior.cfg` are not.

## Conventions

- First tag = project, further tags = sub-activity
  (`timew start KimeraEVO37 wiring`). `timesheet` splits on this.
- `timew-menu` word-splits the chosen line into tags. A typed name that is not in
  `projects` is started and appended (list is kept sorted, case-insensitive unique).
- Recording time after the fact: `timew track 2026-11-16T09:00 - 2026-11-16T11:30 evo38`
  (ISO datetimes; `today 09:00` style is rejected as an unrecognized range).
- The timer does not stop on lock/idle/suspend, so time away from the laptop
  (workshop) keeps counting. Stop it explicitly.

## Waybar module

- `custom/timew` sits before the clock: `interval` 30 s, `signal` 8. Left-click runs
  `timew-menu`, right-click runs `timew stop`. `timew-menu` sends
  `pkill -RTMIN+8 waybar` for an instant refresh.
- Output classes: `active` (timer running) or `idle`, plus `conflict` when
  `*.sync-conflict-*` files exist in the database.
- `style.css`: `.idle` is a dimmed plain icon (like `bluetooth`), `.active` has `@accent`
  top/bottom borders and no fill (like `#battery`), `.conflict` red text,
  `.active.conflict` red borders. The tooltip lists today's totals per
  tag set.
- "Today" uses `timew export today`. An interval that began before midnight is
  counted in full.

## Sync

- Syncthing folder id `timewarrior` (send-receive, fs watcher on) is shared between
  `t490`, `arch23` (desktop) and `bigd` (server, always-on relay).
- `.stignore` is not synced by Syncthing: each host needs its own copy with
  `data/undo.data`.
- Editing on two hosts before they sync creates `*.sync-conflict-*` files (the
  module shows ⚠). Merge the missing intervals with `timew track`, then delete the
  conflict file.

## Reports

```sh
timesheet                  # this month, date,project,tags,hours
timesheet :lastmonth
timesheet --total :month   # one row per project/tags
timew summary :week        # built-in table
timew summary :month KimeraEVO37
```

`:week` starts on Monday.
