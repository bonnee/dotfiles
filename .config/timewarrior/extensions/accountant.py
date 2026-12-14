#!/usr/bin/env python3
"""timew report: per-project hours + amount due, rendered to PDF for the accountant.

Usage:
    timew accountant :lastmonth
    timew accountant 2026-10-01 - 2026-11-01

Settings in ~/.config/timewarrior/timewarrior.cfg:
    reports.accountant.rate    = 30            # EUR/h for every tag, required
    reports.accountant.rate.consulting = 45    # per-tag rate; 0 = not billed, left out
    reports.accountant.round   = 0.25          # round each project's hours to this
    reports.accountant.output  = ~/Documents/invoices
    reports.accountant.overwrite = yes         # replace an existing PDF
    reports.accountant.label.misc = Misc.      # display name for a tag
"""
import html
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timedelta, timezone

DEFAULTS = {
    "round": "0.25",
    "output": "~/Documents",
}


def parse_input():
    cfg, body = {}, []
    lines = sys.stdin.read().splitlines()
    i = 0
    for i, line in enumerate(lines):
        if not line.strip():
            break
        key, _, value = line.partition(": ")
        cfg[key] = value
    body = "\n".join(lines[i + 1:])
    return cfg, json.loads(body or "[]")


def ts(s):
    return datetime.strptime(s, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)


def main():
    cfg, intervals = parse_input()
    opt = lambda k: cfg.get(f"reports.accountant.{k}", DEFAULTS.get(k))
    if not opt("rate"):
        sys.exit("set reports.accountant.rate in timewarrior.cfg")
    default_rate = float(opt("rate"))
    rate_of = lambda tag: float(opt(f"rate.{tag}") or default_rate)
    step = float(opt("round"))

    seconds = defaultdict(float)
    for iv in intervals:
        if "end" not in iv:
            print(f"warning: skipping open interval @{iv.get('id')}", file=sys.stderr)
            continue
        tags = [t for t in iv.get("tags", []) if not t.startswith("invoice:")]
        tags = [t for t in tags if rate_of(t) != 0]  # rate 0: not billed
        if not tags and iv.get("tags"):
            continue
        if len(tags) > 1:
            print(f"warning: @{iv.get('id')} has several tags {tags}; counted for each",
                  file=sys.stderr)
        for tag in tags or ["(untagged)"]:
            seconds[tag] += (ts(iv["end"]) - ts(iv["start"])).total_seconds()

    rows = []
    for tag in sorted(seconds, key=str.lower):
        hours = round(seconds[tag] / 3600 / step) * step
        if hours:
            rows.append((cfg.get(f"reports.accountant.label.{tag}", tag), hours, rate_of(tag)))
    total = sum(h for _, h, _ in rows)
    amount = sum(h * r for _, h, r in rows)
    rates = {r for _, _, r in rows}
    single_rate = rates.pop() if len(rates) == 1 else None

    # Period: report range in local time (end is exclusive).
    start = ts(cfg["temp.report.start"]).astimezone()
    end = ts(cfg["temp.report.end"]).astimezone() if cfg.get("temp.report.end") \
        else datetime.now().astimezone()
    last = end - timedelta(seconds=1)
    if start.day == 1 and (start.year, start.month) == (last.year, last.month):
        period = (start.strftime("%B"), start.strftime("%Y"))
        name = f"{start:%Y-%m}"
    else:
        period = (f"{start:%Y-%m-%d} – {last:%Y-%m-%d}", "")
        name = f"{start:%Y-%m-%d}_{last:%Y-%m-%d}"
    # File named after the period it reports on.
    out_dir = os.path.expanduser(opt("output"))
    out = os.path.join(out_dir, f"{name}.pdf")

    fmt_h = lambda h: f"{h:g}"
    fmt_eur = lambda x: f"€ {x:,.2f}"
    # One rate for everything: two columns, rate in the total line.
    # Mixed rates: a third EUR/h column, total is the sum per project.
    mixed = single_rate is None
    rate_td = lambda text="": f"<td>{text}</td>" if mixed else ""
    body_rows = "".join(
        f'<tr class="{"a" if n % 2 == 0 else "b"}"><td>{html.escape(name)}</td>'
        f"{rate_td(f'{r:g}')}<td>{fmt_h(h)}</td></tr>"
        for n, (name, h, r) in enumerate(rows))
    paid_label = "To be paid" if mixed else f"To be paid (@{single_rate:g}EUR/h)"
    page = f"""<!doctype html><meta charset="utf-8"><style>
@page {{ size: A4; margin: 2cm; }}
body {{ font: 10pt "Liberation Sans", Arial, sans-serif; }}
table {{ border-collapse: collapse; width: {"10" if mixed else "8"}cm; }}
td {{ padding: 1px 3px; }} td:not(:first-child) {{ text-align: right; }}
.period td {{ background: #5eb91e; }}
.gap td {{ height: 1em; }}
.head td {{ background: #ffd320; font-weight: bold; }}
.a td {{ background: #ffff6d; }} .b td {{ background: #ffd320; }}
.tot td {{ background: #eaa100; font-weight: bold; }}
</style><table>
<tr class="period"><td>{period[0]}</td>{rate_td()}<td>{period[1]}</td></tr>
<tr class="gap"><td></td>{rate_td()}<td></td></tr>
<tr class="head"><td>Project</td>{rate_td("EUR/h")}<td>Hours</td></tr>
{body_rows}
<tr class="tot"><td>Worked hours</td>{rate_td()}<td>{fmt_h(total)}</td></tr>
<tr class="tot"><td>{paid_label}</td>{rate_td()}<td>{fmt_eur(amount)}</td></tr>
</table>"""

    if os.path.exists(out) and opt("overwrite") not in ("yes", "on", "1", "true"):
        sys.exit(f"{out} already exists; rerun with rc.reports.accountant.overwrite=yes")
    os.makedirs(out_dir, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(page)
    try:
        subprocess.run(["chromium", "--headless", "--no-pdf-header-footer",
                        f"--print-to-pdf={out}", f"file://{f.name}"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    finally:
        os.unlink(f.name)

    # Plain-text summary to the terminal too.
    print(f"{period[0]} {period[1]}".strip())
    for name, h, r in rows:
        print(f"  {name:<20}{fmt_h(h):>8}" + (f"  @{r:g}/h" if mixed else ""))
    print(f"  {'Worked hours':<20}{fmt_h(total):>8}")
    print(f"  {'To be paid':<20}{fmt_eur(amount):>12}")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
