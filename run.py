"""Start LocalShare's FastAPI server and open its locally served dashboard."""

from __future__ import annotations

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser


PROJECT_ROOT = Path(__file__).resolve().parent
VENV_DIR = PROJECT_ROOT / ".venv"
DEFAULT_PORT = 8765
STARTUP_TIMEOUT_SECONDS = 45
SHUTDOWN_TIMEOUT_SECONDS = 8
HEALTH_POLL_INTERVAL_SECONDS = 0.25


def log(level: str, message: str) -> None:
    print(f"[{level}] {message}", flush=True)


def python_executable() -> Path:
    """Use the project's venv when its platform-specific interpreter exists."""
    if VENV_DIR.is_dir():
        candidates = (
            (VENV_DIR / "Scripts" / "python.exe", VENV_DIR / "Scripts" / "python")
            if os.name == "nt"
            else (VENV_DIR / "bin" / "python", VENV_DIR / "bin" / "python3")
        )
        for candidate in candidates:
            if candidate.is_file():
                return candidate
        log("WARN", f".venv exists but has no usable Python; using {sys.executable}")
    else:
        log("INFO", "No project .venv found; using the current Python interpreter.")
    return Path(sys.executable)


def check_dependencies(python: Path) -> bool:
    """Check runtime imports without installing or changing the environment."""
    check = (
        "import importlib.util; "
        "names=('fastapi','uvicorn','multipart','qrcode','PIL'); "
        "missing=[name for name in names if importlib.util.find_spec(name) is None]; "
        "print(','.join(missing))"
    )
    try:
        result = subprocess.run(
            [str(python), "-c", check],
            cwd=PROJECT_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        detail = getattr(exc, "stderr", None) or str(exc)
        log("ERROR", f"Could not check dependencies with {python}: {detail.strip()}")
        return False

    missing = [name for name in result.stdout.strip().split(",") if name]
    if missing:
        log("ERROR", "Missing required Python packages: " + ", ".join(missing))
        log("INFO", f"Install them with: {python} -m pip install -r backend{os.sep}requirements.txt")
        return False
    log("SUCCESS", f"Required packages are available in {python}.")
    return True


def selected_port() -> int:
    """Read the optional launcher port override, defaulting to the documented port."""
    raw_port = os.environ.get("LOCALSHARE_PORT", str(DEFAULT_PORT))
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ValueError("LOCALSHARE_PORT must be an integer from 1 to 65535") from exc
    if not 1 <= port <= 65535:
        raise ValueError("LOCALSHARE_PORT must be an integer from 1 to 65535")
    return port


def start_backend(python: Path, port: int) -> subprocess.Popen:
    command = [
        str(python), "-m", "uvicorn", "app.main:app", "--app-dir", "backend",
        "--host", "0.0.0.0", "--port", str(port),
    ]
    options: dict[str, object] = {
        "cwd": PROJECT_ROOT,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    return subprocess.Popen(command, **options)


def health_check(port: int) -> bool:
    """Require the actual LocalShare health response, not just an open port."""
    url = f"http://127.0.0.1:{port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=1.5) as response:
            if response.status != 200:
                return False
            payload = json.loads(response.read().decode("utf-8"))
            return payload.get("status") == "ok" and payload.get("service") == "LocalShare"
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, AttributeError):
        return False


def wait_until_ready(process: subprocess.Popen, port: int) -> bool:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        return_code = process.poll()
        if return_code is not None:
            log("ERROR", f"Backend exited before becoming ready (exit code {return_code}).")
            return False
        if health_check(port):
            # Allow a competing process on the same port to fail its bind first.
            time.sleep(0.2)
            return_code = process.poll()
            if return_code is not None:
                log("ERROR", f"Backend exited during startup (exit code {return_code}).")
                return False
            return True
        time.sleep(HEALTH_POLL_INTERVAL_SECONDS)
    log("ERROR", f"Backend did not become ready within {STARTUP_TIMEOUT_SECONDS} seconds.")
    return False


def stop_backend(process: subprocess.Popen) -> None:
    """Request graceful shutdown, then force-clean the process tree if necessary."""
    if process.poll() is not None:
        return
    log("INFO", "Stopping backend...")
    try:
        if os.name == "nt":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            os.killpg(process.pid, signal.SIGTERM)
    except (OSError, AttributeError):
        process.terminate()

    try:
        process.wait(timeout=SHUTDOWN_TIMEOUT_SECONDS)
        return
    except subprocess.TimeoutExpired:
        log("WARN", "Backend did not stop in time; forcing shutdown.")

    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            process.kill()
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        log("ERROR", "Could not confirm that the backend process stopped.")


def main() -> int:
    print("===================================")
    print("          LOCALSHARE")
    print("===================================", flush=True)

    log("INFO", "Checking Python environment...")
    python = python_executable()
    if not check_dependencies(python):
        return 1
    try:
        port = selected_port()
    except ValueError as exc:
        log("ERROR", str(exc))
        return 2

    log("INFO", f"Starting backend on 0.0.0.0:{port}...")
    try:
        process = start_backend(python, port)
    except OSError as exc:
        log("ERROR", f"Could not start backend: {exc}")
        return 1

    dashboard_url = f"http://localhost:{port}/"
    try:
        log("INFO", "Waiting for server health check...")
        if not wait_until_ready(process, port):
            stop_backend(process)
            return 1

        log("SUCCESS", "Backend is ready!")
        if webbrowser.open(dashboard_url):
            log("SUCCESS", "Dashboard opened in the default browser.")
        else:
            log("WARN", "Could not open a browser automatically; open the URL below.")
        print(f"\nURL: {dashboard_url}", flush=True)
        print("Press Ctrl+C to stop LocalShare.", flush=True)

        while process.poll() is None:
            time.sleep(0.5)
        return_code = process.returncode
        log("ERROR", f"Backend stopped unexpectedly (exit code {return_code}).")
        return return_code if return_code else 1
    except KeyboardInterrupt:
        print("", flush=True)
        log("INFO", "Ctrl+C received.")
        return 0
    finally:
        stop_backend(process)


if __name__ == "__main__":
    raise SystemExit(main())
