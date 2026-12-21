# OmaVT

**Drop to a text console (`Ctrl + Alt + F3`) and you get the old gray-on-black
colors from 1987, whatever your Omarchy theme. OmaVT gives the console your
theme's 16 terminal colors, so the console matches your desktop.**

Catppuccin-inspired: the colors follow [Catppuccin's TTY port](https://github.com/catppuccin/tty), and it works with every Omarchy theme.

![OmaVT: a drawing of a console running fastfetch in Hackerman's colors](preview.png)

## Install

Paste this into a terminal:

```bash
omarchy plugin add https://github.com/AlxWolfenstein97/omavt.git --enable
~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/install.sh
```

The second line asks before it adds a Console entry to your Appearance
menu. If Pillow (`python-pillow`, which draws the picker's pictures) isn't
installed yet, it offers to install that too. Add `--yes` to answer yes to
everything.

It works with both boot setups Omarchy uses, Limine and systemd-boot.

## Use it

1. Open **Appearance > Extenders > Console**. It's the same image picker as
   Theme and Background, with one picture of a console per installed theme,
   plus **Default** for the stock colors. Each shows your own console: your
   login name, machine name, kernel and shell.
2. Pick one. A terminal opens and asks for your password, because the colors
   are saved as boot settings.
3. Switch to a console (`Ctrl + Alt + F3`) to see it right away. It sticks
   after a reboot too.

The console doesn't follow theme switches on its own: changing it needs your
password each time, so it only changes when you pick. That's on purpose:
Omarchy's own system tools ask for your password too, and getting around that
just for colors would be the wrong trade.

When would you see a console? When the boot splash quits early and leaves you
at a text login, when you come back from a VM that took over your graphics
card, or when you just like working there. The console draws with the
kernel's own font (Terminus 16×32 bold on screens 2560×1440 and up, VGA 8×16
below), which has only the 256 characters of the old PC set; OmaVT only does
the colors.

<details>
<summary>What a real console looks like with it</summary>

A test install of Omarchy 4.6.1 on systemd-boot at 2560×1440: Hackerman after
`omavt set` and a reboot, Latte switched live. Fastfetch's icons need a Nerd Font, so the console
shows them as boxes; that's Omarchy's fastfetch, not OmaVT.

| Hackerman | Catppuccin Latte |
| --- | --- |
| ![A real console in Hackerman's colors: fastfetch's Omarchy mark in green and the 16 color blocks](console-real-hackerman.png) | ![The same console in Catppuccin Latte: light background, green mark, dark text](console-real-latte.png) |

</details>

### A prompt that fits the console

Omarchy's prompt uses icons that turn into boxes on a console. OmaVT adds a
plain-text version of the Starship prompt that's only used on a real console.
Terminals on the desktop keep the normal prompt.

## Turn it off or remove it

| You want to | Do this |
|-------------|---------|
| Put the stock console colors back | Pick **Default** in the picker, or run `omavt set default` |
| Remove OmaVT completely | `~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/uninstall.sh --yes` |

Removing it puts the stock colors back first. Run the uninstaller rather than
only `omarchy plugin remove`: removing the plugin folder alone leaves your
last colors in the boot settings.

## Good to know

- **Updating:** `omarchy update` doesn't update plugins; `omarchy plugin
  update` does. So none slips by, the end of `omarchy update` tells you
  (in the terminal and as a notification) when OmaVT or my other plugins
  have a newer version. It only looks, from a post-update hook at
  `~/.config/omarchy/hooks/post-update.d/io.github.alxwolfenstein97.omavt-update-notice`.
  `install.sh` asks first (`--yes` counts as yes); the quiet start-up never
  turns it on by itself, and it leaves alone any hook of that name it didn't
  write.
  After updating there's nothing to run: the shell reloads its plugins and
  OmaVT picks up from there.

## Siblings

Same idea for other parts of the desktop, one plugin each:
[Chroma](https://github.com/AlxWolfenstein97/chroma) (GTK apps, matched to
Qt), [OmaBoot](https://github.com/AlxWolfenstein97/omaboot) (the Limine boot
menu), [OmaOBS](https://github.com/AlxWolfenstein97/omaobs) (OBS Studio),
[OmaOffice](https://github.com/AlxWolfenstein97/omaoffice) (LibreOffice),
[OmaHud](https://github.com/AlxWolfenstein97/omahud) (MangoHud),
[OmaCursor](https://github.com/AlxWolfenstein97/omacursor) (the mouse
pointer), [OmaWeb](https://github.com/AlxWolfenstein97/omaweb) (websites),
[OmaSteam](https://github.com/AlxWolfenstein97/omasteam) (Steam) and
[OmaChat](https://github.com/AlxWolfenstein97/omachat) (Discord).
[OmaMenu](https://github.com/AlxWolfenstein97/omamenu) makes long names in the
Omarchy menu scroll. None of them needs another. [Chroma's
README](https://github.com/AlxWolfenstein97/chroma#why-these-plugins-exist-no-reason-left-for-gray)
tells the longer story.

<details>
<summary><strong>How it works</strong> (for marketplace review and the curious)</summary>

### What it writes

- **A link to `omavt`** in `~/.local/bin`, so the commands below work as
  written. Uninstall removes it.
- **Kernel parameters**, through Omarchy's own boot command line tools:
  `omarchy-boot-cmdline set omavt-colors …` with `vt.default_red`,
  `vt.default_grn`, `vt.default_blu` and `vt.color`, then
  `omarchy-boot-rebuild` for the next boot. That covers every boot setup
  Omarchy manages (Limine and systemd-boot). No other kernel parameter is
  touched. **Default** unsets the `omavt-colors` group only (and an old
  OmaVT drop-in, if one is left over).
- **The live console colors**, with `setvtrgb`, so the change shows without a
  reboot. Text already on a console keeps its old colors until that console
  is drawn again: switch to another one and back.
- **A console-only Starship prompt**: a plain-ASCII profile at
  `~/.config/omarchy/omavt/starship-tty.toml`, and a marked block in
  `~/.bashrc` that uses it only on a real `/dev/tty*`. If an old OmaTTY block
  is there, OmaVT leaves the prompt to it.
- **The Appearance menu entry**, between `// omavt:start` markers. Picking
  runs `omavt-set` in Omarchy's floating terminal, where `sudo` asks for your
  password. Install keeps the Extenders in one order (`Boot Menu`, `Console`, `OBS Studio`, `Office`, `Game Overlay`,
  `Pointer`; [Chroma's README](https://github.com/AlxWolfenstein97/chroma#the-extenders-menu) says why) under a shared lock, and
  removes leftover rows of siblings whose folder was deleted without their
  uninstaller.
- **No theme-set hook.** Boot settings need a password, so they never change
  behind your back.
- **Root, one command at a time.** Omarchy's boot tools, `setvtrgb`,
  `install`, `mv`, `rm` and `cat` run through `sudo` by name, so sudo finds
  them on its own path, never through yours. Nothing runs as a root script,
  and without a terminal nothing asks sudo at all.
- **Picker pictures** in `~/.cache/omarchy/omavt/previews/`, including
  `default.png`.

OmaVT doesn't touch Secure Boot keys or signing: rebuilding is left to
Omarchy's own `omarchy-boot-rebuild`. With no boot setup Omarchy manages,
OmaVT still sets the live colors but doesn't guess how to save them.

### Colors

The 16 colors are, slot for slot, what Omarchy's own terminal template
renders for the theme (resolved with `omarchy-theme-color`), so the console
background is the terminal background. `tests/parity.py` checks every stock
theme against that template, and the Catppuccin themes against the official
[catppuccin/tty](https://github.com/catppuccin/tty) palettes (Mocha and
Latte, kept under `tests/` with their MIT license). Slots 7 and 15 are the one
known difference: Catppuccin uses its dimmer subtext shades for white and
bright white, while Omarchy's terminals use the foreground and bright
foreground, and OmaVT follows Omarchy. CI runs it on every push.

### Pictures

Themes don't ship console screenshots, so Pillow draws one console session
per theme, in Terminus 16×32 bold (the kernel's own console font on screens
2560×1440 and up) on a 96-column grid: a login on tty1 and OmaVT's own
prompt, then `fastfetch` with Omarchy's wordmark from `$OMARCHY_PATH/logo.txt`
one color per letter (red, yellow, green, cyan, blue, magenta, bright yellow),
a few info lines, and the two rows of color blocks. The login and the prompt
are drawn as the console draws them: `tests/console_screen.py` compares them
with screenshots of a real console in a VM after `omavt set` for Hackerman,
Catppuccin and Catppuccin Latte (`tests/reference/console-screen/`), pixel for
pixel, on every push (OmaBoot's
[tools/vm](https://github.com/AlxWolfenstein97/omaboot/tree/main/tools/vm)
retakes them). The wordmark is composed, to show more of the palette
than the real fastfetch logo does in one color. The login line, the
`user@host` line, the architecture, the kernel and the shell are the ones of
the machine drawing it: `console_identity` reads your login name and shell
from the password database and the host name from the system, all locally.
The repo's pictures are drawn with `OMAVT_SAMPLE_IDENTITY=1`, which shows
`omarchy@omarchy` and bash instead, so a published picture never shows
anyone's own names. The wordmark and blocks span the
middle of the picture, where the picker's narrow side stripes land. The
**Default** picture uses the stock VGA colors, matched against a real console
in QEMU:

![OmaVT's Default picture: the console session in stock VGA colors](preview-default.png)

Pictures render in parallel and skip themes whose `colors.toml` and those
names haven't changed: reopening with nothing changed takes about 60 ms. Stock themes made
for other hardware are left out, as in `omarchy theme list`.

### Setup, consent and removal

`omarchy plugin add` only copies the code. The menu entry changes your
Omarchy config, so `install.sh` asks first; `--yes` answers yes. When the
shell starts, OmaVT's service only restores what you already agreed to.
Family shortcuts live in Chroma: `chroma/tools/arm-all-family.sh` sets up
every installed sibling, and `chroma/tools/wipe-all-family.sh` runs each
one's `uninstall.sh --yes`.

`uninstall.sh --yes` runs `omavt set default` (with `sudo`), removes the menu
entry, the Starship block and profile, cache and state, removes Pillow only
if this install pulled it in and nothing else needs it, then removes the
plugin. Without `--yes` it asks about the package in the terminal. It leaves
a small note at `~/.local/state/omarchy/omavt/uninstalled` that the next
install reads and deletes; `wipe-all-family.sh --purge-tombstones` removes the
notes too. `omarchy plugin remove` on its own only deletes the folder.

### Command line

```sh
omavt list                         # Default, then themes with a colors.toml
omavt show tokyo-night             # the kernel parameters it would set
omavt set tokyo-night              # set them and rebuild boot (sudo)
omavt set tokyo-night --dry-run    # show what would change
omavt set default                  # remove OmaVT's parameters only
omavt preview                      # draw every picture
omavt switcher                     # open the picker, print the chosen theme
omavt current                      # the theme last applied
bash ~/.config/omarchy/plugins/io.github.alxwolfenstein97.omavt/check.sh
```

A weekly job also compares the Catppuccin files those checks use with Catppuccin's current TTY port (`tests/upstream.txt`), so a change on their side shows up on its own.

### Credits

- [catppuccin/tty](https://github.com/catppuccin/tty): the reference in the
  parity test.
- Terminus: the kernel's console font, and the one in the pictures.
- [Omarchy](https://omarchy.org/): the theme colors and boot command line
  tools.

</details>

## License

MIT, see [LICENSE](LICENSE).
