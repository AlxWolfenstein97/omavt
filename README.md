# OmaVT

**Omarchy themes your desktop. OmaVT carries the same palette into the virtual
console — VT-session mockups in the Appearance menu, then `vt.default_*` on the
kernel command line.**

![OmaVT — Hackerman TTY session mockup with VT palette strip](preview.png)

## Why a TTY theme picker

Stock Omarchy paints Hyprland, graphical terminals, Plymouth unlock, and (with
OmaBoot) the Limine menu. Drop to Ctrl+Alt+F3 after a bad splash, a single-GPU
passthrough VM hop, or just because you like living on `/dev/tty*`, and you get
classic VGA gray. Your desktop wears Vantablack or Hackerman; the console still
looks like 1987.

OmaVT closes that gap so the **same colors** show up when:

- Plymouth has been tinkered into an early quit and you land on a text prompt
- You leave a VFIO / VM-curator machine and the TTY hops you back toward SDDM
- You want big Terminus faces (OmaTTY) *and* a theme palette that matches boot
  and unlock — cohesive from Limine → Plymouth → getty → desktop
- Something like `cliamp` is whipping the console and you still want it pretty

Pair with [OmaTTY](https://github.com/AlxWolfenstein97/omatty) for font size /
accessibility; OmaVT is the palette half of that story.

## Goals (and honest limits)

These plugins extend Omarchy’s theme system **without requiring theme
authors — or you — to ship anything extra**. Official themes, your forks, and
third-party installs all work as long as they have a `colors.toml`. That
“every theme” contract is intentional: once the desktop can follow farther,
making *another* theme is more worth it. Longer origin / stop-line:
[Chroma](https://github.com/AlxWolfenstein97/chroma).

| Goal | What that means here |
|------|----------------------|
| Zero extra assets | No `preview-tty.png`, no per-theme VT files. Colors come from `colors.toml` alone. |
| Extreme compatibility | Stock + user + foreign themes all appear in the picker automatically. |
| True Theme Vibe | Top-left getty session + 16-color strip from `colors.toml` / VGA Default. **Much closer** to a real TTY than a framed fake window — still not a live `/dev/tty` capture. |
| Carousel-safe | Mockups are 1536×864 with ~8% side inset (SAFE_X=120). Session stays top-left *inside* that margin so the 768×475 tile crop does not shave getty text. |
| Snappy pickers | Mockups warm in parallel across CPU cores and **skip tiles whose `colors.toml` (and layout version) haven’t changed** — reopen is near-instant. On par with Omarchy’s stock Appearance carousels. |

We are **not** putting WYSIWYG screenshots in themes. Themes stay palette-only;
OmaVT draws the session itself. Same True Theme Vibe idea as
[OmaBoot](https://github.com/AlxWolfenstein97/omaboot).

### Why a picker (and no theme-set hook)?

VT colors hitch a ride on the kernel cmdline and want a password — not a
silent sync on every desktop theme flip. The carousel exists so you can preview
the console palette across **all** installed themes without rebooting for each
guess. Pair with OmaTTY for fonts; same preview-first pattern as OmaBoot /
OmaOBS.

## What you get

- **Appearance → Extenders → TTYColors** — labelled image picker (`omarchy-menu-images`).
- **Live theme discovery** — every Omarchy theme with a `colors.toml`.
- **Default tile** — stock VGA. Picking it **removes only** the OmaVT color
  drop-in so you can switch back without rewriting anything else. A
  hand-written file at that path is left alone — removal requires the
  `# omavt:start` / `managed by omavt` marker (or an empty stub).
- **Safe cmdline patch (bootloader-aware)** — uses Omarchy’s boot cmdline API
  (`omarchy-boot-cmdline` / `omarchy-boot-rebuild`) when available, so it works
  with the boot backends Omarchy manages (Limine and systemd-boot). On older
  Limine-only setups it falls back to the legacy
  `/etc/limine-entry-tool.d/omavt-colors.conf` drop-in. It only manages
  `vt.default_red` / `vt.default_grn` / `vt.default_blu` / `vt.color`; it does
  not touch your other kernel params.
- **Live try** — `setvtrgb` when available; cold consoles need a reboot for the
  cmdline to stick.
- **No theme-set hook** — applying needs a password; pick when you mean it.

## Mockups: True Theme Vibe (shared session with OmaTTY)

Limine / TTY have no headless renderer worth depending on, and themes will not
ship console screenshots. The drawer paints one getty session, then recolors
it from each theme’s palette (plus a VGA **Default** tile).

**How it was done**

1. Nested Omarchy-in-Omarchy QEMU cannot Ctrl+Alt+F3 (no GPU passthrough — that
   hops the **host**). Disable SDDM in the guest, land on **tty1**, log in as
   a demo user, run the single-GPU passthrough starter path.
2. Trace that chrome in Pillow: top-left banner / login / `~ >` command, block
   cursor, 16-color strip at the bottom. Same session script as
   [OmaTTY](https://github.com/AlxWolfenstein97/omatty) (fonts use real PSF
   glyphs on the same lines).
3. Recolor from every installed theme’s `colors.toml`. Themes stay
   palette-only; the plugin owns the art.

**Compare — real default TTY vs generated Default mockup:**

| Real getty (QEMU, stock VGA / tty1) | OmaVT Default mockup |
| --- | --- |
| ![Real Omarchy TTY on tty1 — QEMU reference](reference-tty-default.png) | ![OmaVT Default mockup — same session, VGA palette + strip](preview-default.png) |

Hero at the top is the same session on **Hackerman**. Pair with OmaTTY when you
want the face size to match that path too.


## Marketplace consent (hooks & Appearance menu)

Installing the plugin only drops the code. Appearance menu rows and theme-set hooks
edit your Omarchy config, so they stay **opt-in**.

**Fast path (no prompts)** — from your home folder:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/install.sh --yes
```

`--yes` means: I consent — arm everything this plugin supports, skip Y/n. Interactive `./install.sh` (no `--yes`) still asks — Workshop-safe; `--yes` / arm-all are optional shortcuts.
Appearance menu helper: `./tools/install-style-menu.sh --yes`.

**Arm the whole family in one shot** (arms only what’s already installed — omit any `plugin add` you don’t want):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/arm-all-family.sh
```

**Full wipe (this plugin)** — same ease as `install.sh --yes`
(full teardown + `plugin remove`; ledger-only `pkg drop` — only packages this install
recorded pulling; pre-existing deps stay; drop may fail and the package stays if something
else still needs it — e.g. you installed Goverlay after we pulled Pillow — that’s fine):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/uninstall.sh --yes
```

**Wipe the whole family** (runs each plugin’s `uninstall.sh --yes` — same full
teardown as a single-plugin wipe; ledger-only pkg drops, no blanket shared-dep sweep —
drop may fail and stay if something else still requires the package):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh
# optional OCD: add --purge-tombstones (see Tombstones below)
```

### Tombstones (after wipe)

Harmless sticky note at `~/.local/state/omarchy/<plugin>/uninstalled`. The next
install (quiet or loud) uses it to clear same-session `/run` package-prompt
stamps / shared Pillow claims, then deletes the note. Logout/reboot clears those
stamps anyway. The menu entry stays off after wipe because armed state is gone — not
because of the stone. Normal boom-out → loud boom-in (arm-all) does **not** need
`--purge-tombstones`.

Optional OCD wipe of the notes themselves:

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.chroma/tools/wipe-all-family.sh --purge-tombstones
```


Interactive `./install.sh` still asks [Y/n] if you prefer. Quiet shell restarts
only restore what you already armed. `./uninstall.sh --yes` is a full wipe for
that plugin (same teardown family wipe runs); without `--yes` you get TTY
prompts for optional package drops.



## Install

Workshop-style one paste (enable + integrate; installer asks [Y/n]):

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omavt.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/install.sh
```

That clones into `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt` and arms hooks and the Appearance menu after you
confirm. Skip prompts: `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/install.sh --yes`.

Or from an existing checkout:

```bash
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/install.sh
omarchy plugin enable io.github.alxwolfenstein97.omavt
```


## Boot backend support (4.6-aware)

OmaVT persists VT palette kernel params via Omarchy’s boot layer (not a custom
bootloader-specific hack):

- **Omarchy 4.6+ (preferred):** `omarchy-boot-cmdline set/unset omavt-colors` +
  `omarchy-boot-rebuild` (works for Omarchy-managed **Limine** and **systemd-boot** backends).
- **Legacy Limine-only fallback:** writes `/etc/limine-entry-tool.d/omavt-colors.conf` + `limine-update` when the Omarchy cmdline API is unavailable.
- **No supported backend:** live palette can still be applied with `setvtrgb` for the current session, but OmaVT won’t guess boot persistence.

**Secure Boot / safety:** OmaVT only manages VT color kernel params (`vt.default_*`, `vt.color`). It does not touch Secure Boot keys/signing. Boot image rebuild behavior is delegated to Omarchy (`omarchy-boot-rebuild`), so follow your normal Omarchy/Secure Boot flow.

## How it works

1. `bin/omavt-switcher` renders PNG mockups into
   `~/.cache/omarchy/omavt/previews/` (including `default.png`), then opens
   `omarchy-menu-images`.
2. On selection, the menu launches Omarchy’s floating terminal running `omavt-set`
   (same privilege pattern as Unlock). Install / uninstall / arm-all / wipe use
   the same TTY.
3. A themed pick persists the VT palette through Omarchy’s boot cmdline layer
   when available (`omarchy-boot-cmdline set omavt-colors ...` + `omarchy-boot-rebuild`),
   which covers Limine and systemd-boot managed by Omarchy. On older Limine-only
   setups it falls back to writing `/etc/limine-entry-tool.d/omavt-colors.conf`
   and running `limine-update`. **Default** removes only OmaVT’s managed config
   (and only deletes a legacy drop-in file when it carries the OmaVT marker; a
   hand-written file is kept). It does not restore stock Omarchy cmdline snippets.
   Rebuild is for the *next* cold boot / future hops, not the live retint.
4. `setvtrgb` applies the palette **live** when you can hop to a TTY — often
   enough to preview without rebooting. Pair with
   [OmaTTY](https://github.com/AlxWolfenstein97/omatty) for a fat console face
   (DRM reapply keeps SDDM reachable after VFIO).

CLI:

```sh
omavt list
omavt preview              # warm all mockups
omavt switcher             # picker → prints slug
omavt show tokyo-night     # print managed drop-in
omavt set tokyo-night      # write drop-in (sudo)
omavt set default          # remove color drop-in only
omavt set tokyo-night --dry-run
omavt current
```

## Disable vs remove

| Action | What happens |
|--------|----------------|
| `omarchy plugin disable …` | Shell service stops. No theme-set hook — last vt color drop-in stays. |
| `./uninstall.sh` then disable / remove | Menu + cache/state gone. Quiet Service only restores what was already armed — after wipe that’s nothing until a loud install. Then this TTY runs `omavt set default` (sudo) to strip vt paint (boot cmdline group / legacy drop-in as applicable) + optional y/N `pkg drop` of packages this install recorded pulling. |
| `omarchy pkg drop python-pillow` | Optional — only if this install recorded pulling it; may fail/stay if something else still requires it. TTY prompts show why + `pacman Required By`. |

Quiet Service install (`--quiet`): restores already-armed wiring only. Deps + menu consent come from interactive `install.sh`, `--yes`, or
family `arm-all-family.sh`. Menu written only if `// omavt:start` markers are
missing; also scrubs orphan Extender rows for sibling plugins whose dirs were deleted
without `uninstall.sh`.

Omarchy `plugin remove` never runs `uninstall.sh` (dir delete only) — always
`./uninstall.sh` first so this TTY can reset TTY colors.

**Full wipe** — one shot (`--yes` skips pkg Y/n, ledger-only drops of packages this install recorded pulling (may fail and stay if something else still needs them — e.g. Goverlay after Pillow), and removes the plugin):

```sh
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/uninstall.sh --yes
```

## Fresh VM smoke test

```sh
omarchy plugin add https://github.com/AlxWolfenstein97/omavt.git --enable
# Appearance → Extenders → TTYColors appears without a shell restart; carousel tiles warm (needs python-pillow)
# Pick a loud theme; confirm the surface updates (Ctrl+Alt+F3 colors)
# plugin add alone + reboot → quiet restores wiring only; run install.sh / arm-all for deps/hooks
# Parallel install.sh: shared Pillow flock; siblings only ask for their own missing pkgs
# ./uninstall.sh → this TTY: omavt set default + optional pkg drop
# Skip pkg prompts (n) + disable → reinstall → uninstall again → answer y if you want drops
# With mangohud/goverlay kept, Pillow drop may fail — fine; clear/uninstall still work without Pillow
```

## Check

```sh
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/check.sh
```

## Credits

- **Layout reference:** [`reference-tty-default.png`](reference-tty-default.png)
  — QEMU getty on tty1 (SDDM off in a nested Omarchy VM; no GPU passthrough).
  Demo login, path into `…/windows-11/single-gpu-start.sh`. Compare to
  [`preview-default.png`](preview-default.png). Same session script as OmaTTY.
- Hero mockup: official **Hackerman** theme. Default tile: stock VGA.
- Sibling extenders: [OmaBoot](https://github.com/AlxWolfenstein97/omaboot),
  [OmaTTY](https://github.com/AlxWolfenstein97/omatty),
  [OmaOBS](https://github.com/AlxWolfenstein97/omaobs),
  [OmaCursor](https://github.com/AlxWolfenstein97/omacursor),
  [OmaHud](https://github.com/AlxWolfenstein97/omahud),
  [Chroma](https://github.com/AlxWolfenstein97/chroma).
- [Omarchy](https://omarchy.org/) — Appearance → Unlock pattern, theme colors, and
  Limine entry-tool drop-ins this plugin appends carefully.

## License

MIT — see [LICENSE](LICENSE).
