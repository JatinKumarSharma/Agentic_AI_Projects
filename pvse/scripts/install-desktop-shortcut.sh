#!/usr/bin/env bash
# Install a PVSE Studio launcher on Linux (applications menu and, if present, the Desktop).
# Usage: scripts/install-desktop-shortcut.sh            install
#        scripts/install-desktop-shortcut.sh --remove   uninstall
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor"
ENTRY="$APPS/pvse-studio.desktop"
LAUNCHER="$ROOT/scripts/start-local.sh"
ICON_SRC="$ROOT/pvse-studio/build/icons"

if [ "${1:-}" = "--remove" ]; then
  rm -f "$ENTRY" "$HOME/Desktop/pvse-studio.desktop"
  for size in 16 24 32 48 64 128 256 512; do
    rm -f "$ICONS/${size}x${size}/apps/pvse-studio.png"
  done
  echo "Removed the PVSE Studio launcher."
  exit 0
fi

if [ ! -x "$LAUNCHER" ]; then
  chmod +x "$LAUNCHER"
fi
if [ ! -d "$ICON_SRC" ]; then
  echo "Building icon files..."
  npm --prefix "$ROOT/pvse-studio" run build:icons
fi

mkdir -p "$APPS"
for size in 16 24 32 48 64 128 256 512; do
  mkdir -p "$ICONS/${size}x${size}/apps"
  cp "$ICON_SRC/${size}x${size}.png" "$ICONS/${size}x${size}/apps/pvse-studio.png"
done

# Quote the path for Exec so folders with spaces still launch.
EXEC="\"$LAUNCHER\" --desktop"
cat > "$ENTRY" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=PVSE Studio
Comment=AI video production studio
Exec=$EXEC
Path=$ROOT
Icon=pvse-studio
Terminal=false
Categories=AudioVideo;Video;
StartupNotify=true
EOF
chmod +x "$ENTRY"
echo "Created launcher: $ENTRY"

if [ -d "$HOME/Desktop" ]; then
  cp "$ENTRY" "$HOME/Desktop/pvse-studio.desktop"
  chmod +x "$HOME/Desktop/pvse-studio.desktop"
  if command -v gio >/dev/null 2>&1; then
    gio set "$HOME/Desktop/pvse-studio.desktop" metadata::trusted true >/dev/null 2>&1 || true
  fi
  echo "Created desktop shortcut: $HOME/Desktop/pvse-studio.desktop"
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q "$ICONS" >/dev/null 2>&1 || true
