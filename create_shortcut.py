"""Create a clickable LocalShare launcher on this computer's Desktop."""

from __future__ import annotations

import os
from pathlib import Path
import shlex
import sys


PROJECT_ROOT = Path(__file__).resolve().parent


def render_shortcut(project_root: Path, platform: str) -> tuple[str, str]:
    """Return the desktop filename and launcher content for the requested OS."""
    # The caller supplies the resolved checkout path; keeping rendering pure also
    # lets the Windows and macOS templates be checked on either platform.
    root = str(project_root)
    if platform.startswith("win"):
        quoted_root = root.replace('"', '""')
        return "LocalShare.bat", (
            "@echo off\r\n"
            f'cd /d "{quoted_root}"\r\n'
            "python run.py\r\n"
            'set "LOCALSHARE_EXIT=%ERRORLEVEL%"\r\n'
            'echo LocalShare stopped (exit %LOCALSHARE_EXIT%).\r\n'
            "pause\r\n"
            "exit /b %LOCALSHARE_EXIT%\r\n"
        )

    quoted_root = shlex.quote(root)
    return "LocalShare.command", (
        "#!/bin/sh\n"
        f"cd {quoted_root} || exit 1\n"
        "python3 run.py\n"
        'status=$?\n'
        'printf "\\nLocalShare stopped (exit %s). Press Return to close." "$status"\n'
        "read _\n"
        "exit \"$status\"\n"
    )


def desktop_directory() -> Path:
    """Return the user's Desktop, allowing an override for managed setups."""
    override = os.environ.get("LOCALSHARE_DESKTOP")
    return Path(override).expanduser() if override else Path.home() / "Desktop"


def main() -> int:
    filename, content = render_shortcut(PROJECT_ROOT, sys.platform)
    desktop = desktop_directory()
    desktop.mkdir(parents=True, exist_ok=True)
    shortcut = desktop / filename
    # Path.write_text(..., newline=...) was added after Python 3.8.
    shortcut.write_bytes(content.encode("utf-8"))
    if filename.endswith(".command"):
        shortcut.chmod(0o755)
    print(f"Created LocalShare desktop launcher: {shortcut}")
    print("Double-click it to start LocalShare and open the dashboard.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
