# InputLock

Block laptop keyboard and trackpad while allowing a selected USB mouse. Runs from the system tray.

## Setup

Requires Python 3.11+.

```powershell
cd C:\Users\hheaf\Projects\InputLock
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

Only one instance may run at a time.

### If you see `cannot import name '_imaging' from 'PIL'`

Pillow’s native extension did not install correctly. With the venv activated:

```powershell
python -m pip uninstall -y pillow
python -m pip install --only-binary=:all: "Pillow>=10.0"
python main.py
```

If that still fails, recreate the venv:

```powershell
deactivate
Remove-Item -Recurse -Force .venv
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```

## Usage

1. On first launch, pick your USB mouse from the list.
2. **Left-click** the tray icon (green padlock) to open the toggle panel.
3. Turn **Lock inputs** on — keyboard and trackpad disable; USB mouse keeps working.
4. While locked, the panel stays pinned in the **bottom-right corner** on top of other windows.
5. Turn lock off, or choose **Exit** from the right-click menu, to restore all inputs.

**Emergency unlock:** Ctrl+Alt+Del → Task Manager → end InputLock.

Right-click menu also offers **Re-detect mouse** if you swap USB devices.

## Build standalone EXE

Requires the dev venv with PyInstaller installed (`pip install -r requirements.txt`).

```powershell
cd C:\Users\hheaf\Projects\InputLock
.\.venv\Scripts\Activate.ps1
.\scripts\build.ps1
```

Output: `dist\InputLock.exe` (~20–30 MB, single file, no console window). Task Manager shows **InputLock** (not Python).

**Note:** Running via `python main.py` during development will still appear as **Python** in Task Manager. Use the built `.exe` for the correct name.

Copy `InputLock.exe` anywhere and double-click to run. Settings still save to `%AppData%\InputLock\settings.json`.

To rebuild after code changes, run `.\scripts\build.ps1` again.

## CLI testing (optional)

```powershell
python -m scripts.hook_prototype list-devices
python -m scripts.hook_prototype lock-test --seconds 30
```

## How it stays safe

Input blocking only exists while InputLock is running. Closing the app, ending it from Task Manager, or shutting down Windows removes the hooks and restores all inputs. Lock state is never saved across reboots.

- **Shutdown / logoff handler** — unlocks inputs when Windows shuts down or signs out.
- **1-hour failsafe timer** — if lock is left on, inputs automatically unlock after 1 hour with a notification.
- **USB unplug failsafe** — if the allowed USB mouse is unplugged while locked, inputs unlock immediately.
- **Always starts unlocked** — only your USB mouse choice is saved between sessions, not lock state.
