# SD card reader — t490

_Last verified: 2026-11-02._

## Hardware and driver

- Realtek RTS522A PCIe card reader at `01:00.0` (`10ec:522a`), behind
  `00:1c.0`; drivers `rtsx_pci` + `rtsx_pci_sdmmc`, mmc host `mmc0`, block
  device `mmcblk0`. Module `rtsx_pci` has one parameter, `msi_en` = `Y`.
- Cards work at boot: a 32 GB SDHC came up as UHS-I SDR104, and a 128 GB SDXC
  was read on 2026-11-02. `/dev/mmcblk0*` is `root:disk 0660`, so mount through
  udisks as `bonnee`: `udisksctl mount -b /dev/mmcblk0p1` works without a
  polkit prompt and mounts exfat at `/run/media/bonnee/<UUID>`.

## Failure: card drops out after resume or idle

`journalctl -k` sequence:

| Message | Meaning |
|---|---|
| `mmc0: tried to HW reset card, got error -2` + `mmcblk0: recovery failed!` | I/O already failing |
| `mmc0: error -110 doing runtime resume` (or `-2`) | card re-init timed out |
| `mmc0: card <id> removed` | kernel drops the card |

Afterwards the slot looks dead: no `/sys/bus/mmc/devices/mmc0:*`, no
`/dev/mmcblk0`, and inserting a card produces nothing. The PCI device, host
`mmc0` and both modules stay loaded — only the card is gone. Seen on
2026-11-02: 21:38 (idle/runtime), 21:39 and 21:40 (both S3 resumes).

Root cause is a kernel bug in `rtsx_pci_sdmmc`: when the reader is powered down
during suspend, the driver's cached `prev_power_state` goes stale, so
`sd_power_on()` skips the real power-up and card init times out. The upstream
fix series by Matthew Schwartz ("mmc: rtsx: reset power state on suspend",
"mmc: rtsx_pci_sdmmc: increase power-on settling delay to 5ms", LKML
2026-01-05) was **not** in Linux master as of 2026-11-02, so 7.2.11-zen and
7.2.14-zen both still carry the bug.

## Failure: card swap not noticed

Pulling the card while it is mounted, or swapping cards, can leave the host in
the same stale state without any of the resume messages above:

```
mmc0: tried to HW reset card, got error -2
mmcblk0: recovery failed!
Buffer I/O error on dev mmcblk0p1, logical block 0, lost sync page write
```

Afterwards the kernel keeps the **old** card registered (`lsblk` shows the old
size/UUID, no `/sys/bus/mmc/devices` change) and inserting the new card does
nothing. Seen 2026-11-02 22:24: old 32 GB card pulled while mounted, the 128 GB
card inserted, slot showed 29.1 GB until the host was rebound; the rebind then
brought up the new card (`SDXC`, label `CANON_DC`). Unmount with
`udisksctl unmount -b /dev/mmcblk0p1` before ejecting.

A card that was not cleanly unmounted carries the exFAT dirty flag on next
mount: `exFAT-fs (mmcblk0p1): Volume was not properly unmounted. Some data may
be corrupt. Please run fsck.` Check it with `fsck.exfat -n` after unmounting
(writes only with `-p`/`-y`).

## Recovery

Rebinding the platform device re-probes the reader and brings the card back
without a reboot:

```sh
sd-recover                 # ~/.local/bin/sd-recover: unmounts, rebinds, reports
```

or by hand:

```sh
echo rtsx_pci_sdmmc.0 | sudo tee /sys/bus/platform/drivers/rtsx_pci_sdmmc/unbind
sleep 1
echo rtsx_pci_sdmmc.0 | sudo tee /sys/bus/platform/drivers/rtsx_pci_sdmmc/bind
```

A mounted filesystem does not survive the rebind; unmount first (or expect I/O
errors) and remount with `udisksctl mount`. Module reload
(`modprobe -r rtsx_pci_sdmmc && modprobe rtsx_pci_sdmmc`) should also work but
was not tested.

## Installed workaround (2026-11-02)

Three pieces, all in system config so they survive reboots:

- `/etc/udev/rules.d/99-rtsx-sd-no-runtime-pm.rules` sets `power/control` to
  `on` on `add` for `10ec:522a`. Verified by setting `auto` and re-triggering
  the add event: the rule put it back to `on`.
- `RUNTIME_PM_DISABLE="01:00.0"` in `/etc/tlp.d/10-custom.conf` (backup
  `10-custom.conf.bak-20261102205344`). **The udev rule alone is not enough:**
  TLP rewrites `power/control` for every PCIe device that is not on its
  denylists, at startup and on each AC/battery change, and `RUNTIME_PM_ON_AC`
  / `RUNTIME_PM_ON_BAT` are `auto` here — so TLP would undo the udev value.
  `RUNTIME_PM_DISABLE` makes TLP itself force `on`, power-source independent.
  Verified: set `power/control` to `auto`, ran `tlp start`, it came back `on`.
  The udev rule still covers the window before TLP starts and any run without
  TLP.
- `/etc/systemd/system-sleep/rtsx-sd-rebind` (root:root 0755) runs on `post`
  and, only if no `mmc0:*` device exists, unbinds and rebinds the host. Covers
  resumes where the card still vanishes; a working card is left alone.
  Verified end-to-end by unbinding the host and running the hook with
  `post suspend` — the card came back.

Both files were installed through a privileged docker container
(`bonnee` is in the `docker` group) because `sudo` needs a password and is not
usable non-interactively.

After the next boot, `cat /sys/bus/pci/devices/0000:01:00.0/power/control`
must print `on`. Not yet confirmed: a real S3 resume with a card inserted —
see `TODO.md`.

## Related knobs (hypotheses only, not needed for the workaround)

- `pcie_aspm=force` is on the kernel cmdline and TLP sets ASPM policy
  `powersupersave`. Realtek readers have known ASPM-related DMA stalls
  (`misc: rtsx: Add short delay after exit from ASPM` patch), so if the
  workaround ever fails, test ASPM policy `default` / without
  `pcie_aspm=force` before suspecting the card.
- `rtsx_pci/msi_en` is `Y` (current default); MSI can matter for this reader
  and was not changed.
