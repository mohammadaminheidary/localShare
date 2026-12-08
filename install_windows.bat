@echo off
setlocal
set "ROOT=%~dp0"
set "PYTHON38=%LOCALAPPDATA%\Programs\Python\Python38\python.exe"
set "INSTALLER=%ROOT%downloads\python-3.8.10-amd64.exe"
set "EXPECTED=76 28 24 4c b5 34 08 b5 06 39 d2 c1 28 7c 65 9f 4e 29 d3 df db 90 84 b1 1a ed 58 70 c0 c6 a4 8a"

where py >nul 2>nul
if not errorlevel 1 (
    py -3.8-64 --version >nul 2>nul
    if not errorlevel 1 for /f "delims=" %%P in ('py -3.8-64 -c "import sys; print(sys.executable)"') do set "PYTHON38=%%P"
)
if exist "%PYTHON38%" goto run_setup
if not exist "%INSTALLER%" goto missing_installer

where certutil >nul 2>nul
if errorlevel 1 goto missing_certutil
certutil -hashfile "%INSTALLER%" SHA256 | findstr /i "%EXPECTED%" >nul
if errorlevel 1 goto bad_checksum

echo Installing the bundled Python 3.8.10 x64 for Windows 7...
"%INSTALLER%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_pip=1 Include_test=0 Include_doc=0
if errorlevel 1 goto python_install_failed
if not exist "%PYTHON38%" goto python_not_found

:run_setup
"%PYTHON38%" "%ROOT%install_windows.py" %*
set "LOCALSHARE_EXIT=%ERRORLEVEL%"
if not "%LOCALSHARE_EXIT%"=="0" echo LocalShare setup failed with exit code %LOCALSHARE_EXIT%.
pause
exit /b %LOCALSHARE_EXIT%

:missing_installer
echo Python 3.8.10 x64 installer is missing from downloads.
pause
exit /b 2

:missing_certutil
echo Windows certutil was not found; cannot verify the bundled Python installer.
pause
exit /b 2

:bad_checksum
echo The bundled Python installer checksum did not match. Setup was cancelled.
pause
exit /b 2

:python_install_failed
echo Python installation failed. Windows 7 SP1 and KB2533623 are required.
pause
exit /b 2

:python_not_found
echo Python was installed but could not be found at "%PYTHON38%".
echo Restart Windows and run this file again.
pause
exit /b 2
