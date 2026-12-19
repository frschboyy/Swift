# Screen control trial: turning it on and off

For the 10-task test: [`screen-control-test-sheet.md`](screen-control-test-sheet.md).

## Turning the trial on

Your everyday Swift isn't changed: its code, its `.venv` and its `config.yaml` stay as they are. Only one Swift can
run at a time, so yours is closed during the test. Both share the same history, memory and timers.

1. Once only, make the trial's own environment:

   ```powershell
   uv venv --python 3.12 "$env:USERPROFILE\swift-screen-trial"
   ```

   ```powershell
   uv pip install --python "$env:USERPROFILE\swift-screen-trial\Scripts\python.exe" --require-hashes --only-binary :all: -r "$env:USERPROFILE\Documents\Swift\.claude\worktrees\cua-driver-trial-5d6ddd\spikes\screen_control\requirements.txt"
   ```

2. Once only, give the trial its own copy of your settings:

   ```powershell
   Copy-Item "$env:USERPROFILE\Documents\Swift\config.yaml" "$env:USERPROFILE\Documents\Swift\.claude\worktrees\cua-driver-trial-5d6ddd\config.yaml"
   ```

   In that **copy**, add this line under `desktop:` (add `desktop:` if it isn't there). Not in your own file: your
   everyday Swift doesn't know the setting and wouldn't start.

   ```yaml
   desktop:
     screen_control_python: "%USERPROFILE%/swift-screen-trial/Scripts/python.exe"
   ```

3. Tray → **Quit Swift**.
4. In a new PowerShell window, start the trial. These settings last only as long as that window:

   ```powershell
   $env:SWIFT_ROOT = "$env:USERPROFILE\Documents\Swift\.claude\worktrees\cua-driver-trial-5d6ddd"
   ```

   ```powershell
   $env:PYTHONPATH = "$env:SWIFT_ROOT\src"
   ```

   ```powershell
   $env:SWIFT_PYTHON = "$env:USERPROFILE\Documents\Swift\.venv\Scripts\python.exe"
   ```

   ```powershell
   Set-Location "$env:USERPROFILE\Documents\Swift\overlay"; npm run tauri dev
   ```

5. Check it's on: this should print a line with `screen control trial` and `on` true.

   ```powershell
   Select-String "screen control trial" "$env:LOCALAPPDATA\Swift\logs\swift.log" | Select-Object -Last 1
   ```

For tasks 5 and 6, open `spikes\screen_control\test_form.html` from the trial's folder in Edge.

## Swift's own times, with no content

```powershell
Select-String "screen timing|claude started" "$env:LOCALAPPDATA\Swift\logs\swift.log" | Select-Object -Last 40
```

- **First action** is `ms` minus `owner_ms` on the request's first `action` line. `ms` counts from the start of the
  request; `owner_ms` is how much of it was you answering. If the task only reads, use its first `look` line.
- **Total** is the same sum on its last line. It leaves out the spoken answer, so use your stopwatch for that.
- **Which way it was answered:** a `claude started` line says which model ran, and whether it was already started
  (`warm=True`). No such line means no model was used. The trial always reads window text, never a picture.

## Turning it off

Tray → **Quit Swift**, close that PowerShell window, then start Swift the way you always do. To remove the trial
completely, also delete the folder `swift-screen-trial` in your user folder.
