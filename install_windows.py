"""Prepare LocalShare for Windows 7 x64 from its bundled offline packages."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
WHEELHOUSE = ROOT / "downloads" / "windows7-python-3.8.10-x64"
PYTHON_INSTALLER = ROOT / "downloads" / "python-3.8.10-amd64.exe"
# SHA-256 published by the Chocolatey verification record for the official python.org file.
PYTHON_INSTALLER_SHA256 = "7628244cb53408b50639d2c1287c659f4e29d3dfdb9084b11aed5870c0c6a48a"


def log(message: str) -> None:
    print(f"[LocalShare setup] {message}", flush=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def python38_from_launcher() -> Path | None:
    launcher = shutil.which("py")
    if not launcher:
        return None
    result = subprocess.run(
        [launcher, "-3.8-64", "-c", "import sys; sys.stdout.buffer.write(sys.executable.encode('utf-8'))"],
        capture_output=True,
        check=False,
    )
    if result.returncode == 0:
        candidate = Path(result.stdout.decode("utf-8").strip())
        if candidate.is_file():
            return candidate
    return None


def python38_install_locations() -> list[Path]:
    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA")
    program_files = os.environ.get("ProgramFiles")
    if local_app_data:
        candidates.append(Path(local_app_data) / "Programs" / "Python" / "Python38" / "python.exe")
    if program_files:
        candidates.append(Path(program_files) / "Python38" / "python.exe")
    candidates.extend((Path(r"C:\Program Files\Python38\python.exe"), Path(r"C:\Python38\python.exe")))
    return candidates


def ensure_python38() -> Path:
    if sys.version_info[:2] == (3, 8) and struct.calcsize("P") == 8:
        return Path(sys.executable)

    existing = python38_from_launcher()
    if existing:
        return existing

    if not PYTHON_INSTALLER.is_file():
        raise RuntimeError(f"Bundled Python installer is missing: {PYTHON_INSTALLER}")
    log("Checking the bundled Python 3.8.10 installer SHA-256...")
    if sha256_file(PYTHON_INSTALLER).lower() != PYTHON_INSTALLER_SHA256:
        raise RuntimeError("Python installer SHA-256 does not match; refusing to run it.")

    log("Installing Python 3.8.10 x64 for the current Windows user...")
    subprocess.run(
        [
            str(PYTHON_INSTALLER), "/quiet", "InstallAllUsers=0", "PrependPath=1",
            "Include_launcher=1", "Include_pip=1", "Include_test=0", "Include_doc=0",
        ],
        check=True,
    )
    existing = python38_from_launcher()
    if existing:
        return existing
    for candidate in python38_install_locations():
        if candidate.is_file():
            return candidate
    raise RuntimeError("Python was installed but could not be located. Restart Windows and run install_windows.bat again.")


def python_version(python: Path) -> tuple[int, int] | None:
    result = subprocess.run(
        [str(python), "-c", "import sys; print('%d.%d' % sys.version_info[:2])"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        return None
    try:
        major, minor = result.stdout.strip().split(".", 1)
        return int(major), int(minor)
    except ValueError:
        return None


def is_64bit_python(python: Path) -> bool:
    result = subprocess.run(
        [str(python), "-c", "import struct; print(struct.calcsize('P'))"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.returncode == 0 and result.stdout.strip() == "8"


def venv_python_path(environment: Path) -> Path:
    return environment / "Scripts" / "python.exe"


def install_dependencies(dev: bool = False) -> int:
    if sys.platform != "win32":
        log("This installer is for Windows only; use the normal pip instructions on macOS/Linux.")
        return 2
    if platform.machine().lower() not in {"amd64", "x86_64"} or struct.calcsize("P") != 8:
        log("The bundled offline packages require Windows x64 and 64-bit Python.")
        return 2
    if not any(WHEELHOUSE.glob("*.whl")):
        log(f"Wheelhouse is empty or missing: {WHEELHOUSE}")
        return 2

    try:
        base_python = ensure_python38()
    except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
        log(str(error))
        return 2

    environment = ROOT / ".venv"
    environment_python = venv_python_path(environment)
    if environment.exists():
        if not environment_python.is_file():
            log(f"An unusable .venv exists at {environment}; rename it, then rerun setup.")
            return 2
        if python_version(environment_python) != (3, 8) or not is_64bit_python(environment_python):
            log("The existing .venv is not Python 3.8 x64. Rename it to keep it, then rerun setup.")
            return 2
    else:
        log("Creating the project .venv with Python 3.8...")
        try:
            subprocess.run([str(base_python), "-m", "venv", str(environment)], cwd=ROOT, check=True)
        except (OSError, subprocess.CalledProcessError) as error:
            log(f"Could not create .venv: {error}")
            return 2

    requirements = ROOT / "backend" / ("requirements-windows7-dev.txt" if dev else "requirements-windows7.txt")
    log("Installing pinned Windows 7 packages from the local wheelhouse (no internet required)...")
    result = subprocess.run(
        [
            str(environment_python), "-m", "pip", "install", "--no-index",
            "--find-links", str(WHEELHOUSE), "-r", str(requirements),
        ],
        cwd=ROOT,
        check=False,
    )
    if result.returncode:
        log("Package installation failed. Check that all project files were copied and the target is Windows x64.")
        return result.returncode

    log("Setup is complete. Start LocalShare with: .venv\\Scripts\\python.exe run.py")
    if dev:
        log("Run the backend tests with: .venv\\Scripts\\python.exe -m pytest")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev", action="store_true", help="also install pytest/httpx for development tests")
    arguments = parser.parse_args()
    if sys.platform != "win32":
        return install_dependencies(arguments.dev)
    if sys.version_info[:2] != (3, 8) or struct.calcsize("P") != 8:
        try:
            python = ensure_python38()
        except (OSError, RuntimeError, subprocess.CalledProcessError) as error:
            log(str(error))
            return 2
        log(f"Restarting setup with {python}...")
        return subprocess.run(
            [str(python), str(Path(__file__).resolve()), *sys.argv[1:]], cwd=ROOT, check=False
        ).returncode
    return install_dependencies(arguments.dev)


if __name__ == "__main__":
    raise SystemExit(main())
