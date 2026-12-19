"""OmaVT screen check: the picture's login and prompt rows are pixel for
pixel what the Linux console draws. tests/reference/console-screen holds the
top rows of real screenshots of tty2 in a VM (2560x1440, so the kernel's
Terminus 16x32 bold) after `omavt set <theme>`; this draws the same rows.

usage: console_screen.py <omarchy-path> <lib>
"""
import os
import sys
from pathlib import Path

os.environ["OMARCHY_PATH"] = sys.argv[1]
sys.path.insert(0, sys.argv[2])
import omavt  # noqa: E402
from PIL import Image, ImageChops, ImageDraw  # noqa: E402

ref = Path(__file__).parent / "reference/console-screen"
font = omavt._tty_font()
fail = 0
for shot in sorted(ref.glob("*.png")):
    real = Image.open(shot).convert("RGB")
    ansi = omavt.palette_from_theme(shot.stem)["ansi"]
    img = Image.new("RGB", real.size, ansi[0])
    draw = ImageDraw.Draw(img)

    def text_at(col, row, text, color, _font=None):
        draw.text((col * 16, row * 32), text, font=font, fill=color)

    omavt.console_login(text_at, ansi, "Omarchy 7.3.6-17-omarchy (tty2)",
                        "omarchy-limine", "tester", "fastfetch")
    bbox = ImageChops.difference(real, img).getbbox()
    if bbox:
        fail = 1
        print(f"FAIL {shot.stem}: differs in {bbox}")
    else:
        print(f"ok  {shot.stem}: pixel for pixel")
sys.exit(fail)
