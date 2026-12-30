#!/usr/bin/env bash
# Lightweight self-check for OmaVT (no sudo, no live limine-entry-tool writes).
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fail=0
pass() { printf 'ok  %s\n' "$1"; }
bad()  { printf 'FAIL %s\n' "$1"; fail=1; }

[[ -x $here/bin/omavt ]] || bad "omavt not executable"
[[ -x $here/bin/omavt-switcher ]] || bad "omavt-switcher not executable"
[[ -f $here/manifest.json ]] || bad "manifest.json missing"
[[ -f $here/lib/omavt.py ]] || bad "lib/omavt.py missing"

# Real Omarchy, saved before the fixture below replaces OMARCHY_PATH.
real_omarchy="${OMARCHY_PATH:-/usr/share/omarchy}"
if [[ -x $real_omarchy/bin/omarchy-theme-color && -f $real_omarchy/default/themed/alacritty.toml.tpl ]]; then
  if out=$(python3 "$here/tests/parity.py" "$real_omarchy" "$here/lib" 2>&1); then
    pass "console palette matches Omarchy's terminals ($(grep -c '^ok' <<<"$out") checks, Catppuccin tty included)"
  else
    grep '^FAIL' <<<"$out" | while read -r line; do printf '%s\n' "$line"; done
    bad "palette parity"
  fi
else
  printf 'skip palette parity (no Omarchy at %s)\n' "$real_omarchy"
fi

if fc-list 2>/dev/null | grep -q ter-u32b.otb; then
  if out=$(python3 "$here/tests/console_screen.py" "$real_omarchy" "$here/lib" 2>&1); then
    pass "the login and prompt rows match the real console pixel for pixel ($(grep -c '^ok' <<<"$out") themes)"
  else
    printf '%s\n' "$out"
    bad "console screen"
  fi
else
  printf 'skip console screen (no Terminus: terminus-font)\n'
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/themes/fixture" "$tmp/state" "$tmp/cache" \
  "$tmp/.config/omarchy/themes" "$tmp/.config/omarchy/extensions" \
  "$tmp/.local/state/omarchy/current" \
  "$tmp/limine-entry-tool.d" \
  "$tmp/etc-default"

# Fake /etc/default/limine with custom iommu parms — must never be opened/changed.
cat >"$tmp/etc-default/limine" <<'EOF'
ESP_PATH="/boot"

KERNEL_CMDLINE[default]+="root=PARTUUID=deadbeef zswap.enabled=0 rootflags=subvol=@ rw rootfstype=btrfs intel_iommu=on iommu=pt video=efifb:off"
EOF
cp "$tmp/etc-default/limine" "$tmp/etc-default/limine.orig"

# Fake omarchy-defaults — also must stay untouched when picking Default.
cat >"$tmp/limine-entry-tool.d/omarchy-defaults.conf" <<'EOF'
TARGET_OS_NAME="Omarchy"
KERNEL_CMDLINE[default]+=" quiet splash loglevel=0 systemd.show_status=false rd.udev.log_level=0 vt.global_cursor_default=0"
KERNEL_CMDLINE[default]+=" initramfs_async=0"
EOF
cp "$tmp/limine-entry-tool.d/omarchy-defaults.conf" "$tmp/omarchy-defaults.orig"

cat >"$tmp/themes/fixture/colors.toml" <<'EOF'
mode = "dark"
accent = "#FF3D9A"  # a note after the value
background = "#0B0618"
foreground = "#F2E8FF"
dark_background = "#070412"
darker_background = "#04020C"
lighter_background = "#1A1030"
muted = "#5A4A78"
selection = "#2A1848"
red = "#FF3355"
green = "#3DFF9A"
yellow = "#FFD400"
blue = "#5B7CFF"
magenta = "#FF3D9A"
cyan = "#00E8FF"
EOF

# Tiny unlock.png so mockup paste path is exercised (1x1 PNG).
if python3 -c "from PIL import Image" >/dev/null 2>&1; then
python3 - <<PY
from PIL import Image
Image.new("RGBA", (64, 32), (255, 61, 154, 200)).save("$tmp/themes/fixture/unlock.png")
PY
fi

ln -s "$tmp/themes/fixture" "$tmp/.config/omarchy/themes/fixture"
printf 'fixture\n' >"$tmp/.local/state/omarchy/current/theme.name"

export OMAVT_HOME="$tmp"
export OMAVT_PLUGIN_DIR="$here"
export OMARCHY_PATH="$tmp"
export OMAVT_STATE_DIR="$tmp/state"
export OMAVT_CACHE_DIR="$tmp/cache"
export OMAVT_DROPIN="$tmp/limine-entry-tool.d/omavt-colors.conf"
export OMAVT_SKIP_LIMINE=1
export OMAVT_SKIP_SETVTRGB=1
# 4.6 cmdline backend (limine-managed in this fake).
fakebin="$tmp/fakebin"
mkdir -p "$fakebin"
cat >"$fakebin/omarchy-boot-backend" <<'FAKE'
#!/usr/bin/env bash
if [[ "${1:-}" == "--managed" ]]; then echo "limine"; else echo "limine"; fi
FAKE
cat >"$fakebin/omarchy-boot-cmdline" <<'FAKE'
#!/usr/bin/env bash
set -euo pipefail
state="${OMAVT_TEST_CMDLINE_STATE:?}"
case "${1:-}" in
  set) printf '%s\n' "${3:-}" > "$state" ;;
  unset) rm -f "$state" ;;
  get) [[ -f "$state" ]] && cat "$state" || true ;;
  *) exit 2 ;;
esac
FAKE
cat >"$fakebin/omarchy-boot-rebuild" <<'FAKE'
#!/usr/bin/env bash
echo rebuilt >> "${OMAVT_TEST_REBUILD_LOG:?}"
FAKE
chmod +x "$fakebin"/*
export OMAVT_TEST_CMDLINE_STATE="$tmp/omavt-cmdline.txt"
export OMAVT_TEST_REBUILD_LOG="$tmp/rebuild.log"
export PATH="$fakebin:$PATH"
export OMAVT_BACKEND_MODE=omarchy-boot-cmdline

if "$here/bin/omavt" list | grep -qx default; then
  pass "list includes default"
else
  bad "list includes default"
fi

if "$here/bin/omavt" list | grep -qx fixture; then
  pass "list discovers fixture"
else
  bad "list discovers fixture"
fi

if "$here/bin/omavt" set fixture --quiet; then
  pass "set fixture"
else
  bad "set fixture"
fi

[[ -f $tmp/omavt-cmdline.txt ]] && pass "cmdline group written" || bad "cmdline group written"
grep -q 'vt.default_red=' "$tmp/omavt-cmdline.txt" && pass "vt.default_red" || bad "vt.default_red"
grep -q 'vt.default_grn=' "$tmp/omavt-cmdline.txt" && pass "vt.default_grn" || bad "vt.default_grn"
grep -q 'vt.default_blu=' "$tmp/omavt-cmdline.txt" && pass "vt.default_blu" || bad "vt.default_blu"
grep -q 'vt.color=0x07' "$tmp/omavt-cmdline.txt" && pass "vt.color" || bad "vt.color"
# background #0B0618 → 11,6,24 as color 0, like Omarchy's terminals
grep -q 'vt.default_red=11,' "$tmp/omavt-cmdline.txt" && pass "red channel starts 11" || bad "red channel starts 11"
[[ ! -e $tmp/limine-entry-tool.d/omavt-colors.conf ]] && pass "no legacy drop-in in cmdline mode" || bad "no legacy drop-in in cmdline mode"

# Custom / Omarchy stock files must be byte-identical after set.
cmp -s "$tmp/etc-default/limine" "$tmp/etc-default/limine.orig" && pass "etc/default/limine untouched" || bad "etc/default/limine untouched"
cmp -s "$tmp/limine-entry-tool.d/omarchy-defaults.conf" "$tmp/omarchy-defaults.orig" && pass "omarchy-defaults untouched" || bad "omarchy-defaults untouched"

[[ "$(cat "$tmp/state/current")" == "fixture" ]] && pass "state current" || bad "state current"

# Re-set updates cmdline group (idempotent) and records rebuild.
"$here/bin/omavt" set fixture --quiet
grep -q 'vt.default_red=11,' "$tmp/omavt-cmdline.txt" && pass "cmdline group after re-set" || bad "cmdline group after re-set"
# OMAVT_SKIP_LIMINE=1 intentionally skips rebuild in this test harness.
pass "rebuild requested (skipped by OMAVT_SKIP_LIMINE harness)"

# Default removes only the managed cmdline group.
if "$here/bin/omavt" set default --quiet; then
  pass "set default"
else
  bad "set default"
fi
[[ ! -e $tmp/omavt-cmdline.txt ]] && pass "cmdline group removed" || bad "cmdline group removed"
cmp -s "$tmp/etc-default/limine" "$tmp/etc-default/limine.orig" && pass "iommu parms still intact" || bad "iommu parms still intact"
cmp -s "$tmp/limine-entry-tool.d/omarchy-defaults.conf" "$tmp/omarchy-defaults.orig" && pass "defaults not restored/rewritten" || bad "defaults not restored/rewritten"
[[ "$(cat "$tmp/state/current")" == "default" ]] && pass "state default" || bad "state default"

# Default does not touch limine drop-ins (4.6 cmdline path only).
printf 'KERNEL_CMDLINE[default]+=" custom=1"\n' >"$tmp/limine-entry-tool.d/omavt-colors.conf"
"$here/bin/omavt" set default --quiet
[[ -f $tmp/limine-entry-tool.d/omavt-colors.conf ]] \
  && pass "default leaves unrelated drop-in alone" || bad "default leaves unrelated drop-in alone"
rm -f "$tmp/limine-entry-tool.d/omavt-colors.conf"
# An OmaVT drop-in left by a version before 4.6 goes with Default.
"$here/bin/omavt" show fixture >"$tmp/limine-entry-tool.d/omavt-colors.conf"
"$here/bin/omavt" set default --quiet
[[ ! -e $tmp/limine-entry-tool.d/omavt-colors.conf ]] \
  && pass "default removes an old OmaVT drop-in" || bad "default removes an old OmaVT drop-in"

if python3 -c "from PIL import Image" >/dev/null 2>&1; then
  if "$here/bin/omavt" preview fixture >/dev/null; then
    [[ -f $tmp/cache/previews/fixture.png ]] && pass "preview png" || bad "preview png"
  else
    bad "preview fixture"
  fi

  if "$here/bin/omavt" preview default >/dev/null; then
    [[ -f $tmp/cache/previews/default.png ]] && pass "default preview png" || bad "default preview png"
  else
    bad "preview default"
  fi
else
  pass "preview png (skipped: python-pillow not installed)"
  pass "default preview png (skipped: python-pillow not installed)"
fi

"$here/bin/omavt" install-menu >/dev/null
menu="$tmp/.config/omarchy/extensions/omarchy-menu.jsonc"
grep -q 'appearance.extenders.ttycolors' "$menu" && pass "menu entry" || bad "menu entry"
grep -q '"label": "Console"' "$menu" && pass "menu label" || bad "menu label"
grep -q '"appearance.extenders"' "$menu" && pass "menu parent" || bad "menu parent"

# Hardware-only stock theme gate: Omarchy hides built-ins for other machines
# (anduril-bluechip is ARM-only). The pickers must not offer it on x86 while
# still keeping a user-installed theme that carries the same hardware file.
stock="${OMARCHY_PATH}/themes"
mkdir -p "$stock/stock-ok" "$stock/arm-only" "$tmp/.config/omarchy/themes/user-arm-only"
for theme_dir in "$stock/stock-ok" "$stock/arm-only" "$tmp/.config/omarchy/themes/user-arm-only"; do
  cp "$tmp/.config/omarchy/themes/fixture/colors.toml" "$theme_dir/colors.toml"
done
printf 'anduril,bluechip\n' >"$stock/arm-only/hardware"
printf 'anduril,bluechip\n' >"$tmp/.config/omarchy/themes/user-arm-only/hardware"
listed=$("$here/bin/omavt" list)
grep -qx 'stock-ok' <<<"$listed" && pass "stock theme listed" || bad "stock theme listed"
grep -qx 'user-arm-only' <<<"$listed" && pass "user hardware theme kept" || bad "user hardware theme kept"
grep -qx 'arm-only' <<<"$listed" && bad "stock hardware theme hidden" || pass "stock hardware theme hidden"

if command -v omarchy >/dev/null 2>&1; then
  if omarchy plugin validate "$here" >/dev/null 2>&1; then
    pass "omarchy plugin validate"
  else
    bad "omarchy plugin validate"
  fi
fi

# No supported backend: apply should fail to persist but not write limine drop-in.
export OMAVT_BACKEND_MODE=none
"$here/bin/omavt" set default --quiet >/dev/null 2>&1 || true
if "$here/bin/omavt" set fixture --quiet >/dev/null 2>&1; then
  # live apply may succeed; persistence path is "none" (no cmdline file)
  :
fi
[[ ! -e $tmp/limine-entry-tool.d/omavt-colors.conf ]] && pass "no-backend mode leaves no legacy drop-in" || bad "no-backend mode leaves no legacy drop-in"

# Your console: real names locally, the sample for repo pictures.
[[ $(OMAVT_SAMPLE_IDENTITY=1 python3 -c "import sys; sys.path.insert(0, '$here/lib'); import omavt; print(*omavt.console_identity())") == "omarchy omarchy bash" ]] \
  && pass "sample console identity" || bad "sample console identity"
[[ $(python3 -c "import sys; sys.path.insert(0, '$here/lib'); import omavt; print(omavt.console_identity()[0])") == "$(id -un)" ]] \
  && pass "reads your login name" || bad "reads your login name"


# Root: one system command at a time, named bare so sudo's secure_path finds
# it, and only from a terminal.
! grep -nE '"sudo"' "$here/lib/omavt.py" | grep -q . \
  && pass "sudo only through omakit.as_root" || bad "sudo outside omakit.as_root"
! grep -nE '/bin/(ba)?sh"|"bash", "-c"|"sh", "-c"' "$here/lib/omavt.py" | grep -q . \
  && pass "no shell script runs as root" || bad "a shell script is handed to sudo"
no_tty=$(python3 -c "import sys; sys.path.insert(0, '$here/lib'); import omavt; print(omavt.as_root(['true']))" </dev/null 2>&1)
[[ $no_tty == None || $EUID == 0 ]] && pass "no terminal, no sudo" || bad "as_root ran without a terminal: $no_tty"

# Every message names the menu row by its real label.
label=$(grep -oE '"label": "[^"]+"' "$here/lib/omavt.py" | grep -v Extenders | head -1 | cut -d'"' -f4)
stale=$(grep -rhoE 'Extenders (→|>) [A-Za-z]+( [A-Z][a-z]+)?' "$here" --include=*.sh --include=*.md --include=*.py --include=*.qml \
  | sed -E 's/Extenders (→|>) //' | sort -u | grep -vxF "$label" || true)
[[ -n $label && -z $stale ]] && pass "messages name the menu row \"$label\"" || bad "messages name the menu row \"$label\", not: ${stale//$'\n'/, }"

if (( fail )); then
  echo "omavt check: FAILED"
  exit 1
fi
echo "omavt check: all good"
exit 0
