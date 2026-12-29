"""Checks for the PVSE Studio app icon, its packaging wiring and the desktop launcher."""

from __future__ import annotations

import json
import struct
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
STUDIO = ROOT / "pvse-studio"
ASSETS = STUDIO / "src" / "renderer" / "assets"
PUBLIC = STUDIO / "public"
SCRIPTS = ROOT / "scripts"

PAPER = "#F6F1E7"
INK = "#1B1A17"
ACCENT = "#EAB308"


def _png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def _parse_ico(data: bytes) -> list[dict]:
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    assert reserved == 0 and kind == 1
    entries = []
    for i in range(count):
        w, h, _, _, planes, bits, size, offset = struct.unpack("<BBBBHHII", data[6 + i * 16 : 22 + i * 16])
        payload = data[offset : offset + size]
        entries.append(
            {
                "width": w or 256,
                "height": h or 256,
                "planes": planes,
                "bits": bits,
                "payload": payload,
            }
        )
    return entries


def test_svg_masters_use_the_design_tokens():
    for name in ("icon.svg", "icon-small.svg"):
        root = ET.fromstring((ASSETS / name).read_text(encoding="utf-8"))
        assert root.tag.endswith("svg")
        assert root.attrib["viewBox"] == "0 0 512 512"
        text = (ASSETS / name).read_text(encoding="utf-8")
        assert PAPER in text and INK in text and ACCENT in text
        assert text.count("<clipPath") == 3
        assert "<title" in text and "PVSE Studio" in text
    assert (PUBLIC / "icon.svg").read_bytes() == (ASSETS / "icon.svg").read_bytes()
    assert (PUBLIC / "favicon.svg").read_bytes() == (ASSETS / "icon-small.svg").read_bytes()


def test_pixel_tuned_16px_master_is_crisp_and_packaged():
    tiny = ASSETS / "icon-16.svg"
    assert tiny.is_file()
    root = ET.fromstring(tiny.read_text(encoding="utf-8"))
    assert root.attrib["viewBox"] == "0 0 16 16"
    assert root.attrib["width"] == "16" and root.attrib["height"] == "16"
    text = tiny.read_text(encoding="utf-8")
    assert PAPER in text and INK in text and ACCENT in text
    assert "<title" in text and "PVSE Studio" in text
    # every inked shape sits on the 16 px grid so it rasterises without blur
    # (the 1 px tile edge stroke is deliberately half-pixel for a soft outline)
    for rect in root.iter("{http://www.w3.org/2000/svg}rect"):
        if rect.attrib.get("fill") == "none":
            continue
        for key in ("x", "y", "width", "height"):
            assert float(rect.attrib[key]).is_integer(), (key, rect.attrib)

    script = (STUDIO / "scripts" / "build-icons.cjs").read_text(encoding="utf-8")
    for master in ("icon.svg", "icon-small.svg", "icon-16.svg"):
        assert master in script
    assert "MASTER_SIZES" in script
    assert "LINUX_SIZES = [16, 24, 32, 48, 64, 128, 256, 512]" in script
    pkg = json.loads((STUDIO / "package.json").read_text(encoding="utf-8"))
    assert pkg["scripts"]["build:icons"] == "node scripts/build-icons.cjs"


def test_linux_hicolor_png_set_matches_sizes():
    icons = STUDIO / "build" / "icons"
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        path = icons / f"{size}x{size}.png"
        assert path.is_file(), path
        assert _png_size(path.read_bytes()) == (size, size)


def test_png_exports_have_expected_sizes():
    expected = {
        ASSETS / "icon.png": (512, 512),
        PUBLIC / "icon.png": (512, 512),
        PUBLIC / "icon-192.png": (192, 192),
        PUBLIC / "apple-touch-icon.png": (180, 180),
    }
    for path, size in expected.items():
        assert path.is_file(), path
        assert _png_size(path.read_bytes()) == size, path


def test_windows_ico_is_multiresolution():
    entries = _parse_ico((ASSETS / "icon.ico").read_bytes())
    assert sorted(e["width"] for e in entries) == [16, 24, 32, 48, 64, 128, 256]
    for entry in entries:
        assert entry["width"] == entry["height"]
        assert entry["bits"] == 32
        payload = entry["payload"]
        if entry["width"] == 256:
            assert payload[:8] == b"\x89PNG\r\n\x1a\n"
        else:
            size, width, double_height = struct.unpack("<Iii", payload[:12])
            assert size == 40
            assert (width, double_height) == (entry["width"], entry["width"] * 2)

    favicon = _parse_ico((PUBLIC / "favicon.ico").read_bytes())
    assert sorted(e["width"] for e in favicon) == [16, 32, 48]


def test_macos_icns_contains_png_chunks():
    data = (ASSETS / "icon.icns").read_bytes()
    magic, total = struct.unpack(">4sI", data[:8])
    assert magic == b"icns"
    assert total == len(data)
    offset = 8
    types = set()
    while offset < len(data):
        chunk_type, length = struct.unpack(">4sI", data[offset : offset + 8])
        payload = data[offset + 8 : offset + length]
        assert payload[:8] == b"\x89PNG\r\n\x1a\n"
        types.add(chunk_type.decode("ascii"))
        offset += length
    assert {"ic07", "ic08", "ic09", "ic10", "ic11", "ic12", "ic13", "ic14"} <= types


def test_web_app_serves_and_shows_the_icon():
    html = (STUDIO / "index.html").read_text(encoding="utf-8")
    assert 'href="/favicon.svg"' in html
    assert 'href="/favicon.ico"' in html
    assert 'href="/apple-touch-icon.png"' in html
    assert "/vite.svg" not in html
    for ref in ("favicon.svg", "favicon.ico", "apple-touch-icon.png"):
        assert (PUBLIC / ref).is_file(), ref

    sidebar = (STUDIO / "src" / "renderer" / "components" / "layout" / "Sidebar.tsx").read_text(encoding="utf-8")
    topbar = (STUDIO / "src" / "renderer" / "components" / "layout" / "TopBar.tsx").read_text(encoding="utf-8")
    assert 'src="/icon.svg"' in sidebar
    assert 'src="/icon.svg"' in topbar


def test_electron_and_builder_use_the_icon():
    pkg = json.loads((STUDIO / "package.json").read_text(encoding="utf-8"))
    build = yaml.safe_load((STUDIO / "electron-builder.yml").read_text(encoding="utf-8"))
    for platform in ("win", "mac"):
        icon = STUDIO / build[platform]["icon"]
        assert icon.is_file(), icon
    linux_icons = STUDIO / build["linux"]["icon"]
    for size in (16, 24, 32, 48, 64, 128, 256, 512):
        assert (linux_icons / f"{size}x{size}.png").is_file(), size
    assert build["win"]["icon"] == "src/renderer/assets/icon.ico"
    assert build["linux"]["icon"] == "build/icons"
    assert build["linux"]["category"] == "AudioVideo"
    assert pkg["main"] == "dist/main/index.js"
    assert "build:web" in pkg["scripts"]["electron"]

    main_ts = (STUDIO / "src" / "main" / "index.ts").read_text(encoding="utf-8")
    assert "icon: resolveIconPath()" in main_ts
    assert "app.setAppUserModelId(SHELL.appId)" in main_ts
    shell_config = (STUDIO / "src" / "main" / "shell-config.ts").read_text(encoding="utf-8")
    assert "appId: 'com.pvse.studio'" in shell_config
    assert "requestSingleInstanceLock" in main_ts
    assert "startDesktopServer" in main_ts and "ensureEngine" in main_ts
    assert "path.join(__dirname, '..', 'renderer', 'index.html')" not in main_ts

    runtime_ts = (STUDIO / "src" / "main" / "runtime.ts").read_text(encoding="utf-8")
    assert "/api/v1/health" in runtime_ts
    assert "startsWith('/api/')" in runtime_ts
    assert "startsWith(rootDir + path.sep)" in runtime_ts


def test_windows_shortcut_launches_the_studio_with_the_icon():
    shortcut_ps1 = SCRIPTS / "install-desktop-shortcut.ps1"
    shortcut_cmd = SCRIPTS / "install-desktop-shortcut.cmd"
    assert shortcut_ps1.is_file() and shortcut_cmd.is_file()
    ps1 = shortcut_ps1.read_text(encoding="utf-8")
    cmd = shortcut_cmd.read_text(encoding="utf-8")
    assert "src\\renderer\\assets\\icon.ico" in ps1
    assert "start-local.ps1" in ps1 and "-Desktop" in ps1
    assert "-WindowStyle Hidden" in ps1
    assert 'GetFolderPath("Desktop")' in ps1 and 'GetFolderPath("Programs")' in ps1
    assert "PVSE Studio.lnk" in ps1
    assert ps1.count("{") == ps1.count("}")
    assert ps1.count("(") == ps1.count(")")
    assert "install-desktop-shortcut.ps1" in cmd

    launcher = (SCRIPTS / "start-local.ps1").read_text(encoding="utf-8")
    assert "param([switch]$OpenBrowser, [switch]$Desktop)" in launcher
    assert "electron.cmd" in launcher and "build:main" in launcher and "build:web" in launcher
    assert "Start-Job" in launcher and "Start-Process $Url" in launcher
    assert "already running" in launcher


def test_linux_desktop_shortcut_installs_launcher_and_icons():
    script = SCRIPTS / "install-desktop-shortcut.sh"
    assert script.is_file()
    text = script.read_text(encoding="utf-8")
    assert 'EXEC="\\"$LAUNCHER\\" --desktop"' in text
    assert 'LAUNCHER="$ROOT/scripts/start-local.sh"' in text
    assert "[Desktop Entry]" in text and "Icon=pvse-studio" in text
    assert "Terminal=false" in text
    assert "16 24 32 48 64 128 256 512" in text
    assert "--remove" in text
    result = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
