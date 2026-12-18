# OmaVT audit

The "trust nothing" pass: each claim in the README was read against the code
and tried on a real Omarchy 4.6 box. Where they disagreed, the code or the
README was fixed. This file says what was checked, how, and how to check it
again. `./check.sh` covers everything marked *(check.sh)*.

Last pass: 2026-12-18, OmaVT 1.1.25.

## What it touches

| Where | What |
|---|---|
| the kernel command line, through `omarchy-boot-cmdline` (`omavt-colors`), or `/etc/limine-entry-tool.d/` on Limine | `vt.default_red/grn/blu` |
| the running consoles, through `setvtrgb` | the same colors, live |
| `~/.config/omarchy/omavt/starship-tty.toml` + a marked block in `~/.bashrc` | a plain-ASCII prompt, only on a real console |
| `~/.cache/omarchy/omavt/previews/` | the picker's pictures |
| the Appearance menu entry | install |

No theme-set hook: boot settings need a password, so they only change when
you pick.

## Checked

- **Root** *(check.sh)*.
  - Before 1.1.25, the Limine drop-in was written by handing sudo a bash
    script. Now it's two single commands: `install` to a temporary name,
    then `mv`.
  - Every root step goes through one helper, which uses sudo only from a
    terminal.
  - Commands are named bare, so sudo finds them on its own `secure_path`,
    not through a PATH you control.
  - The menu runs the change in Omarchy's floating terminal, where sudo can
    ask for your password.
- **A missing drop-in folder.** Before 1.1.25, a missing
  `/etc/limine-entry-tool.d` crashed the write before sudo was asked. Checked
  with a root-owned scratch folder, with a terminal and without.
- **The console font.** The README said Omarchy sets Terminus on the
  console; it doesn't, outside the installer and first-boot setup. The
  kernel uses its own Terminus 16×32 bold on screens 2560×1440 and up, and
  VGA 8×16 below, with only the 256 characters of the old PC set. The
  pictures now draw in that font, in bold only, as the console does
  (checked pixel for pixel against the kernel's font). Everything they show
  exists in it.
- **The README pictures** use `OMAVT_SAMPLE_IDENTITY=1`
  (`omarchy@omarchy`), so nobody's login or host name is published. The
  picker's own pictures use yours, locally.
- **The colors** match Omarchy's terminals, with Catppuccin's own tty port
  as the reference *(check.sh)*.
- **Menu names.** Every message names the row by its real label, "Console"
  *(check.sh)*.

## Not changed, on purpose

- No console font is set. A better font couldn't show the prompt's icons
  anyway, and kmscon (which could) would replace the console you need when
  the desktop is broken. The console Starship profile stays.

## How to check again

1. `./check.sh`
2. `omavt set catppuccin` from a terminal: sudo asks once, the consoles
   change live, and the setting survives a reboot.
3. `omavt set catppuccin </dev/null` refuses without asking sudo.
4. Ctrl+Alt+F3: the prompt is the plain-ASCII one.
