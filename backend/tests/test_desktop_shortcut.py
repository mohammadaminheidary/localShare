from pathlib import Path

from create_shortcut import render_shortcut


def test_windows_desktop_launcher_uses_project_launcher():
    filename, content = render_shortcut(Path(r"C:\LocalShare Project"), "win32")

    assert filename == "LocalShare.bat"
    assert 'cd /d "C:\\LocalShare Project"' in content
    assert "python run.py" in content
    assert "pause" in content


def test_macos_desktop_launcher_is_shell_clickable_and_uses_project_launcher():
    filename, content = render_shortcut(Path("/Users/test/LocalShare Project"), "darwin")

    assert filename == "LocalShare.command"
    assert content.startswith("#!/bin/sh\n")
    assert "cd '/Users/test/LocalShare Project'" in content
    assert "python3 run.py" in content
