//! The overlay's own trace (OC492-03): `%LOCALAPPDATA%\Swift\logs\overlay.log`, beside swift.log, so the owner's
//! logs show what the pane windows did. Structure only (labels, ids, kinds, sizes, error classes), never content:
//! callers pass no subjects, bodies, addresses or names. Capped: past `CAP` bytes it moves to overlay.log.1.

use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::time::{SystemTime, UNIX_EPOCH};

const CAP: u64 = 1 << 20;
static LOCK: Mutex<()> = Mutex::new(());

fn path() -> Option<PathBuf> {
    std::env::var("LOCALAPPDATA").ok().map(|d| Path::new(&d).join("Swift").join("logs").join("overlay.log"))
}

/// `HH:MM:SS.mmm` UTC: enough to line up with swift.log; the file is small enough that the day is clear.
fn stamp(ms: u128) -> String {
    let s = ms / 1000;
    format!("{:02}:{:02}:{:02}.{:03}Z", (s / 3600) % 24, (s / 60) % 60, s % 60, ms % 1000)
}

/// One line, at most 200 characters, newlines removed.
fn clean(line: &str) -> String {
    line.chars().filter(|c| !c.is_control()).take(200).collect()
}

pub fn line(line: &str) {
    let line = clean(line);
    eprintln!("[overlay] {line}");
    let Some(path) = path() else { return };
    let _held = LOCK.lock();
    let _ = std::fs::create_dir_all(path.parent().unwrap());
    if std::fs::metadata(&path).is_ok_and(|m| m.len() > CAP) {
        let _ = std::fs::rename(&path, path.with_extension("log.1"));
    }
    let ms = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_millis()).unwrap_or(0);
    if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(&path) {
        let _ = writeln!(f, "{} {line}", stamp(ms));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn stamps_and_cleans() {
        assert_eq!(stamp(3_723_004), "01:02:03.004Z");
        assert_eq!(clean("a\nb\r\tc"), "abc");
        assert_eq!(clean(&"x".repeat(500)).len(), 200);
    }
}
