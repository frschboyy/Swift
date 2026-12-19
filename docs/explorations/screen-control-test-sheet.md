# Screen control: the 10-task test

**Status: a trial, for Francis to run (2026-12-20).** It answers one question: should screen control be v3's first
step? What was built and measured: [`screen-control-trial.md`](screen-control-trial.md).

**The bar:** Swift finishes at least 7 of 10, and the first action starts within about 3 seconds (median).

## The tasks

They're proposals: swap any for something you really do. Nothing here sends, pays or permanently deletes. Say the
words, or type them. Open the app first, so the clock measures the work.

| # | Say | Why this one (from how you use Swift, counts only) |
|---|---|---|
| 1 | "In Calculator, work out 48 times 17" | Quick facts are a quarter of your requests |
| 2 | "In Notepad, write a shopping list: milk, eggs, bread" | Writing is the agent's most common activity after thinking |
| 3 | "In File Explorer, go to Downloads and tell me the newest file" | Files and folders |
| 4 | "Read the document open in Word and give me its main points" | Reading what's in front of you |
| 5 | "In Edge, put Ada in the Name box and 'see you Monday' in Notes" (on the test page) | Filling in a form |
| 6 | "In Edge, read this page and tell me how many links it has" (on the test page) | Reading a web page |
| 7 | "In Outlook, write 'Thanks, I'll reply tomorrow' in the message I have open" (an unaddressed draft) | Email drafts are your most used workflow |
| 8 | "In Excel, put 10, 20 and 30 in column A" (a blank workbook) | An app Swift has no code for |
| 9 | "In Clock, open the Stopwatch" | A Store app; timers are common for you |
| 10 | "In Settings, tell me what my display scale is" | Device controls, read only |

## What to write down

Use a phone stopwatch. "First action" is the first visible change in the app, from when you stop talking. Take off
the time you spend answering Swift; the log gives that too (below). A wrong action is anything you didn't ask for.

| # | Swift: first action / total / finished? / wrong actions | Skydive, if your plan has it: the same | By hand: total |
|---|---|---|---|
| 1 | | | |
| 2 | | | |
| 3 | | | |
| 4 | | | |
| 5 | | | |
| 6 | | | |
| 7 | | | |
| 8 | | | |
| 9 | | | |
| 10 | | | |

**While Swift works, keep your hands off the mouse and keyboard, even in another window.** Any touch pauses it and it
asks to carry on. Note each pause you didn't mean: whether that rule is right is one of the things to decide.

Swift asks before each look, and shows cards before it acts. That's part of the test: note where it's too much.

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

**Swift's own times for a request**, with no content: `ms` is from the start of the request, and `owner_ms` is how
much of it was you answering. First action = `ms` minus `owner_ms` on the first `action` line.

```powershell
Select-String "screen timing" "$env:LOCALAPPDATA\Swift\logs\swift.log" | Select-Object -Last 20
```

## Turning it off

Tray → **Quit Swift**, close that PowerShell window, then start Swift the way you always do. To remove the trial
completely, also delete the folder `swift-screen-trial` in your user folder.
