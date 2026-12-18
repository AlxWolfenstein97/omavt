#!/usr/bin/env python3
"""OmaVT — Appearance-menu TTY palettes from any Omarchy theme.

Discovers every theme with a colors.toml (no extra theme assets required),
renders centered VT-session mockups for the Appearance carousel, and manages only
the vt.default_* / vt.color kernel parameters, through Omarchy's boot cmdline
API (omarchy-boot-cmdline). Other kernel parameters are never touched. Default
removes only that color group. Mockups are illustrative, not WYSIWYG screenshots of a live VT.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Any

import omakit
from omakit import (
    atomic_write,
    darken,
    ensure_extender_parent,
    hex_to_rgb,
    input_token as _input_token,
    lighten,
    normalize_style_extender_menu_order,
    omarchy_path,
    parse_hex,
    preview_fresh as _preview_fresh,
    preview_meta_path as _preview_meta_path,
    preview_pool as _preview_pool,
    prewarm_picker_cache as _prewarm_picker_cache,
    remove_marked,
    resolved_colors,
    rgb_to_hex,
    slugify,
    write_preview_meta as _write_preview_meta,
)


class _PilProxy:
    """Lazy PIL module stand-in — bare Image.foo works; clear needs no pillow."""

    __slots__ = ("_name", "_mod")

    def __init__(self, name: str):
        object.__setattr__(self, "_name", name)
        object.__setattr__(self, "_mod", None)

    def _load(self):
        mod = object.__getattribute__(self, "_mod")
        if mod is not None:
            return mod
        from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont

        mapping = {"Image": _Image, "ImageDraw": _ImageDraw, "ImageFont": _ImageFont}
        for key, value in mapping.items():
            object.__setattr__(globals()[key], "_mod", value)
        return object.__getattribute__(self, "_mod")

    def __getattr__(self, item: str):
        return getattr(self._load(), item)

    def __repr__(self) -> str:
        return f"<lazy PIL.{object.__getattribute__(self, '_name')}>"


Image = _PilProxy("Image")
ImageDraw = _PilProxy("ImageDraw")
ImageFont = _PilProxy("ImageFont")

PLUGIN_ID = "io.github.alxwolfenstein97.omavt"
BLOCK_START = "# omavt:start"
BLOCK_END = "# omavt:end"
MENU_START = "  // omavt:start"
MENU_END = "  // omavt:end"
DEFAULT_SLUG = "default"
DROPIN_NAME = "omavt-colors.conf"


# Classic VGA console palette — what the kernel uses with no vt.default_*.
VGA_RGB: list[tuple[int, int, int]] = [
    (0, 0, 0),
    (170, 0, 0),
    (0, 170, 0),
    (170, 85, 0),
    (0, 0, 170),
    (170, 0, 170),
    (0, 170, 170),
    (170, 170, 170),
    (85, 85, 85),
    (255, 85, 85),
    (85, 255, 85),
    (255, 255, 85),
    (85, 85, 255),
    (255, 85, 255),
    (85, 255, 255),
    (255, 255, 255),
]


def home() -> Path:
    return Path(os.environ.get("OMAVT_HOME", Path.home())).expanduser()


def plugin_dir() -> Path:
    override = os.environ.get("OMAVT_PLUGIN_DIR")
    if override:
        return Path(override).expanduser()
    return Path(__file__).resolve().parent.parent


def dropin_path() -> Path:
    override = os.environ.get("OMAVT_DROPIN")
    if override:
        return Path(override).expanduser()
    return Path("/etc/limine-entry-tool.d") / DROPIN_NAME


def paths() -> dict[str, Path]:
    h = home()
    return {
        "user_themes": h / ".config/omarchy/themes",
        "stock_themes": omarchy_path() / "themes",
        "state": Path(os.environ.get("OMAVT_STATE_DIR", h / ".local/state/omarchy/omavt")),
        "cache": Path(os.environ.get("OMAVT_CACHE_DIR", h / ".cache/omarchy/omavt")),
        "menu": h / ".config/omarchy/extensions/omarchy-menu.jsonc",
        "current_theme_name": h / ".local/state/omarchy/current/theme.name",
        "dropin": dropin_path(),
    }


def note(msg: str) -> None:
    print(f"omavt: {msg}", file=sys.stderr)


def pretty_name(slug: str) -> str:
    if slugify(slug) == DEFAULT_SLUG:
        return "Default"
    return re.sub(
        r"(^|-)([a-z])",
        lambda m: (" " if m.group(1) == "-" else "") + m.group(2).upper(),
        slugify(slug),
    )


def theme_dir(slug: str) -> Path | None:
    if slugify(slug) == DEFAULT_SLUG:
        return None
    return omakit.theme_dir(slug, paths()["user_themes"], paths()["stock_themes"])


def list_theme_slugs() -> list[str]:
    return omakit.list_theme_slugs(paths()["user_themes"], paths()["stock_themes"])


def list_picker_slugs() -> list[str]:
    return [DEFAULT_SLUG] + list_theme_slugs()


def current_omarchy_slug() -> str | None:
    return omakit.current_omarchy_slug(paths()["current_theme_name"])


def current_omavt_slug() -> str | None:
    current = paths()["state"] / "current"
    if current.is_file():
        return slugify(current.read_text(encoding="utf-8").strip())
    return None


def ansi16_from_theme(raw: dict[str, str]) -> list[tuple[int, int, int]]:
    """Map colors.toml → the 16 VGA indices the kernel VT palette uses.

    Slot for slot the same as Omarchy's terminal templates (alacritty.toml.tpl
    colors.normal + colors.bright), so the console matches the terminal.
    """
    background = parse_hex(raw.get("background", ""), "#1a1b26")
    dark_background = parse_hex(raw.get("dark_background", ""), darken(background, 0.25))
    foreground = parse_hex(raw.get("foreground", ""), "#a9b1d6")
    bright_foreground = parse_hex(
        raw.get("bright_foreground", raw.get("light_foreground", "")),
        lighten(foreground, 0.15),
    )
    muted = parse_hex(raw.get("muted", ""), lighten(dark_background, 0.3))
    accent = parse_hex(raw.get("accent", raw.get("blue", "")), "#7aa2f7")
    red = parse_hex(raw.get("red", ""), "#f7768e")
    green = parse_hex(raw.get("green", ""), accent)
    yellow = parse_hex(raw.get("yellow", ""), "#e0af68")
    blue = parse_hex(raw.get("blue", ""), accent)
    magenta = parse_hex(raw.get("magenta", ""), "#bb9af7")
    cyan = parse_hex(raw.get("cyan", ""), "#7dcfff")

    bright_red = parse_hex(raw.get("bright_red", ""), lighten(red, 0.12))
    bright_green = parse_hex(raw.get("bright_green", ""), lighten(green, 0.12))
    bright_yellow = parse_hex(raw.get("bright_yellow", ""), lighten(yellow, 0.12))
    bright_blue = parse_hex(raw.get("bright_blue", ""), lighten(blue, 0.12))
    bright_magenta = parse_hex(raw.get("bright_magenta", ""), lighten(magenta, 0.12))
    bright_cyan = parse_hex(raw.get("bright_cyan", ""), lighten(cyan, 0.12))

    # Index 0 is the console background when vt.color uses bg=0; Omarchy's
    # terminals use the theme background there, and so does Catppuccin's tty.
    colors = [
        background,
        red,
        green,
        yellow,
        blue,
        magenta,
        cyan,
        foreground,
        muted,
        bright_red,
        bright_green,
        bright_yellow,
        bright_blue,
        bright_magenta,
        bright_cyan,
        bright_foreground,
    ]
    return [hex_to_rgb(c) for c in colors]


def palette_from_theme(slug: str) -> dict[str, Any]:
    slug = slugify(slug)
    if slug == DEFAULT_SLUG:
        rgb = list(VGA_RGB)
        return {
            "slug": DEFAULT_SLUG,
            "name": "Default",
            "background": rgb_to_hex(rgb[0]),
            "foreground": rgb_to_hex(rgb[7]),
            "bright_foreground": rgb_to_hex(rgb[15]),
            "muted": rgb_to_hex(rgb[8]),
            "accent": rgb_to_hex(rgb[2]),
            "red": rgb_to_hex(rgb[1]),
            "green": rgb_to_hex(rgb[2]),
            "yellow": rgb_to_hex(rgb[3]),
            "blue": rgb_to_hex(rgb[4]),
            "magenta": rgb_to_hex(rgb[5]),
            "cyan": rgb_to_hex(rgb[6]),
            "ansi": rgb,
            "vt_color": "0x07",
            "is_default": True,
        }

    directory = theme_dir(slug)
    if directory is None:
        raise FileNotFoundError(f"theme not found or missing colors.toml: {slug}")

    raw = resolved_colors(directory / "colors.toml")
    ansi = ansi16_from_theme(raw)
    background = parse_hex(raw.get("background", ""), "#1a1b26")
    foreground = parse_hex(raw.get("foreground", ""), "#a9b1d6")
    bright_foreground = parse_hex(
        raw.get("bright_foreground", raw.get("light_foreground", "")),
        lighten(foreground, 0.15),
    )
    muted = parse_hex(raw.get("muted", ""), lighten(background, 0.25))
    accent = parse_hex(raw.get("accent", raw.get("blue", "")), "#7aa2f7")

    return {
        "slug": slug,
        "name": pretty_name(slug),
        "background": background,
        "foreground": foreground,
        "bright_foreground": bright_foreground,
        "muted": muted,
        "accent": accent,
        "red": parse_hex(raw.get("red", ""), "#f7768e"),
        "green": parse_hex(raw.get("green", ""), accent),
        "yellow": parse_hex(raw.get("yellow", ""), "#e0af68"),
        "blue": parse_hex(raw.get("blue", ""), accent),
        "magenta": parse_hex(raw.get("magenta", ""), "#bb9af7"),
        "cyan": parse_hex(raw.get("cyan", ""), "#7dcfff"),
        "ansi": ansi,
        "vt_color": "0x07",
        "is_default": False,
    }


def vt_cmdline_params(palette: dict[str, Any]) -> str:
    ansi: list[tuple[int, int, int]] = palette["ansi"]
    reds = ",".join(str(c[0]) for c in ansi)
    greens = ",".join(str(c[1]) for c in ansi)
    blues = ",".join(str(c[2]) for c in ansi)
    vt_color = palette.get("vt_color", "0x07")
    return (
        f"vt.default_red={reds} "
        f"vt.default_grn={greens} "
        f"vt.default_blu={blues} "
        f"vt.color={vt_color}"
    )


def render_dropin(palette: dict[str, Any]) -> str:
    params = vt_cmdline_params(palette)
    lines = [
        BLOCK_START,
        f"# Omarchy TTY palette — managed by omavt ({PLUGIN_ID})",
        f"# theme: {palette['slug']}",
        "# Appearance → Extenders → Console. This file is the only thing omavt writes.",
        "# Removing it (Default) drops vt.default_* / vt.color only —",
        "# /etc/default/limine and omarchy-defaults.conf are never touched.",
        f'KERNEL_CMDLINE[default]+=" {params}"',
        BLOCK_END,
        "",
    ]
    return "\n".join(lines)


def setvtrgb_file_contents(palette: dict[str, Any]) -> str:
    """Hexadecimal setvtrgb FILE format (16 #RRGGBB lines)."""
    return "".join(rgb_to_hex(c) + "\n" for c in palette["ansi"])


def read_dropin() -> str | None:
    path = dropin_path()
    if path.is_file() and os.access(path, os.R_OK):
        return path.read_text(encoding="utf-8")
    if not path.exists():
        return None
    result = as_root(["cat", "--", str(path)])
    if result is None or result.returncode != 0:
        return None
    return result.stdout


def as_root(args: list[str]) -> subprocess.CompletedProcess | None:
    """One system command as root: directly when already root, else through
    sudo, and only from a terminal, where sudo can ask for the password.
    Never a script. None when there is no terminal to ask in."""
    if os.geteuid() == 0:
        return subprocess.run(args, check=False, capture_output=True, text=True)
    if not sys.stdin.isatty():
        return None
    return subprocess.run(["sudo", "--", *args], check=False, capture_output=True, text=True)


def _root_failed(what: str, result: subprocess.CompletedProcess | None) -> RuntimeError:
    if result is None:
        return RuntimeError(f"{what}: this needs root, and sudo can only ask in a terminal (omavt set <theme>)")
    err = (result.stderr or result.stdout or "").strip() or f"exit {result.returncode}"
    return RuntimeError(f"{what}: {err}")


def read_dropin_nosudo() -> str | None:
    """Picker path only — never block the menu open on a sudo password."""
    path = dropin_path()
    try:
        if path.is_file() and os.access(path, os.R_OK):
            return path.read_text(encoding="utf-8")
    except OSError:
        return None
    return None


def write_dropin(content: str) -> None:
    path = dropin_path()
    # A missing /etc folder is made by install -D below, as root; making it
    # here as you would fail before sudo is ever asked.
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        pass
    if path.parent.is_dir() and os.access(path.parent, os.W_OK) and (not path.exists() or os.access(path, os.W_OK)):
        atomic_write(path, content)
        return

    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        prefix="omavt-dropin.",
        suffix=".conf",
        delete=False,
    ) as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
        staged = handle.name

    # Two single commands, never a script: install a root-owned copy under
    # a temporary name beside the drop-in, then rename it into place.
    tmp = path.parent / f".{path.name}.omavt-new"
    try:
        result = as_root(["install", "-D", "-m", "644", "-o", "root", "-g", "root",
                          "-T", "--", staged, str(tmp)])
        if result is None or result.returncode != 0:
            raise _root_failed(f"failed to write {path}", result)
        result = as_root(["mv", "-f", "-T", "--", str(tmp), str(path)])
        if result is None or result.returncode != 0:
            as_root(["rm", "-f", "--", str(tmp)])
            raise _root_failed(f"failed to write {path}", result)
    finally:
        try:
            os.unlink(staged)
        except FileNotFoundError:
            pass


def dropin_owned(path: Path) -> bool:
    """True when the drop-in was written by omavt (or is an empty stub).

    The filename is omavt-unique, but the path lives under /etc and the file
    could have been hand-written. Default must never delete a file it does not
    own — same rule Chroma uses for environment.d.
    """
    try:
        text = path.read_text(encoding="utf-8")
        empty = path.stat().st_size == 0
    except OSError:
        return False
    return empty or BLOCK_START in text or "managed by omavt" in text


def remove_dropin() -> bool:
    path = dropin_path()
    if not path.exists():
        return False
    if not dropin_owned(path):
        note(f"keeping {path} (no omavt ownership marker)")
        return False
    if os.access(path.parent, os.W_OK) and os.access(path, os.W_OK):
        path.unlink()
        return True
    result = as_root(["rm", "-f", "--", str(path)])
    if result is None or result.returncode != 0:
        raise _root_failed(f"failed to remove {path}", result)
    return True


def apply_live_palette(palette: dict[str, Any]) -> None:
    """Best-effort live VT palette via setvtrgb (no reboot)."""
    if os.environ.get("OMAVT_SKIP_SETVTRGB"):
        return
    setvtrgb = shutil.which("setvtrgb")
    if not setvtrgb:
        return

    if palette.get("is_default"):
        as_root(["setvtrgb", "vga"])
        return

    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        prefix="omavt-vtrgb.",
        suffix=".txt",
        delete=False,
    ) as handle:
        handle.write(setvtrgb_file_contents(palette))
        handle.flush()
        staged = handle.name

    try:
        if os.access("/sys/module/vt/parameters/default_red", os.W_OK):
            subprocess.run([setvtrgb, staged], check=False, capture_output=True, text=True)
        else:
            as_root(["setvtrgb", staged])
    finally:
        try:
            os.unlink(staged)
        except FileNotFoundError:
            pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=False, capture_output=True, text=True)


def _priv(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Omarchy's boot tools as root. They're named bare, so sudo finds them on
    its own secure_path (root's to change), never through your PATH. Tests
    run fake tools from a temp PATH, without sudo."""
    if os.environ.get("OMAVT_SKIP_LIMINE"):
        return _run(cmd)
    result = as_root([Path(cmd[0]).name, *cmd[1:]])
    if result is None:
        raise _root_failed(f"{Path(cmd[0]).name}", None)
    return result


def boot_backend() -> str:
    tool = shutil.which("omarchy-boot-backend")
    if not tool:
        return "unknown"
    result = _run([tool])
    if result.returncode != 0:
        return "unknown"
    return (result.stdout or "").strip() or "unknown"


def managed_boot_backends() -> list[str]:
    tool = shutil.which("omarchy-boot-backend")
    if not tool:
        return []
    result = _run([tool, "--managed"])
    if result.returncode != 0:
        return []
    return [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]


def persistent_backend_mode() -> str:
    """How to persist VT kernel params.

    Omarchy 4.6+: use omarchy-boot-cmdline / omarchy-boot-rebuild (managed
    limine + systemd-boot). No legacy limine-only fallback.
    """
    forced = (os.environ.get("OMAVT_BACKEND_MODE") or "").strip()
    if forced in {"omarchy-boot-cmdline", "none"}:
        return forced

    if shutil.which("omarchy-boot-cmdline"):
        backends = managed_boot_backends()
        if any(b in {"limine", "systemd-boot"} for b in backends):
            return "omarchy-boot-cmdline"
    return "none"


def rebuild_boot(*, quiet: bool = False) -> None:
    if os.environ.get("OMAVT_SKIP_LIMINE"):
        return
    mode = persistent_backend_mode()
    if mode == "omarchy-boot-cmdline":
        tool = shutil.which("omarchy-boot-rebuild")
        if not tool:
            note("omarchy-boot-rebuild not found — cmdline written; rebuild boot images yourself")
            return
        if not quiet:
            note("Rebuilding boot images — keep this window open until it finishes...")
        result = _priv([tool])
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "").strip() or f"exit {result.returncode}"
            raise RuntimeError(f"omarchy-boot-rebuild failed: {err}")
        return

    note("no supported boot backend detected — skipped persistent boot rebuild")


def rebuild_limine() -> None:
    # Backward-compatible name used by older code paths.
    rebuild_boot()


def persistent_apply(palette: dict[str, Any], slug: str, *, quiet: bool = False) -> tuple[str, str]:
    """Persist VT palette for next boot. Returns (mode, detail)."""
    mode = persistent_backend_mode()
    params = vt_cmdline_params(palette)

    if mode == "omarchy-boot-cmdline":
        tool = shutil.which("omarchy-boot-cmdline")
        assert tool
        result = _priv([tool, "set", "omavt-colors", params])
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "").strip() or f"exit {result.returncode}"
            raise RuntimeError(f"omarchy-boot-cmdline set failed: {err}")
        rebuild_boot(quiet=quiet)
        return mode, "omarchy-boot-cmdline (omavt-colors)"

    return mode, "not persisted (no supported Omarchy boot cmdline backend)"


def persistent_remove_default(*, quiet: bool = False) -> tuple[str, bool]:
    mode = persistent_backend_mode()
    removed = False

    if mode == "omarchy-boot-cmdline":
        tool = shutil.which("omarchy-boot-cmdline")
        assert tool
        result = _priv([tool, "unset", "omavt-colors"])
        if result.returncode != 0:
            err = (result.stderr or result.stdout or "").strip() or f"exit {result.returncode}"
            raise RuntimeError(f"omarchy-boot-cmdline unset failed: {err}")
        removed = True
        rebuild_boot(quiet=quiet)
        return mode, removed

    return mode, removed


# omarchy-menu-images serves 1536×864 then crops to a 768×475 tile
# (PreserveAspectCrop — shaves the sides). Keep session + strip inside ~8%
# horizontal margins so the carousel does not eat the getty text.
MOCKUP_SIZE = (1536, 864)
SAFE_X = 120
SAFE_Y = 56
# Bump when render_mockup chrome changes so cached tiles re-draw.
MOCKUP_LAYOUT_VERSION = "8"


def _preview_fingerprint(slug: str) -> str:
    who = "|".join(console_identity())
    if slugify(slug) == DEFAULT_SLUG:
        return f"layout:{MOCKUP_LAYOUT_VERSION}|default|who:{who}"
    directory = theme_dir(slug)
    colors = (directory / "colors.toml") if directory else None
    return f"layout:{MOCKUP_LAYOUT_VERSION}|colors:{_input_token(colors)}|who:{who}"


def console_identity() -> tuple[str, str, str]:
    """Your login name, host name and shell, as the console would show them.

    Read locally for the picker's pictures only. Repo pictures use
    OMAVT_SAMPLE_IDENTITY=1 (omarchy@omarchy, bash), so nobody's own names
    end up published.
    """
    if os.environ.get("OMAVT_SAMPLE_IDENTITY") == "1":
        return ("omarchy", "omarchy", "bash")
    import pwd
    import socket

    try:
        entry = pwd.getpwuid(os.getuid())
        user, shell = entry.pw_name, Path(entry.pw_shell or "bash").name
    except (KeyError, OSError):
        user, shell = "omarchy", "bash"
    host = (socket.gethostname() or "omarchy").split(".")[0]
    return (user[:24] or "omarchy", host[:24] or "omarchy", shell or "bash")


def tty_banner(tty: str = "tty1") -> str:
    """Match getty banner: Omarchy <uname -r> (ttyN). Nested VM often lands on tty1."""
    try:
        release = subprocess.check_output(
            ["uname", "-r"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.SubprocessError):
        release = "7.2.5-3-omarchy"
    return f"Omarchy {release} ({tty})"


@lru_cache(maxsize=None)
def try_font(size: int) -> ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/liberation/LiberationMono-Regular.ttf",
        "/usr/share/fonts/Adwaita/AdwaitaMono-Regular.ttf",
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/noto/NotoSansMono-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


# Omarchy's wordmark, split into its letters by column for fastfetch-style
# per-letter colors: O, M (with its crown), A, R, C, H, Y.
_LOGO_LETTER_COLUMNS = (0, 10, 26, 38, 49, 60, 72)
_LOGO_LETTER_COLORS = (1, 3, 2, 6, 4, 5, 11)
_LOGO_FALLBACK = ["OMARCHY"]


def _omarchy_logo() -> list[str]:
    try:
        text = (omarchy_path() / "logo.txt").read_text(encoding="utf-8")
    except OSError:
        return _LOGO_FALLBACK
    lines = text.rstrip("\n").splitlines()
    return lines or _LOGO_FALLBACK


@lru_cache(maxsize=None)
def _tty_font(bold: bool = False) -> ImageFont.ImageFont:
    """Terminus bold at 32 px: the kernel's own console font (TER16x32) on
    screens of 2560x1440 and up, pixel for pixel. The console has one
    weight, so "bold" text differs only by its bright color. Mono fallback."""
    name = "ter-u32b.otb"
    for folder in ("/usr/share/fonts/misc", "/usr/share/fonts/terminus"):
        path = Path(folder) / name
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size=32)
            except OSError:
                pass
    return try_font(26)


def render_mockup(
    palette: dict[str, Any],
    dest: Path,
    size: tuple[int, int] = MOCKUP_SIZE,
) -> Path:
    """A console session wearing the theme's 16 TTY colors (or VGA's).

    A login, then fastfetch: Omarchy's wordmark with one color per letter,
    a few info lines, and fastfetch's two rows of color blocks, drawn in
    the kernel's Terminus 16x32 bold on a 96-column grid like a real 1536-wide console. The
    wordmark and blocks span the middle of the tile, so the Appearance
    picker's narrow side stripes still show several of the theme's colors.
    Illustrative, not a framebuffer capture.
    """
    w, h = size
    ansi: list[tuple[int, int, int]] = palette["ansi"]
    bg, fg = ansi[0], ansi[7]

    img = Image.new("RGB", size, bg)
    draw = ImageDraw.Draw(img)
    regular, bold = _tty_font(False), _tty_font(True)
    cell = max(1, int(round(draw.textlength("M", font=regular))))
    row_h = 32
    # The expanded picker card is slanted and cropped: anything left of
    # x≈121 or right of x≈1415 is cut at one corner, so start at 128.
    left = 128
    top = 24

    def text_at(col: int, row: int, text: str, color: tuple[int, int, int], font=regular) -> None:
        draw.text((left + col * cell, top + row * row_h), text, font=font, fill=color)

    user, host, shell = console_identity()
    row = 0
    text_at(0, row, tty_banner("tty1"), ansi[15], bold); row += 2
    text_at(0, row, f"{host} login: {user}", fg); row += 1
    text_at(0, row, "Password:", fg); row += 1
    text_at(0, row, "~", ansi[4], bold); text_at(2, row, ">", ansi[2], bold)
    text_at(4, row, "fastfetch", fg); row += 2

    logo = _omarchy_logo()
    logo_col = max(0, ((w - 2 * left) // cell - max(len(line) for line in logo)) // 2)
    bounds = list(_LOGO_LETTER_COLUMNS) + [10_000]
    for line in logo:
        for index, color_index in enumerate(_LOGO_LETTER_COLORS):
            start, end = bounds[index], bounds[index + 1]
            chunk = line[start:end]
            if chunk.strip():
                text_at(logo_col + start, row, chunk, ansi[color_index], bold)
        row += 1
    row += 1

    info = [
        ("OS", "Omarchy " + (platform.machine() or "x86_64")),
        ("Kernel", "Linux " + (tty_banner("tty1").split(" ") + ["", "omarchy"])[1]),
        ("Shell", shell),
    ]
    info_col = logo_col
    text_at(info_col, row, user, ansi[4], bold)
    text_at(info_col + len(user), row, "@", fg)
    text_at(info_col + len(user) + 1, row, host, ansi[4], bold)
    row += 1
    for key, value in info:
        text_at(info_col, row, key, ansi[4], bold)
        text_at(info_col + len(key), row, ": " + value, fg)
        row += 1
    row += 1

    block_cols = max(3, (max(len(line) for line in logo)) // 8)
    for base in (0, 8):
        for index in range(8):
            x0 = left + (logo_col + index * block_cols) * cell
            y0 = top + row * row_h
            draw.rectangle((x0, y0, x0 + block_cols * cell - 1, y0 + row_h - 1), fill=ansi[base + index])
        row += 1
    row += 1

    text_at(0, row, "~", ansi[4], bold); text_at(2, row, ">", ansi[2], bold)
    cursor_x = left + 4 * cell
    cursor_y = top + row * row_h
    draw.rectangle((cursor_x, cursor_y + 4, cursor_x + cell - 1, cursor_y + row_h - 4), fill=fg)

    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest, format="PNG", compress_level=3)
    return dest


def preview_path(slug: str) -> Path:
    return paths()["cache"] / "previews" / f"{slugify(slug)}.png"


def generate_preview(slug: str, *, force: bool = False) -> Path:
    dest = preview_path(slug)
    fp = _preview_fingerprint(slug)
    if not force and _preview_fresh(dest, fp):
        return dest
    palette = palette_from_theme(slug)
    render_mockup(palette, dest)
    _write_preview_meta(dest, fp)
    return dest


def _preload_render() -> None:
    """Import Pillow before forking so every worker inherits it."""
    Image._load()


def generate_all_previews() -> list[Path]:
    out: list[Path] = []
    preview_root = paths()["cache"] / "previews"
    preview_root.mkdir(parents=True, exist_ok=True)
    wanted = list(list_picker_slugs())
    wanted_set = set(wanted)
    for existing in preview_root.glob("*.png"):
        if existing.stem not in wanted_set:
            existing.unlink(missing_ok=True)
            _preview_meta_path(existing).unlink(missing_ok=True)
    dirty = [
        slug
        for slug in wanted
        if not _preview_fresh(preview_path(slug), _preview_fingerprint(slug))
    ]
    if not dirty:
        return out
    _preload_render()
    # Respect CPU affinity (containers, taskset); fall back on older Pythons.
    cpus = getattr(os, "process_cpu_count", os.cpu_count)() or 2
    workers = max(1, min(len(dirty), cpus))
    from concurrent.futures import as_completed  # only when rendering
    with _preview_pool(workers) as pool:
        futures = {
            pool.submit(generate_preview, slug, force=True): slug for slug in dirty
        }
        for fut in as_completed(futures):
            slug = futures[fut]
            try:
                out.append(fut.result())
            except Exception as error:  # noqa: BLE001
                note(f"preview {slug}: {error}")
    return out


# ---------------------------------------------------------------------------
# Starship TTY profile + bashrc snippet (portable; backs off when a legacy OmaTTY block owns it)
# ---------------------------------------------------------------------------

STARSHIP_TTY = """# TTY-safe Starship profile — managed by omavt ({plugin}).
# Loaded only on real virtual consoles (/dev/tty*) via the bashrc snippet.
# Glyphs that tofu on bitmap console fonts are swapped for plain ASCII.

add_newline = true
command_timeout = 200
format = "[$directory$git_branch$git_status]($style)$character"

[character]
error_symbol = "[x](bold cyan)"
success_symbol = "[>](bold cyan)"

[directory]
truncation_length = 2
truncation_symbol = ".../"
repo_root_style = "bold cyan"
repo_root_format = "[$repo_root]($repo_root_style)[$path]($style)[$read_only]($read_only_style) "

[git_branch]
format = "[$branch]($style) "
style = "italic cyan"

[git_status]
format     = '[$all_status]($style)'
style      = "cyan"
ahead      = "^${{count}} "
diverged   = "<>^${{ahead_count}}v${{behind_count}} "
behind     = "v${{count}} "
conflicted = "! "
up_to_date = "= "
untracked  = "? "
modified   = "* "
stashed    = ""
staged     = ""
renamed    = ""
deleted    = ""
""".format(plugin=PLUGIN_ID)


STARSHIP_SNIPPET = """# Prefer a TTY-safe starship profile on real virtual consoles so desktop glyphs
# do not render as tofu under bitmap console fonts.
if [[ -z ${STARSHIP_CONFIG:-} ]]; then
  _omavt_tty="$(tty 2>/dev/null || true)"
  if [[ ${_omavt_tty} == /dev/tty* ]]; then
    export STARSHIP_CONFIG="${OMAVT_STARSHIP:-__STARSHIP_PATH__}"
  fi
  unset _omavt_tty
fi
"""

BASHRC_START = "# omavt:start"
BASHRC_END = "# omavt:end"


def _omatty_starship_present() -> bool:
    h = home()
    bashrc = h / ".bashrc"
    if bashrc.is_file():
        try:
            txt = bashrc.read_text(encoding="utf-8")
        except OSError:
            txt = ""
        if "# omatty:start" in txt:
            return True
    plugin = h / ".config/omarchy/plugins/io.github.alxwolfenstein97.omatty"
    return plugin.is_dir()


def install_starship_tty(*, quiet: bool = False) -> None:
    if _omatty_starship_present():
        if not quiet:
            note("OmaTTY starship TTY profile detected; leaving it in place")
        return
    cfg = paths().get("config", home() / ".config/omarchy/omavt")
    cfg.mkdir(parents=True, exist_ok=True)
    starship_path = cfg / "starship-tty.toml"
    prebak = cfg / "starship-tty.toml.omavt-prebak"
    managed_marker = "managed by omavt"

    if starship_path.is_file():
        try:
            existing = starship_path.read_text(encoding="utf-8")
        except OSError:
            existing = ""
        if managed_marker not in existing.lower():
            if not prebak.is_file():
                prebak.write_text(existing, encoding="utf-8")
                if not quiet:
                    note(f"preserved existing starship profile → {prebak}")

    atomic_write(starship_path, STARSHIP_TTY)

    snippet = STARSHIP_SNIPPET.replace("__STARSHIP_PATH__", str(starship_path))
    bashrc = home() / ".bashrc"
    existing = bashrc.read_text(encoding="utf-8") if bashrc.is_file() else ""
    existing = remove_marked(existing, BASHRC_START, BASHRC_END)
    # Also don't duplicate if somehow present; remove_marked handled.
    block = f"{BASHRC_START}\n{snippet.rstrip()}\n{BASHRC_END}\n"

    marker = 'source "$OMARCHY_PATH/default/bash/rc"'
    if marker in existing:
        existing = existing.replace(marker, block + "\n" + marker, 1)
    else:
        if existing and not existing.endswith("\n"):
            existing += "\n"
        existing = existing + "\n" + block

    atomic_write(bashrc, existing)
    if not quiet:
        note(f"starship TTY profile → {starship_path}")
        note(f"bashrc snippet → {bashrc}")


def uninstall_starship_tty() -> None:
    bashrc = home() / ".bashrc"
    if bashrc.is_file():
        content = bashrc.read_text(encoding="utf-8")
        if BASHRC_START in content:
            atomic_write(bashrc, remove_marked(content, BASHRC_START, BASHRC_END))
    cfg = home() / ".config/omarchy/omavt"
    starship = cfg / "starship-tty.toml"
    prebak = cfg / "starship-tty.toml.omavt-prebak"
    managed_marker = "managed by omavt"
    if starship.is_file():
        try:
            text = starship.read_text(encoding="utf-8")
        except OSError:
            text = ""
        if managed_marker in text.lower():
            starship.unlink(missing_ok=True)
            if prebak.is_file():
                prebak.rename(starship)
    if cfg.is_dir():
        try:
            next(cfg.iterdir())
        except StopIteration:
            try:
                cfg.rmdir()
            except OSError:
                pass
        except OSError:
            pass

def set_theme(slug: str, *, quiet: bool = False, dry_run: bool = False) -> int:
    slug = slugify(slug)
    if slug != DEFAULT_SLUG and theme_dir(slug) is None:
        note(f"theme not found: {slug}")
        return 1

    palette = palette_from_theme(slug)
    mode = persistent_backend_mode()

    if slug == DEFAULT_SLUG:
        if dry_run:
            sys.stdout.write(f"# default → remove omavt VT color config (backend: {mode})\n")
            existing = read_dropin()
            if existing:
                sys.stdout.write(existing)
            elif shutil.which("omarchy-boot-cmdline"):
                r = _run([shutil.which("omarchy-boot-cmdline"), "get", "omavt-colors"])
                if (r.stdout or "").strip():
                    sys.stdout.write((r.stdout or "").rstrip() + "\n")
                else:
                    sys.stdout.write("# (no omavt cmdline group present)\n")
            else:
                sys.stdout.write("# (no omavt config present)\n")
            return 0

        if not quiet:
            note("Applying default VT colors...")
        mode, removed = persistent_remove_default(quiet=quiet)
        apply_live_palette(palette)

        state = paths()["state"]
        state.mkdir(parents=True, exist_ok=True)
        atomic_write(state / "current", DEFAULT_SLUG + "\n")
        (state / "last-dropin.conf").unlink(missing_ok=True)

        if not quiet:
            if removed:
                note(f"removed omavt VT color config via {mode}")
            else:
                note(f"no omavt-owned VT color config to remove (backend: {mode})")
            if mode == "none":
                note("no supported boot backend detected; live VT palette reset only (not persisted)")
            else:
                note("custom cmdline / omarchy-defaults left untouched; reboot for cold VT")
        return 0

    content = render_dropin(palette)
    if dry_run:
        sys.stdout.write(f"# backend: {mode}\n")
        if mode == "omarchy-boot-cmdline":
            sys.stdout.write("# would run: sudo omarchy-boot-cmdline set omavt-colors '<vt params>'\n")
            sys.stdout.write(f"# params: {vt_cmdline_params(palette)}\n")
        else:
            sys.stdout.write(content)
        return 0

    if not quiet:
        note(f"Applying {pretty_name(slug)} VT colors...")
    mode, detail = persistent_apply(palette, slug, quiet=quiet)
    apply_live_palette(palette)

    state = paths()["state"]
    state.mkdir(parents=True, exist_ok=True)
    atomic_write(state / "current", slug + "\n")
    atomic_write(state / "last-dropin.conf", content)

    # Keep TTY-safe starship profile in place (backs off on a legacy OmaTTY block).
    install_starship_tty(quiet=True)

    if not quiet:
        note(f"VT colors ← {pretty_name(slug)} ({detail})")
        if mode == "none":
            note("live VT palette applied, but no supported boot backend was detected so it was not persisted for next boot")
        elif mode == "omarchy-boot-cmdline":
            note("persisted via omarchy-boot-cmdline; reboot for cold VT")
    return 0


def menu_action() -> str:
    switcher = plugin_dir() / "bin" / "omavt-switcher"
    setter = plugin_dir() / "bin" / "omavt-set"
    return (
        f'theme="$({switcher})"; '
        f'if [[ $theme == default ]]; then '
        f'omarchy-launch-floating-terminal-with-presentation "{setter} default"; '
        f'elif [[ -n $theme ]]; then '
        f'omarchy-launch-floating-terminal-with-presentation '
        f'"{setter} $(printf %q "$theme")"; '
        f'fi'
    )


def install_menu_entry() -> None:
    path = paths()["menu"]
    content = path.read_text(encoding="utf-8") if path.is_file() else "{\n}\n"
    content = remove_marked(content, MENU_START, MENU_END)
    entries = [
        (
            "appearance.extenders.ttycolors",
            {
                "icon": "󰯂",
                "label": "Console",
                "aliases": ["console", "ttycolors", "tty-theme", "tty", "colors", "colours", "vt", "console-color", "vtrgb"],
                "description": "Color the text console from any Omarchy theme (asks for your password)",
                "action": menu_action(),
            },
        )
    ]
    brace = content.find("{")
    if brace < 0:
        raise RuntimeError(f"menu config has no root object: {path}")
    body = [MENU_START]
    for key, value in entries:
        body.append(f"  {json.dumps(key)}: {json.dumps(value, ensure_ascii=False)},")
    body.append(MENU_END)
    insertion = "\n".join(body) + "\n"
    updated = content[: brace + 1] + "\n" + insertion + content[brace + 1 :]
    atomic_write(path, ensure_extender_parent(updated))


    normalize_style_extender_menu_order(path)


def uninstall_menu_entry() -> None:
    omakit.uninstall_menu_entry(paths()["menu"], MENU_START, MENU_END)


def cmd_list(_: argparse.Namespace) -> int:
    for slug in list_picker_slugs():
        print(slug)
    return 0


def cmd_current(_: argparse.Namespace) -> int:
    slug = current_omavt_slug()
    if not slug:
        # Infer from drop-in theme tag when state is missing.
        existing = read_dropin()
        if existing:
            match = re.search(r"^# theme:\s*(\S+)", existing, re.M)
            if match:
                print(match.group(1))
                return 0
            print("custom")
            return 0
        print(DEFAULT_SLUG)
        return 0
    print(slug)
    return 0


def cmd_preview(args: argparse.Namespace) -> int:
    if args.theme:
        slug = slugify(args.theme)
        if slug != DEFAULT_SLUG and theme_dir(slug) is None:
            note(f"theme not found: {args.theme}")
            return 1
        path = generate_preview(slug)
        _prewarm_picker_cache(path.parent)
        print(path)
        return 0
    written = generate_all_previews()
    _prewarm_picker_cache(paths()["cache"] / "previews")
    print(len(written))
    return 0


def cmd_set(args: argparse.Namespace) -> int:
    return set_theme(args.theme, quiet=args.quiet, dry_run=args.dry_run)


def cmd_show(args: argparse.Namespace) -> int:
    slug = slugify(args.theme)
    if slug != DEFAULT_SLUG and theme_dir(slug) is None:
        note(f"theme not found: {slug}")
        return 1
    palette = palette_from_theme(slug)
    if slug == DEFAULT_SLUG:
        sys.stdout.write("# default → remove color drop-in only\n")
        return 0
    sys.stdout.write(render_dropin(palette))
    return 0


def cmd_switcher(_: argparse.Namespace) -> int:
    generate_all_previews()
    preview_dir = paths()["cache"] / "previews"
    current = current_omavt_slug()
    if not current:
        existing = read_dropin_nosudo()
        current = DEFAULT_SLUG if not existing else None
    selected = ""
    if current and (preview_dir / f"{current}.png").is_file():
        selected = str(preview_dir / f"{current}.png")

    cmd = [
        "omarchy-menu-images",
        # Our tiles are already 1536×864. Let the picker draw them immediately
        # and warm omarchy-menu-images' JPEG cache in the background instead of
        # blocking the open on a thumbnail pass.
        "--lazy-thumbnails",
        "--print-name",
        "--show-labels",
        "--filterable",
    ]
    if selected:
        cmd.extend(["--selected", selected])
    cmd.append(str(preview_dir))

    try:
        result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    except FileNotFoundError:
        note("omarchy-menu-images not found")
        return 1

    choice = (result.stdout or "").strip()
    if result.returncode != 0 and not choice:
        return result.returncode or 1
    if choice:
        print(choice)
    return 0


def cmd_install_menu(_: argparse.Namespace) -> int:
    install_menu_entry()
    note(f"menu entry → {paths()['menu']}")
    return 0


def cmd_uninstall_menu(_: argparse.Namespace) -> int:
    uninstall_menu_entry()
    return 0


def cmd_install_starship(_: argparse.Namespace) -> int:
    install_starship_tty()
    return 0


def cmd_uninstall_starship(_: argparse.Namespace) -> int:
    uninstall_starship_tty()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="omavt", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List default + Omarchy theme slugs").set_defaults(func=cmd_list)
    sub.add_parser("current", help="Print the last applied omavt theme slug").set_defaults(
        func=cmd_current
    )

    preview = sub.add_parser("preview", help="Render TTY session mockup PNG(s)")
    preview.add_argument("theme", nargs="?", help="Theme slug; omit for all")
    preview.set_defaults(func=cmd_preview)

    show = sub.add_parser("show", help="Print the managed VT color config")
    show.add_argument("theme", help="Theme slug or 'default'")
    show.set_defaults(func=cmd_show)

    setter = sub.add_parser("set", help="Apply/remove VT colors (sudo)")
    setter.add_argument("theme", help="Theme slug or 'default'")
    setter.add_argument("--quiet", action="store_true")
    setter.add_argument("--dry-run", action="store_true", help="Print planned VT color change / removal")
    setter.set_defaults(func=cmd_set)

    sub.add_parser("switcher", help="Open image picker; print chosen slug").set_defaults(
        func=cmd_switcher
    )
    sub.add_parser("install-menu", help="Add Appearance → Extenders → Console").set_defaults(
        func=cmd_install_menu
    )
    sub.add_parser("uninstall-menu", help="Remove Appearance → Extenders → Console").set_defaults(
        func=cmd_uninstall_menu
    )
    sub.add_parser("install-starship", help="Install TTY-safe Starship profile (backs off on a legacy OmaTTY block)").set_defaults(
        func=cmd_install_starship
    )
    sub.add_parser("uninstall-starship", help="Remove omavt-owned Starship TTY profile/snippet").set_defaults(
        func=cmd_uninstall_starship
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except BrokenPipeError:
        return 0
    except Exception as exc:  # noqa: BLE001 — CLI surface
        note(str(exc))
        return 1


if __name__ == "__main__":
    sys.exit(main())
