# Windows x64 — CPython 3.13 wheelhouse

This is the previously prepared offline wheelhouse for Windows x64 and CPython 3.13. It is not for Windows 7; use Python 3.8 and the `windows7-python-3.8.10-x64` folder on Windows 7.

To use this wheelhouse on a newer 64-bit Windows installation, install Python 3.13.17 from `downloads/python-3.13.17-amd64.exe`, then run these commands from the project root:

```powershell
py -3.13-64 -m venv .venv313
.venv313\Scripts\python.exe -m pip install --no-index --find-links=downloads\windows-python-3.13-x64 -r backend\requirements.txt
.venv313\Scripts\python.exe run.py
```

For tests, use `backend\requirements-dev.txt` in place of `backend\requirements.txt`.

The root `install_windows.bat` and `install_windows.py` now specifically set up Python 3.8 for Windows 7. The Python 3.13 wheelhouse remains available for manual setup on newer Windows.

- `requirements-windows.txt` was used to resolve Windows-only extras when this wheelhouse was built on macOS.
- `uvloop` is omitted; Uvicorn does not use it on Windows.
- These packages target Windows x64 only, not Windows ARM64, 32-bit Windows, macOS, or Python 3.8.
- Verify package hashes with `SHA256SUMS.txt`.
