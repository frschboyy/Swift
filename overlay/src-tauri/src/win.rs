//! Win32 details Tauri doesn't expose (PLAN.md §5).
//!
//! - `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`: never foreground, no taskbar or Alt+Tab entry.
//! - Click-through: `WS_EX_LAYERED | WS_EX_TRANSPARENT` (the same bits tao uses for
//!   `set_ignore_cursor_events`), toggled here directly and synchronously.
//! - Every extended-style change is corrected in `WM_STYLECHANGING`: tao rewrites the whole
//!   extended style from its own flags (adding `WS_EX_APPWINDOW`, dropping ours) whenever it
//!   applies any window flag, so re-applying afterwards would race with it.
//! - `WM_MOUSEACTIVATE -> MA_NOACTIVATE`: clicking a card button must not activate us,
//!   even though WebView2 hosts its own child windows.
//! - `WDA_EXCLUDEFROMCAPTURE`: invisible to screen capture (Windows 10 2004+).
//! - Placement with `SWP_NOACTIVATE`, so moving between monitors never takes focus.
//! - Smart placement reads the foreground thread's text caret (`GetGUIThreadInfo`);
//!   apps that draw their own caret (most browsers) report none, and nothing moves.
//! - Copy goes through the Win32 clipboard: the overlay never has focus, which the
//!   web Clipboard API requires.
//!
//! - Pane windows (ADR-015) get the same styles but are never click-through: each is sized to
//!   its content, so all of it is the pane. The subclass's data says which kind a window is.
//! - The text box (ADR-015 §10) is the one window that may be activated: it needs the keyboard.
//!   It keeps the other styles (on top, no taskbar entry, capture-excluded).
//!
//! Handles are passed around as `isize` because `HWND` is a raw pointer and not `Send`.

use std::sync::atomic::{AtomicBool, Ordering};

use windows_sys::Win32::Foundation::{GlobalFree, HWND, LPARAM, LRESULT, POINT, RECT, WPARAM};
use windows_sys::Win32::Graphics::Gdi::{ClientToScreen, GetMonitorInfoW, MonitorFromWindow, MONITORINFO, MONITOR_DEFAULTTONEAREST};
use windows_sys::Win32::System::DataExchange::{CloseClipboard, EmptyClipboard, OpenClipboard, SetClipboardData};
use windows_sys::Win32::System::Memory::{GlobalAlloc, GlobalLock, GlobalUnlock, GMEM_MOVEABLE};
use windows_sys::Win32::UI::Input::KeyboardAndMouse::{GetAsyncKeyState, VK_LBUTTON};
use windows_sys::Win32::UI::Shell::{DefSubclassProc, SHQueryUserNotificationState, SetWindowSubclass, QUNS_APP, QUNS_RUNNING_D3D_FULL_SCREEN};
use windows_sys::Win32::UI::WindowsAndMessaging::{
    GetClassNameW, GetCursorPos, GetForegroundWindow, GetGUIThreadInfo, GetWindowLongPtrW, GetWindowRect, IsZoomed, SetWindowDisplayAffinity, SetWindowLongPtrW,
    SetWindowPos, ShowWindow, GUITHREADINFO, GWL_EXSTYLE, GWL_STYLE, HWND_TOPMOST, MA_NOACTIVATE, STYLESTRUCT,
    SWP_NOACTIVATE, SWP_NOMOVE, SWP_NOSIZE, SWP_NOZORDER, SWP_SHOWWINDOW, SW_SHOWNOACTIVATE,
    WDA_EXCLUDEFROMCAPTURE, WM_MOUSEACTIVATE, WM_STYLECHANGING, WS_EX_APPWINDOW, WS_EX_LAYERED,
    WS_CAPTION, WS_EX_NOACTIVATE, WS_EX_TOOLWINDOW, WS_EX_TOPMOST, WS_EX_TRANSPARENT,
};

const SUBCLASS_ID: usize = 0x5357_4654; // "SWFT"
/// Subclass data: the main window follows `CLICK_THROUGH`; a pane is never click-through.
const MAIN: usize = 1;
const PANE: usize = 0;
/// The text box: like a pane, but it takes focus.
const TYPING: usize = 2;

/// Desired click-through state; `WM_STYLECHANGING` enforces it.
static CLICK_THROUGH: AtomicBool = AtomicBool::new(true);

fn hwnd(raw: isize) -> HWND {
    raw as HWND
}

/// The extended style Swift requires, given whatever someone else tried to set.
fn enforce(ex: u32, kind: usize) -> u32 {
    let mut ex = (ex | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST) & !WS_EX_APPWINDOW;
    if kind == TYPING {
        ex &= !WS_EX_NOACTIVATE;
    }
    if kind == MAIN && CLICK_THROUGH.load(Ordering::SeqCst) {
        ex |= WS_EX_LAYERED | WS_EX_TRANSPARENT;
    } else {
        ex &= !(WS_EX_LAYERED | WS_EX_TRANSPARENT);
    }
    ex
}

/// Re-apply the required extended style (the subclass enforces it on the way in).
pub fn ensure_styles(raw: isize) {
    ensure(raw, MAIN);
}

fn ensure(raw: isize, kind: usize) {
    unsafe {
        let h = hwnd(raw);
        let ex = GetWindowLongPtrW(h, GWL_EXSTYLE);
        let want = enforce(ex as u32, kind) as isize;
        if want != ex {
            SetWindowLongPtrW(h, GWL_EXSTYLE, want);
        }
    }
}

/// Synchronous: the style has changed when this returns.
pub fn set_click_through(raw: isize, through: bool) {
    CLICK_THROUGH.store(through, Ordering::SeqCst);
    ensure_styles(raw);
}

pub fn ex_style(raw: isize) -> isize {
    unsafe { GetWindowLongPtrW(hwnd(raw), GWL_EXSTYLE) }
}

pub fn is_click_through(raw: isize) -> bool {
    ex_style(raw) & WS_EX_TRANSPARENT as isize != 0
}

unsafe extern "system" fn overlay_proc(
    h: HWND,
    msg: u32,
    wparam: WPARAM,
    lparam: LPARAM,
    _id: usize,
    kind: usize,
) -> LRESULT {
    match msg {
        WM_MOUSEACTIVATE if kind != TYPING => return MA_NOACTIVATE as LRESULT,
        WM_STYLECHANGING if wparam as i32 == GWL_EXSTYLE => {
            let change = lparam as *mut STYLESTRUCT;
            (*change).styleNew = enforce((*change).styleNew, kind);
        }
        _ => {}
    }
    DefSubclassProc(h, msg, wparam, lparam)
}

/// One-time setup. Returns false if capture exclusion failed (e.g. Windows older than 2004).
pub fn init_overlay(raw: isize) -> bool {
    init(raw, MAIN)
}

/// The same for a pane window (ADR-015): no focus, on top, capture-excluded, never click-through.
pub fn init_pane(raw: isize) -> bool {
    init(raw, PANE)
}

/// The text box: on top and capture-excluded (what's typed is private), but it takes the keyboard.
pub fn init_typing(raw: isize) -> bool {
    init(raw, TYPING)
}

/// After a pane was dragged: make sure it's shown and on top where it was dropped, as the main
/// window is after its drag (check 19, 2026-10-27: a dragged pane vanished on release).
pub fn reshow(raw: isize) {
    unsafe {
        let handle = hwnd(raw);
        SetWindowPos(handle, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW);
        ShowWindow(handle, SW_SHOWNOACTIVATE);
    }
}

fn init(raw: isize, kind: usize) -> bool {
    unsafe {
        let h = hwnd(raw);
        SetWindowSubclass(h, Some(overlay_proc), SUBCLASS_ID, kind);
        ensure(raw, kind);
        // Debug builds only: SWIFT_DEV_ALLOW_CAPTURE=1 leaves the overlay capturable so its
        // rendering can be checked with screenshots. Release builds always exclude it.
        if cfg!(debug_assertions) && std::env::var_os("SWIFT_DEV_ALLOW_CAPTURE").is_some() {
            eprintln!("[overlay] SWIFT_DEV_ALLOW_CAPTURE: capture exclusion OFF (debug build)");
            return true;
        }
        SetWindowDisplayAffinity(h, WDA_EXCLUDEFROMCAPTURE) != 0
    }
}

/// Move/resize in physical pixels, topmost, without activating, and make sure it's shown.
pub fn place(raw: isize, x: i32, y: i32, w: i32, h: i32) {
    unsafe {
        let handle = hwnd(raw);
        SetWindowPos(handle, HWND_TOPMOST, x, y, w, h, SWP_NOACTIVATE | SWP_SHOWWINDOW);
        ShowWindow(handle, SW_SHOWNOACTIVATE);
    }
}

/// Resize in physical pixels, keeping the position and z-order, without activating.
pub fn set_size(raw: isize, w: i32, h: i32) {
    unsafe {
        SetWindowPos(hwnd(raw), std::ptr::null_mut(), 0, 0, w, h, SWP_NOACTIVATE | SWP_NOMOVE | SWP_NOZORDER);
    }
}

/// Where a window is: x, y, w, h in physical pixels.
pub fn window_rect(raw: isize) -> Option<(i32, i32, i32, i32)> {
    let mut r = RECT { left: 0, top: 0, right: 0, bottom: 0 };
    let ok = unsafe { GetWindowRect(hwnd(raw), &mut r) };
    (ok != 0).then_some((r.left, r.top, r.right - r.left, r.bottom - r.top))
}

pub fn cursor_pos() -> Option<(i32, i32)> {
    let mut p = POINT { x: 0, y: 0 };
    let ok = unsafe { GetCursorPos(&mut p) };
    (ok != 0).then_some((p.x, p.y))
}

/// Move without resizing, activating or changing the z-order (dragging a card).
pub fn move_to(raw: isize, x: i32, y: i32) {
    unsafe {
        SetWindowPos(hwnd(raw), std::ptr::null_mut(), x, y, 0, 0, SWP_NOACTIVATE | SWP_NOSIZE | SWP_NOZORDER);
    }
}

/// Whether the front window covers its whole monitor (a game, a video, a presentation).
pub fn foreground_fullscreen() -> bool {
    fullscreen_monitor().is_some()
}

/// The monitor (x, y, w, h, physical px) whose front window is full screen, if any (ADR-023 stage 1).
/// Full screen: `placement::is_fullscreen` on the window's rect, or Windows saying a D3D game or a Store
/// app runs full screen (`SHQueryUserNotificationState` 3 or 7). The Store app's own window can measure as
/// a strip (Sudoku's ad banner, spike run of 2026-11-30), so its state stands for the rect. BUSY (2) alone
/// doesn't count: it blinked while the owner typed (2026-11-29). The desktop (Progman, WorkerW) never
/// counts. Read-only: nothing is activated, and no title or content is read.
pub fn fullscreen_monitor() -> Option<(i32, i32, i32, i32)> {
    unsafe {
        let fg = GetForegroundWindow();
        if fg.is_null() {
            return None;
        }
        let mut class = [0u16; 32];
        let n = GetClassNameW(fg, class.as_mut_ptr(), class.len() as i32) as usize;
        let name = String::from_utf16_lossy(&class[..n.min(class.len())]);
        if name == "Progman" || name == "WorkerW" {
            return None;
        }
        let mut r = RECT { left: 0, top: 0, right: 0, bottom: 0 };
        let mut info: MONITORINFO = std::mem::zeroed();
        info.cbSize = std::mem::size_of::<MONITORINFO>() as u32;
        if GetWindowRect(fg, &mut r) == 0 || GetMonitorInfoW(MonitorFromWindow(fg, MONITOR_DEFAULTTONEAREST), &mut info) == 0 {
            return None;
        }
        let m = info.rcMonitor;
        let monitor = (m.left, m.top, m.right - m.left, m.bottom - m.top);
        let mut state = 0;
        let told = SHQueryUserNotificationState(&mut state) >= 0 && (state == QUNS_RUNNING_D3D_FULL_SCREEN || state == QUNS_APP);
        let style = GetWindowLongPtrW(fg, GWL_STYLE) as u32;
        let window = (r.left, r.top, r.right - r.left, r.bottom - r.top);
        (told || crate::placement::is_fullscreen(window, monitor, IsZoomed(fg) != 0, style & WS_CAPTION == WS_CAPTION)).then_some(monitor)
    }
}

/// Whether the (logical) left mouse button is held right now.
pub fn left_button_down() -> bool {
    unsafe { GetAsyncKeyState(VK_LBUTTON as i32) as u16 & 0x8000 != 0 }
}

/// The foreground app's text caret in screen pixels, if it has a system caret.
pub fn caret_pos() -> Option<(i32, i32)> {
    unsafe {
        let mut info: GUITHREADINFO = std::mem::zeroed();
        info.cbSize = std::mem::size_of::<GUITHREADINFO>() as u32;
        if GetGUIThreadInfo(0, &mut info) == 0 || info.hwndCaret.is_null() {
            return None;
        }
        let r = info.rcCaret;
        let mut p = POINT { x: r.left, y: r.bottom };
        (ClientToScreen(info.hwndCaret, &mut p) != 0).then_some((p.x, p.y))
    }
}

const CF_UNICODETEXT: u32 = 13;

/// Put `text` on the clipboard. Doesn't need (or take) focus.
pub fn copy_text(text: &str) -> Result<(), String> {
    let wide: Vec<u16> = text.encode_utf16().chain(std::iter::once(0)).collect();
    let bytes = wide.len() * std::mem::size_of::<u16>();
    unsafe {
        if OpenClipboard(std::ptr::null_mut()) == 0 {
            return Err("the clipboard is busy".into());
        }
        let result = (|| {
            EmptyClipboard();
            let mem = GlobalAlloc(GMEM_MOVEABLE, bytes);
            if mem.is_null() {
                return Err("out of memory".to_string());
            }
            let dst = GlobalLock(mem) as *mut u16;
            if dst.is_null() {
                GlobalFree(mem);
                return Err("could not lock clipboard memory".to_string());
            }
            std::ptr::copy_nonoverlapping(wide.as_ptr(), dst, wide.len());
            GlobalUnlock(mem);
            // On success the clipboard owns the memory.
            if SetClipboardData(CF_UNICODETEXT, mem as _).is_null() {
                GlobalFree(mem);
                return Err("the clipboard refused the text".to_string());
            }
            Ok(())
        })();
        CloseClipboard();
        result
    }
}

/// B9: the docked watch as an app bar on the `left` or right edge (`rect`, physical px): Windows takes that strip
/// out of the work area, so other windows (and Swift's own orb) keep clear of it. Returns where Windows put it.
/// shortcut: no ABN_* notifications are handled (a full-screen app over the bar, another bar on the same edge);
/// the bar keeps its place until it closes or moves. Upgrade when the live loop shows one of those.
pub fn appbar_dock(raw: isize, left: bool, (x, y, w, h): (i32, i32, i32, i32)) -> (i32, i32, i32, i32) {
    use windows_sys::Win32::UI::Shell::{SHAppBarMessage, ABE_LEFT, ABE_RIGHT, ABM_NEW, ABM_QUERYPOS, ABM_SETPOS, APPBARDATA};
    unsafe {
        let mut data: APPBARDATA = std::mem::zeroed();
        data.cbSize = std::mem::size_of::<APPBARDATA>() as u32;
        data.hWnd = hwnd(raw);
        SHAppBarMessage(ABM_NEW, &mut data); // already one: FALSE, and it stays registered
        data.uEdge = if left { ABE_LEFT } else { ABE_RIGHT };
        data.rc = RECT { left: x, top: y, right: x + w, bottom: y + h };
        SHAppBarMessage(ABM_QUERYPOS, &mut data);
        // Windows may move the strip off another bar: keep the width from the edge it gave.
        if left {
            data.rc.right = data.rc.left + w;
        } else {
            data.rc.left = data.rc.right - w;
        }
        SHAppBarMessage(ABM_SETPOS, &mut data);
        (data.rc.left, data.rc.top, data.rc.right - data.rc.left, data.rc.bottom - data.rc.top)
    }
}

/// B9: the watch leaves the edge (or closes): Windows gives the strip back to the work area.
pub fn appbar_remove(raw: isize) {
    use windows_sys::Win32::UI::Shell::{SHAppBarMessage, ABM_REMOVE, APPBARDATA};
    unsafe {
        let mut data: APPBARDATA = std::mem::zeroed();
        data.cbSize = std::mem::size_of::<APPBARDATA>() as u32;
        data.hWnd = hwnd(raw);
        SHAppBarMessage(ABM_REMOVE, &mut data);
    }
}
