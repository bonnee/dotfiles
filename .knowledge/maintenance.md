# Maintenance timers and updates — t490

_Last verified: 2026-10-29._

## systemd timers

| Timer | Schedule | Notes |
|---|---|---|
| `btrbk-backup.timer` | `OnCalendar=*:0/30`, `Persistent=true` | Runs `btrbk-backup.service`; catches up on resume. |
| `snapper-timeline.timer` | `OnCalendar=hourly` | Root snapper timeline; calendar timer, catches up on resume. |
| `snapper-cleanup.timer` | `OnBootSec=10m`, `OnUnitActiveSec=1h` | Monotonic; pauses during suspend, so no resume catch-up. |
| `man-db.timer` | `OnCalendar=daily`, `RandomizedDelaySec=12h`, `Persistent=true` | Active via the vendor symlink; `UnitFileState=disabled`. Heavy: ~20–24 s CPU, ~260 MB. |
| `logrotate.timer` | `OnCalendar=daily`, `RandomizedDelaySec=1h`, `Persistent=true` | Fast. |
| `plocate-updatedb.timer` | `OnCalendar=daily`, `RandomizedDelaySec=1h`, `Persistent=true` | |
| `fstrim.timer` | `OnCalendar=weekly`, `RandomizedDelaySec=100min`, `Persistent=true` | `fstrim.service` fails on `/` (`FITRIM ioctl failed: Unknown error 512`); both btrfs mounts use `discard=async`. |
| `organize-downloads.timer` | `OnCalendar=*:0/15`, `RandomizedDelaySec=30`, `Persistent=true` | User timer; runs `organize run` to sort new files in `~/Downloads`. ~9 s CPU per run. |

## Resume catch-up

`OnCalendar` timers catch up on resume by design (`systemd.timer(5)`). On the
Oct 19 07:26 wake:

- kernel/session resume took ~1 s;
- `btrbk-backup` ran 12.9 s and `man-db` ran 24.2 s wall / 22.4 s CPU / 263 MB;
- `logrotate` and `snapper-timeline` also fired but took <0.2 s each;
- `btrbk-backup` ran again at 07:30 for its normal `:30` slot.

That is the slow-wake behavior investigated on 2026-10-21. Decision: leave the
timers as-is (diagnosis only).

## Downloads folder

`~/Downloads` is a staging area; a GTK open dialog over it is slow because
every entry is MIME-sniffed and thumbnailed. `organize` (v3.3.0,
`archlinuxcn`) keeps it shallow in three zones:

```
~/Downloads/                                files younger than 30 days
~/Downloads/_sorted/<Category>/             sorted files, up to 12 months old
~/Downloads/_archive/<year>/<Category>/     everything older
```

Fresh downloads deliberately stay in the root for a month (owner preference:
old files are downloaded often and should be findable immediately), so the
root normally holds up to a few dozen loose files.

Passes, in order:

1. **Duplicates → trash.** `duplicate` (byte-for-byte) + a `name: *(*)*` filter,
   so only browser `(1)`-style copies are affected; differently named pairs
   (contracts filed twice, board revisions) are left alone. `not empty` skips
   zero-byte placeholders. Runs on the root regardless of age.
2. **Top-level files older than 30 days** (by birth time) →
   `_sorted/<Category>/` by extension (8 categories plus Misc).
3. **Sweeper**: `_sorted` is walked recursively; files whose **birth time** is
   older than 365 days move to
   `_archive/{lastmodified.year}/{path.parent.name}/`.

- Age is birth time (when the file landed on disk), so a download that carries
  an old server mtime — datasheets, 2019 firmware — stays reachable in
  `_sorted` for a full year. Birth time is useless as a *year bucket* (all of
  the restored backlog reads Feb 2026), so the archive folder is keyed by
  `lastmodified`, i.e. the file's own date. Verified 2026-10-29: an mtime-2019
  file with a fresh btime stayed in `_sorted`. A file recreated by a tool that
  drops btime is treated as new, which errs on the safe side.
- Nothing is deleted by the sorter; duplicates go to the freedesktop trash.
  Name collisions get a counter (`on_conflict: rename_new` is the default).
- Known bug in organize 3.3.0: the `duplicate` filter misses a size group
  entirely if a same-size file with *different* content is present
  (`fw_2.72.uf2` masked three identical `fw_2.73*.uf2`). It caught 19 of 21
  copies in the Oct backlog; don't rely on it as a guarantee.
- `organize sim` previews, `organize run` applies, `organize check` validates.
  In `sim` output, later rules re-list files that earlier rules would have moved
  (a simulation moves nothing); a real run handles each file once, first match.
- Units: `~/.config/systemd/user/organize-downloads.{service,timer}`, every
  15 minutes.
- State after the 2026-11-12 change: 30 files loose in the root (all younger
  than 30 days), 60 in `_sorted` (the restored batch, Feb 2026 birth time), 554
  in `_archive` (2008-2025). The 16 project folders (`Telegram Desktop`,
  `MiniPDM`, `Takeout`, …) are untouched because the sorter only looks at
  top-level files.

## tmpfiles

- `~/.config/user-tmpfiles.d/cache.conf`: `d %h/.cache … 90d` — purges `~/.cache`
  contents after 90 days.
- There is **no** tmpfiles rule for `~/Downloads`. A `d … 90d` purge existed until
  2026-10-29 and was removed: it deleted permanently (no trash) and its aging
  basis (`age-by: abcmABM` — atime, birth, ctime, mtime; the newest timestamp
  decides) made it silently ineffective while `atime` was fresh, so it was armed
  but unpredictable.
- tmpfiles has **no line type that runs a command** (`x`/`X` only take exclusion
  globs); a `C` line with a shell command in the argument field is silently
  skipped ("Copy source path ... does not exist"). Do not use tmpfiles for
  cleanup that needs `find`/`trash` — use `organize` instead.
- `systemd-tmpfiles --user --clean --dry-run` is the safe way to see what a rule
  would remove.

## btrbk and snapper notes

- btrbk config: `~/.config/btrbk/src.conf`; timer every 30 min; source
  subvolume `home/bonnee/src`; local snapshots in `~/.snapshots/src`.
- btrbk target:
  `ssh://bigd.hvc.bonnee.me:2222/srv/snapshots/remote/t490/src`
  (user `backup`, identity `~/.ssh/backup`, backend `btrfs-progs-sudo`).
- Retention: local `snapshot_preserve_min 30d`, `snapshot_preserve 12w 24m`;
  target `target_preserve_min all`, `target_preserve no`.
- **Never prune the received target snapshots.** They are the source chain for
  bigd's pull; pruning creates orphan received subvolumes and forces full
  copies on the pull side.
- A target subvolume that exists but is "not a receive target" of the local
  snapshot of the same name makes `btrbk run` skip that snapshot, print
  `Please delete stray subvolumes`, and exit 10 — so
  `btrbk-backup.service` shows as failed even though newer snapshots still
  transfer. Seen with `src.20260420T2221` (Apr 2026) and
  `src.20261024T1600` (from 2026-10-24). Resolution is `btrbk clean` on the
  target, after checking bigd's pull chain first. A garbled receive shows up as
  a subvolume with `received_uuid -` (all real receives have a UUID); verify
  nothing lists its UUID as parent before deleting. `src.20261024T1600` was
  cleaned this way on 2026-10-29; until it was, every run also forced a full
  (`***`) receive instead of an incremental one.
- `btrbk clean` must run as **root** (`btrfs subvolume list /home` returns
  EPERM as a normal user). Interactive `sudo` preserves `SSH_AUTH_SOCK`, and
  root has no `~/.ssh/config`, so ssh offers the user agent's 8 TPM keys before
  the explicit `-i` key and the target's default `MaxAuthTries 6` drops the
  connection with "Too many authentication failures". Fixed in
  `/root/.ssh/config` (`Host bigd.hvc.bonnee.me` with `User backup`,
  `IdentityFile /home/bonnee/.ssh/backup`, `IdentitiesOnly yes`); one-shot
  workaround is `sudo env -u SSH_AUTH_SOCK btrbk …`. System services are
  unaffected because they never inherit the agent socket.
- snapper root config `/etc/snapper/configs/root` (not visible via
  `snapper list-configs` as a normal user): `TIMELINE_CREATE=yes`, limits
  10 hourly + 15 daily, min age 1 h; `TIMELINE_CLEANUP=yes`,
  `NUMBER_CLEANUP=yes` (20/10, min age 1800 s).
- snapper snapshots live under `/.snapshots` (btrfs subvol `@snapshots`) and
  are separate from btrbk's `~/.snapshots/src`.

## Updates / pending

- Running `linux-zen` 7.2.11-zen1-1-zen (rebooted 2026-10-24 15:20).
  systemd-boot default entry is `zen`.
- `paru` is available.
- `tlp-pd` is installed and running but not enabled; TLP logs a warning about
  `tlp-pd.service` on each run.

## Diagnostics

```sh
systemctl list-timers --all
journalctl -b
systemd-analyze blame
systemd-analyze critical-chain
```
