"""Static checks on the local start scripts (bash, PowerShell and cmd wrapper)."""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASH = ROOT / "scripts" / "start-local.sh"
PS1 = ROOT / "scripts" / "start-local.ps1"
CMD = ROOT / "scripts" / "start-local.cmd"


def test_launcher_files_exist_and_bash_parses():
    assert BASH.is_file() and PS1.is_file() and CMD.is_file()
    result = subprocess.run(["bash", "-n", str(BASH)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_launchers_start_the_same_servers():
    bash = BASH.read_text(encoding="utf-8")
    ps1 = PS1.read_text(encoding="utf-8")
    for text in (bash, ps1):
        assert "pvse.api.main:app" in text
        assert "/api/v1/health" in text
        assert "render-worker.js" in text
        assert "pvse-studio" in text
        assert "PVSE_API_URL" in text
        assert "8000" in text and "3000" in text
        assert "PVSE_API_PORT" in text and "PVSE_UI_PORT" in text
        assert "PVSE_PYTHON" in text


def test_windows_scripts_wire_together():
    ps1 = PS1.read_text(encoding="utf-8")
    cmd = CMD.read_text(encoding="utf-8")
    assert ".venv\\Scripts\\python.exe" in ps1
    assert "Start-Process" in ps1 and "Stop-Process" in ps1
    assert ps1.count("{") == ps1.count("}")
    assert ps1.count("(") == ps1.count(")")
    assert "start-local.ps1" in cmd
    assert "-ExecutionPolicy Bypass" in cmd
