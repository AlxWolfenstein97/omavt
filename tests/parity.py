"""OmaVT palette parity.

1. Omarchy: for every stock theme, the 16 console slots must equal what
   Omarchy's own terminal template (alacritty.toml.tpl) renders, so the TTY
   matches the terminal.
2. Catppuccin: with Omarchy's Catppuccin themes, the slots must equal the
   official catppuccin/tty palette, except slots 7 and 15. Catppuccin uses
   its dimmer subtext shades for those; Omarchy's terminals deliberately use
   foreground and bright_foreground, and OmaVT follows Omarchy.

usage: parity.py <omarchy-path> <omavt-lib-dir>
"""
import re
import subprocess
import sys
from pathlib import Path

omarchy, lib = Path(sys.argv[1]), sys.argv[2]
sys.path.insert(0, lib)
import omavt  # noqa: E402

tool = omarchy / "bin" / "omarchy-theme-color"
here = Path(__file__).resolve().parent
fail = 0


def check(cond, label):
    global fail
    print(("ok  " if cond else "FAIL ") + label)
    if not cond:
        fail = 1


def template_slots():
    tpl = (omarchy / "default" / "themed" / "alacritty.toml.tpl").read_text()
    order = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
    slots = []
    for section in ("normal", "bright"):
        body = tpl.split(f"[colors.{section}]", 1)[1].split("\n[", 1)[0]
        keys = dict(re.findall(r'^(\w+)\s*=\s*"\{\{\s*(\w+)\s*\}\}"', body, re.M))
        slots += [keys[name] for name in order]
    return slots


def resolved(colors):
    out = subprocess.run([str(tool), "--file", str(colors), "--all"],
                         capture_output=True, text=True, check=True).stdout
    return dict(line.split("\t", 1) for line in out.splitlines() if "\t" in line)


def omavt_slots(colors):
    return ["#%02x%02x%02x" % rgb
            for rgb in omavt.ansi16_from_theme(omavt.resolved_colors(colors))]


slots = template_slots()
themes = sorted(p for p in (omarchy / "themes").iterdir() if (p / "colors.toml").is_file())
for theme in themes:
    colors = theme / "colors.toml"
    want = [resolved(colors)[key].lower() for key in slots]
    got = omavt_slots(colors)
    diff = [f"slot {i} {slots[i]} {g} != {w}" for i, (g, w) in enumerate(zip(got, want)) if g != w]
    check(not diff, f"{theme.name}: console matches Omarchy's terminal" + (": " + "; ".join(diff) if diff else ""))

ALLOWED = {7, 15}
for flavor, theme in (("mocha", "catppuccin"), ("latte", "catppuccin-latte")):
    text = (here / f"catppuccin-{flavor}.txt").read_text()
    chans = {c: [int(v) for v in re.search(rf"vt\.default_{c}=([\d,]+)", text).group(1).split(",")]
             for c in ("red", "grn", "blu")}
    want = ["#%02x%02x%02x" % (chans["red"][i], chans["grn"][i], chans["blu"][i]) for i in range(16)]
    got = omavt_slots(omarchy / "themes" / theme / "colors.toml")
    for i in range(16):
        if i in ALLOWED:
            continue
        check(got[i] == want[i], f"catppuccin {flavor} slot {i}: {got[i]} (catppuccin/tty {want[i]})")

sys.exit(fail)
