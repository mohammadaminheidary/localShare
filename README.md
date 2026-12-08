# LocalShare

**Private, local-network file transfer between a Windows computer and your devices.**

LocalShare runs a small FastAPI server on your computer and serves its dashboard directly. Pair a device, then send files over the same local network using **Wi-Fi, wired Ethernet (LAN), or a mix of both**. Internet access is not required for transfers.

> **Network example:** connect the Windows host to your router by Ethernet and connect an Android phone to that router by Wi-Fi. Open the host's LAN address on the phone, pair it, and transfer files locally.

## How local transfer works

```text
Android phone ── Wi-Fi ──┐
                          ├── Router / local network ── Ethernet ── Windows PC
Other device ── Wi-Fi ───┘                                      LocalShare server
```

Wi-Fi and Ethernet are both ways to join a local network. They can communicate when the router bridges those connections and assigns the devices addresses on a reachable network. The computer hosting LocalShare must stay on and the server must be running while transferring. A router or Internet connection is not strictly necessary if devices share a reachable LAN, but a router is the usual setup.

LocalShare uses HTTP on TCP port `8765` by default. For another device, use the Windows computer's **private LAN IPv4 address**, for example `http://192.168.1.20:8765/`—not `localhost`, which refers to the device opening the browser. Allow inbound TCP `8765` on the Windows **Private** firewall profile when prompted. Guest Wi-Fi, client isolation, VLAN rules, or a firewall can prevent devices from reaching one another.

## Start the server

### Windows 10 and newer

Install Python 3.10 or newer, open PowerShell in the project folder, then run:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
python run.py
```

### Windows 7 x64 (offline setup)

The Windows 7 setup uses Python 3.8.10 x64 and pinned offline wheels. The large installer and wheel files are not included in this GitHub source snapshot. Before using the offline installer, obtain the matching Windows 7 assets described in [MANUAL_LIBRARY_DOWNLOADS.md](MANUAL_LIBRARY_DOWNLOADS.md) and place them under `downloads/` with the documented filenames. Then extract the project folder and run:

```bat
install_windows.bat
.venv\Scripts\python.exe run.py
```

For development dependencies and tests, use `install_windows.bat --dev`, then `.venv\Scripts\python.exe -m pytest`. Windows 7 may require Microsoft's KB2533623 update. The installer verifies the Python installer checksum and creates the virtual environment without downloading packages once all required assets are present.

Windows 7 and Python 3.8 are unsupported legacy platforms and no longer receive security updates. Use this setup only on a trusted local network. The Windows 7 flow has not been validated on every Windows 7 device or browser.

### macOS

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r backend/requirements.txt
python3 run.py
```

The launcher checks that dependencies are installed, starts Uvicorn on `0.0.0.0:8765`, waits for the health endpoint, and opens the dashboard at [http://localhost:8765/](http://localhost:8765/). Press **Ctrl+C** in the terminal to stop it. FastAPI serves the frontend; no separate web server or frontend build step is needed.

To create a desktop shortcut on the current computer, run `python create_shortcut.py` (Windows) or `python3 create_shortcut.py` (macOS). For manual package downloads and installation steps, see [MANUAL_LIBRARY_DOWNLOADS.md](MANUAL_LIBRARY_DOWNLOADS.md).

## Connect a phone and transfer files

1. Start LocalShare on the Windows computer and keep it running.
2. Find the computer's private IPv4 address. On Windows, run `ipconfig` and look under the active Ethernet or Wi-Fi adapter. Enter `http://<PC-IP>:8765/` in the phone browser to open the dashboard over the LAN.
3. Make sure the phone and computer can reach each other through the same router/LAN. For example, the PC can use Ethernet while the phone uses Wi-Fi. On an isolated guest network, switch the phone to the main Wi-Fi network.
4. In the Android app, enter the server address and check the connection. On the Windows dashboard, open **Devices**, choose the address the phone can reach, and create a temporary QR code. Scan it in the Android app. Review the request on the Windows dashboard and approve it.
5. After pairing, use the dashboard or Android app to select files and upload or download them. The Android app streams file data; the dashboard displays actual browser upload progress.

The Android project is in [`android/`](android/). Open that folder in Android Studio with JDK 17 and Android SDK platform 36 installed. Gradle commands, when Gradle 8.13 is available, are:

```sh
cd android
gradle :app:testDebugUnitTest
gradle :app:assembleDebug
```

The Android source and unit tests do not prove a real phone-to-PC transfer has succeeded. Validate pairing and transfers on the target phone and Windows computer.

## Dashboard and API

The responsive dashboard is plain HTML, CSS, and vanilla JavaScript under [`frontend/`](frontend/); it is served by FastAPI. It includes file management, queued uploads, downloads, device pairing, and settings. The PWA shell can be cached where the browser supports service workers, but file operations always require the server to be reachable.

| Endpoint | Purpose |
| --- | --- |
| `GET /` | Dashboard |
| `GET /api/health` | Server health |
| `GET /api/network/info` | Local network address candidates |
| `POST /api/pairing/create` | Create a short-lived QR/PIN pairing session |
| `POST /api/pairing/request` | Submit pairing credentials |
| `GET /api/devices` | List paired devices (host dashboard) |
| `GET /api/files` | List files |
| `POST /api/files/upload` | Upload file(s) |
| `GET /api/files/download/{file_id}` | Download a file |

The complete route behavior is implemented in [`backend/app/main.py`](backend/app/main.py). The server stores files under `storage/` by default. Set `LOCALSHARE_STORAGE` or `LOCALSHARE_DATABASE` to choose different locations, `LOCALSHARE_MAX_UPLOAD_BYTES` to change the per-file size limit (default 10 GiB), or `LOCALSHARE_PORT` to change the launcher port.

## Development and tests

Install development dependencies and run the Python suite from the project root:

```sh
python -m pip install -r backend/requirements-dev.txt
python -m pytest
```

Run the dashboard JavaScript tests from `frontend/`:

```sh
npm test
```

Backend tests use temporary storage and database locations. They do not modify the configured user storage. Windows 7 offline development dependencies are listed in `backend/requirements-windows7-dev.txt` and bundled in the Windows 7 wheelhouse.

## Security and limitations

- There is no administrator login. Anyone who can use the host computer can access its dashboard and device-management controls.
- Remote file APIs require a valid per-device bearer token. Tokens can be revoked from the host dashboard.
- Pairing requests are short-lived. Android QR pairing requires approval on the host; the PWA also supports a short-lived four-digit PIN flow that registers the browser immediately. Use PIN pairing only on a trusted LAN and share it only with the intended device.
- HTTP traffic is **not encrypted**. A participant able to monitor the LAN could observe pairing data or device tokens. Use LocalShare only on a network you trust; HTTPS is not implemented.
- Do not expose port `8765` to the public Internet. Keep the firewall rule limited to the Private profile and local subnet.
- A browser's service-worker and camera features may be unavailable for a private IP served over plain HTTP. Manual PIN entry is available for PWA pairing in that case.
- Uploads enforce the configured per-file limit and stream to disk. Download resume, transfer cancellation, persistent transfer history, and integrity verification are not implemented.
- Storage capacity is not reported by the API. Choose a storage directory with enough free space and appropriate operating-system permissions.

For Windows firewall access, an elevated PowerShell can add a persistent LAN-only rule:

```powershell
New-NetFirewallRule -DisplayName "LocalShare 8765" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8765 -Profile Private -RemoteAddress LocalSubnet
```

## Project structure

```text
backend/      FastAPI application, services, database, and tests
frontend/     Dashboard, styles, JavaScript, and PWA shell
android/      Native Android client source
downloads/    Offline setup instructions and checksums; binary packages are distributed separately
run.py        Cross-platform backend launcher
```
