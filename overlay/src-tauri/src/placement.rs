//! Where the overlay goes on a monitor (PLAN.md §5, ADR-009). Pure, so it can be
//! tested for layouts this machine doesn't have.
//!
//! The window is a fixed, mostly transparent box; the cards draw at one of its
//! edges. It sits at one of six anchors on the cursor's monitor: the owner picks
//! one from the tray menu or by dragging a card (it snaps to the nearest), and
//! smart placement flips it to the opposite edge when its cards would cover the
//! text caret, i.e. what the owner is typing.

use serde::{Deserialize, Serialize};

/// Overlay size in CSS px.
pub const OVERLAY_W: f64 = 720.0;
pub const OVERLAY_H: f64 = 560.0;
/// Gap to the work area's edges, CSS px.
pub const MARGIN: f64 = 12.0;
/// Where cards actually paint inside the window, measured from the anchored edge (CSS px):
/// the card's max width plus the stage padding, and the tallest usual card.
pub const CARD_ZONE_W: f64 = 512.0;
pub const CARD_ZONE_H: f64 = 340.0;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Anchor {
    TopLeft,
    TopCenter,
    TopRight,
    BottomLeft,
    BottomCenter,
    BottomRight,
}

impl Default for Anchor {
    /// Bottom right (ADR-023, owner 2026-11-29): bottom centre covered subtitles and a player's controls.
    /// Only a fresh overlay.json gets it; an anchor the owner saved is kept.
    fn default() -> Self {
        Anchor::BottomRight
    }
}

impl Anchor {
    pub const ALL: [Anchor; 6] = [
        Anchor::TopLeft,
        Anchor::TopCenter,
        Anchor::TopRight,
        Anchor::BottomLeft,
        Anchor::BottomCenter,
        Anchor::BottomRight,
    ];

    pub fn is_top(self) -> bool {
        matches!(self, Anchor::TopLeft | Anchor::TopCenter | Anchor::TopRight)
    }

    /// -1 left, 0 centre, 1 right.
    pub fn column(self) -> i32 {
        match self {
            Anchor::TopLeft | Anchor::BottomLeft => -1,
            Anchor::TopCenter | Anchor::BottomCenter => 0,
            Anchor::TopRight | Anchor::BottomRight => 1,
        }
    }

    fn from_parts(top: bool, column: i32) -> Anchor {
        match (top, column) {
            (true, -1) => Anchor::TopLeft,
            (true, 0) => Anchor::TopCenter,
            (true, _) => Anchor::TopRight,
            (false, -1) => Anchor::BottomLeft,
            (false, 0) => Anchor::BottomCenter,
            (false, _) => Anchor::BottomRight,
        }
    }

    /// The same column on the other edge.
    pub fn flipped(self) -> Anchor {
        Anchor::from_parts(!self.is_top(), self.column())
    }

    /// Stable id, used in overlay.json, tray menu ids and the frontend's layout.
    pub fn id(self) -> &'static str {
        match self {
            Anchor::TopLeft => "top-left",
            Anchor::TopCenter => "top-center",
            Anchor::TopRight => "top-right",
            Anchor::BottomLeft => "bottom-left",
            Anchor::BottomCenter => "bottom-center",
            Anchor::BottomRight => "bottom-right",
        }
    }

    pub fn from_id(id: &str) -> Option<Anchor> {
        Anchor::ALL.into_iter().find(|a| a.id() == id)
    }

    pub fn label(self) -> &'static str {
        match self {
            Anchor::TopLeft => "Top left",
            Anchor::TopCenter => "Top centre",
            Anchor::TopRight => "Top right",
            Anchor::BottomLeft => "Bottom left",
            Anchor::BottomCenter => "Bottom centre",
            Anchor::BottomRight => "Bottom right",
        }
    }
}

/// A monitor's work area (excludes the taskbar), in physical pixels of the virtual desktop.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Area {
    pub x: i32,
    pub y: i32,
    pub w: u32,
    pub h: u32,
}

/// A rect in physical pixels: x, y, w, h.
pub type Rect = (i32, i32, i32, i32);

fn sane(scale: f64) -> f64 {
    if scale.is_finite() && scale > 0.0 {
        scale
    } else {
        1.0
    }
}

fn contains((x, y, w, h): Rect, (px, py): (i32, i32)) -> bool {
    px >= x && px < x + w && py >= y && py < y + h
}

/// The overlay's rect in physical pixels: at `anchor` in `area`, scaled by the
/// monitor's DPI factor, never larger than the work area and never outside it.
pub fn overlay_rect(area: Area, scale: f64, anchor: Anchor) -> Rect {
    let scale = sane(scale);
    let (aw, ah) = (area.w as i32, area.h as i32);
    let w = ((OVERLAY_W * scale).round() as i32).min(aw);
    let h = ((OVERLAY_H * scale).round() as i32).min(ah);
    let mx = ((MARGIN * scale).round() as i32).min(aw - w);
    let my = ((MARGIN * scale).round() as i32).min(ah - h);
    let x = match anchor.column() {
        -1 => area.x + mx,
        0 => area.x + (aw - w) / 2,
        _ => area.x + aw - w - mx,
    };
    let y = if anchor.is_top() { area.y + my } else { area.y + ah - h - my };
    (x, y, w, h)
}

/// The overlay's rect where the owner dropped it (`dropped`: its top-left corner as a fraction
/// of the work area), the same size as at an anchor and kept inside the work area.
pub fn dropped_rect(area: Area, scale: f64, anchor: Anchor, (fx, fy): (f64, f64)) -> Rect {
    let (_, _, w, h) = overlay_rect(area, scale, anchor);
    let x = area.x + (fx.clamp(0.0, 1.0) * area.w as f64).round() as i32;
    let y = area.y + (fy.clamp(0.0, 1.0) * area.h as f64).round() as i32;
    let x = x.clamp(area.x, area.x + (area.w as i32 - w).max(0));
    let y = y.clamp(area.y, area.y + (area.h as i32 - h).max(0));
    (x, y, w, h)
}

/// Where a window's top-left corner is, as a fraction of the work area (what `dropped` keeps).
pub fn to_fraction(area: Area, (x, y): (i32, i32)) -> (f64, f64) {
    (
        ((x - area.x) as f64 / area.w.max(1) as f64).clamp(0.0, 1.0),
        ((y - area.y) as f64 / area.h.max(1) as f64).clamp(0.0, 1.0),
    )
}

/// The part of the overlay where cards paint, in physical pixels: a band at the anchored edge.
pub fn card_zone(area: Area, scale: f64, anchor: Anchor) -> Rect {
    card_zone_in(overlay_rect(area, scale, anchor), scale, anchor)
}

/// The same for an overlay at `rect` (where the owner dropped it, say), drawing at `anchor`'s edge.
pub fn card_zone_in((x, y, w, h): Rect, scale: f64, anchor: Anchor) -> Rect {
    let scale = sane(scale);
    let zw = ((CARD_ZONE_W * scale).round() as i32).min(w);
    let zh = ((CARD_ZONE_H * scale).round() as i32).min(h);
    let zx = match anchor.column() {
        -1 => x,
        0 => x + (w - zw) / 2,
        _ => x + w - zw,
    };
    let zy = if anchor.is_top() { y } else { y + h - zh };
    (zx, zy, zw, zh)
}

/// Smart placement: `preferred`, unless its cards would cover one of `avoid` (the text
/// caret) and the opposite edge wouldn't. Never moves sideways: the owner chose the column.
pub fn choose_anchor(area: Area, scale: f64, preferred: Anchor, avoid: &[(i32, i32)]) -> Anchor {
    let covers = |a: Anchor| avoid.iter().any(|p| contains(card_zone(area, scale, a), *p));
    if covers(preferred) && !covers(preferred.flipped()) {
        preferred.flipped()
    } else {
        preferred
    }
}

#[cfg(test)]
fn overlaps((ax, ay, aw, ah): Rect, (bx, by, bw, bh): Rect) -> bool {
    ax < bx + bw && bx < ax + aw && ay < by + bh && by < ay + ah && aw > 0 && ah > 0 && bw > 0 && bh > 0
}

/// How much of `zone` the `covers` hide, in square pixels (overlaps between covers counted once each,
/// so at most the zone's area).
fn covered(zone: Rect, covers: &[Rect]) -> i64 {
    let (zx, zy, zw, zh) = zone;
    let hidden: i64 = covers
        .iter()
        .map(|&(cx, cy, cw, ch)| {
            let w = (zx + zw).min(cx + cw) - zx.max(cx);
            let h = (zy + zh).min(cy + ch) - zy.max(cy);
            if w > 0 && h > 0 { w as i64 * h as i64 } else { 0 }
        })
        .sum();
    hidden.min(zw.max(0) as i64 * zh.max(0) as i64)
}

fn centre((x, y, w, h): Rect) -> (f64, f64) {
    (x as f64 + w as f64 / 2.0, y as f64 + h as f64 / 2.0)
}

/// A10 (owner checks 203, 254, 320): a window in a higher z-order band than Swift's (Task Manager with
/// "Always on top" is in band 16; every ordinary app, Swift included, is in band 1) stays in front
/// of Swift whatever Swift does. When one of `covers` lies over where the cards paint at the
/// owner's spot (`home_zone`: their anchor's, or where they dropped it), this is the anchor whose card
/// zone is least covered, the nearest to home among equals: one none covers if there is one. Not one
/// wholly uncovered only: at 125% or 150% a Task Manager of its usual size over the orb reaches a
/// corner of every zone (check 320 failed so). `None` means stay home: nothing covers it, or no anchor
/// is less covered (a maximised Task Manager: nowhere better).
pub fn uncovered_anchor(area: Area, scale: f64, home_zone: Rect, covers: &[Rect]) -> Option<Anchor> {
    let at_home = covered(home_zone, covers);
    if at_home == 0 {
        return None;
    }
    let (hx, hy) = centre(home_zone);
    Anchor::ALL
        .into_iter()
        .map(|a| (a, card_zone(area, scale, a)))
        .map(|(a, zone)| (a, covered(zone, covers), zone))
        .filter(|(_, hidden, _)| *hidden < at_home)
        .map(|(a, hidden, zone)| {
            let (x, y) = centre(zone);
            (a, hidden, (x - hx).powi(2) + (y - hy).powi(2))
        })
        .min_by(|l, r| l.1.cmp(&r.1).then(l.2.total_cmp(&r.2))) // first in `ALL` on a tie
        .map(|(a, _, _)| a)
}

/// Where the overlay goes given the windows Swift can't come in front of (A10): its home (the
/// owner's anchor `home` at `home_rect`, which is where they dropped it if they did) unless one of
/// `covers` lies over the cards there; then the nearest uncovered anchor. Always judged from home,
/// so once nothing covers it Swift is back where the owner put it. The bool: moved off home.
pub fn settle(area: Area, scale: f64, home: Anchor, home_rect: Rect, covers: &[Rect]) -> (Anchor, Rect, bool) {
    match uncovered_anchor(area, scale, card_zone_in(home_rect, scale, home), covers) {
        Some(anchor) => (anchor, overlay_rect(area, scale, anchor), true),
        None => (home, home_rect, false),
    }
}

/// Whether a window at `window` is full screen on `monitor` (ADR-023 stage 1, spike finding 2): it covers
/// the whole monitor, unless it is maximised with a title bar. With an auto-hidden taskbar a maximised
/// Word covers the monitor too, and keeps its caption; Chromium's full screen drops the caption but stays
/// maximised (`IsZoomed`), so "not maximised" alone missed every full-screen film (owner run, 2026-11-29).
pub fn is_fullscreen((wx, wy, ww, wh): Rect, (mx, my, mw, mh): Rect, zoomed: bool, caption: bool) -> bool {
    let covers = wx <= mx && wy <= my && wx + ww >= mx + mw && wy + wh >= my + mh;
    covers && !(zoomed && caption)
}

/// Where cards never go over a full-screen window on `monitor` (ADR-023 §8.2): its middle third, where
/// the picture is, and its bottom 20 %, where subtitles and the player's controls are. Passed to `settle`
/// like windows Swift can't come in front of, so the cards go to the least covered anchor (a top corner).
pub fn keep_out((x, y, w, h): Rect) -> [Rect; 2] {
    let bottom = h / 5;
    [(x + w / 3, y, w - 2 * (w / 3), h), (x, y + h - bottom, w, bottom)]
}

/// Another monitor to show cards on while `fullscreen` (a monitor's rect) holds a full-screen window: the
/// first of `monitors` that isn't it. None with one monitor: then the cards stay, out of `keep_out`.
pub fn other_monitor(monitors: &[Rect], fullscreen: Rect) -> Option<usize> {
    monitors.iter().position(|&m| m != fullscreen)
}

/// Where a dragged card snaps: the anchor for the part of the work area it was dropped in
/// (thirds across, halves down).
pub fn nearest_anchor(area: Area, point: (i32, i32)) -> Anchor {
    let rx = (point.0 - area.x) as f64 / area.w.max(1) as f64;
    let ry = (point.1 - area.y) as f64 / area.h.max(1) as f64;
    let column = if rx < 1.0 / 3.0 {
        -1
    } else if rx < 2.0 / 3.0 {
        0
    } else {
        1
    };
    Anchor::from_parts(ry < 0.5, column)
}

#[cfg(test)]
mod tests {
    use super::*;

    const FHD: Area = Area { x: 0, y: 0, w: 1920, h: 1040 }; // 1080p minus a 40 px taskbar
    const BC: Anchor = Anchor::BottomCenter;

    #[test]
    fn primary_monitor_at_100_percent() {
        assert_eq!(overlay_rect(FHD, 1.0, BC), (600, 468, 720, 560));
    }

    #[test]
    fn scales_with_dpi_and_stays_bottom_centred() {
        // 150%: the development laptop (1920x1080 work area at 1.5x).
        let laptop = Area { x: 0, y: 0, w: 1920, h: 1080 };
        assert_eq!(overlay_rect(laptop, 1.5, BC), (420, 222, 1080, 840));
        // 200% on a 4K monitor.
        let uhd = Area { x: 0, y: 0, w: 3840, h: 2100 };
        let (x, y, w, h) = overlay_rect(uhd, 2.0, BC);
        assert_eq!((w, h), (1440, 1120));
        assert_eq!(x + w / 2, 3840 / 2);
        assert_eq!(y + h + 24, 2100);
    }

    #[test]
    fn secondary_monitors_left_above_and_right_of_primary() {
        // A monitor to the left of the primary has negative x; one above has negative y.
        let left = Area { x: -2560, y: -200, w: 2560, h: 1400 };
        for anchor in Anchor::ALL {
            let (x, y, w, h) = overlay_rect(left, 1.25, anchor);
            assert!(x >= left.x && x + w <= left.x + left.w as i32, "{anchor:?}");
            assert!(y >= left.y && y + h <= left.y + left.h as i32, "{anchor:?}");
        }
        assert_eq!(overlay_rect(Area { x: 1920, ..FHD }, 1.0, BC), (2520, 468, 720, 560));
    }

    #[test]
    fn never_larger_than_a_small_work_area() {
        let small = Area { x: 100, y: 50, w: 800, h: 600 };
        for anchor in Anchor::ALL {
            let (x, y, w, h) = overlay_rect(small, 1.5, anchor);
            assert_eq!((w, h), (800, 600));
            assert_eq!((x, y), (100, 50));
        }
    }

    #[test]
    fn bad_scale_falls_back_to_one() {
        assert_eq!(overlay_rect(FHD, 0.0, BC), overlay_rect(FHD, 1.0, BC));
        assert_eq!(overlay_rect(FHD, f64::NAN, BC), overlay_rect(FHD, 1.0, BC));
    }

    #[test]
    fn corners_keep_a_margin() {
        assert_eq!(overlay_rect(FHD, 1.0, Anchor::TopLeft), (12, 12, 720, 560));
        assert_eq!(overlay_rect(FHD, 1.0, Anchor::TopRight), (1920 - 720 - 12, 12, 720, 560));
        assert_eq!(overlay_rect(FHD, 1.0, Anchor::BottomRight), (1920 - 720 - 12, 468, 720, 560));
    }

    #[test]
    fn card_zone_sits_at_the_anchored_edge() {
        // Bottom centre: a 512 x 340 band at the bottom middle of the window.
        assert_eq!(card_zone(FHD, 1.0, BC), (600 + 104, 468 + 220, 512, 340));
        assert_eq!(card_zone(FHD, 1.0, Anchor::TopLeft), (12, 12, 512, 340));
        assert_eq!(card_zone(FHD, 1.0, Anchor::TopRight), (1920 - 12 - 512, 12, 512, 340));
    }

    #[test]
    fn smart_placement_flips_away_from_the_caret() {
        let caret_low = (960, 1000); // typing near the bottom of the screen
        assert_eq!(choose_anchor(FHD, 1.0, BC, &[caret_low]), Anchor::TopCenter);
        // Caret elsewhere, or no caret: stay where the owner put it.
        assert_eq!(choose_anchor(FHD, 1.0, BC, &[(960, 300)]), BC);
        assert_eq!(choose_anchor(FHD, 1.0, BC, &[]), BC);
        // Caret beside the card zone (bottom left) doesn't flip a bottom-centre overlay.
        assert_eq!(choose_anchor(FHD, 1.0, BC, &[(100, 1000)]), BC);
        // Top right -> bottom right when typing in the top right corner.
        assert_eq!(choose_anchor(FHD, 1.0, Anchor::TopRight, &[(1800, 40)]), Anchor::BottomRight);
    }

    #[test]
    fn smart_placement_stays_when_both_edges_are_covered() {
        // A tiny work area where the zones overlap: nowhere better to go.
        let tiny = Area { x: 0, y: 0, w: 600, h: 400 };
        assert_eq!(choose_anchor(tiny, 1.0, BC, &[(300, 200)]), BC);
    }

    #[test]
    fn a_dropped_overlay_stays_where_it_was_dropped() {
        let (x, y, w, h) = overlay_rect(FHD, 1.0, Anchor::TopCenter);
        let dropped = to_fraction(FHD, (x + 300, y + 200));
        let r = dropped_rect(FHD, 1.0, Anchor::TopCenter, dropped);
        assert_eq!(r, (x + 300, y + 200, w, h));
        // Never off the work area, whatever was remembered.
        let (rx, ry, _, _) = dropped_rect(FHD, 1.0, Anchor::TopCenter, (1.0, 1.0));
        assert!(rx + w <= FHD.x + FHD.w as i32 && ry + h <= FHD.y + FHD.h as i32);
    }

    #[test]
    fn drops_snap_to_the_nearest_anchor() {
        assert_eq!(nearest_anchor(FHD, (100, 100)), Anchor::TopLeft);
        assert_eq!(nearest_anchor(FHD, (960, 100)), Anchor::TopCenter);
        assert_eq!(nearest_anchor(FHD, (1900, 1000)), Anchor::BottomRight);
        assert_eq!(nearest_anchor(FHD, (700, 900)), Anchor::BottomCenter);
        // Secondary monitor with a negative origin.
        let left = Area { x: -2560, y: -200, w: 2560, h: 1400 };
        assert_eq!(nearest_anchor(left, (-2500, -150)), Anchor::TopLeft);
    }

    /// Task Manager's default size, about 830 x 620 at 100%, wherever the owner left it.
    fn task_manager_at(x: i32, y: i32) -> Rect {
        (x, y, 830, 620)
    }

    #[test]
    fn a_window_swift_cannot_come_in_front_of_moves_the_cards_to_the_nearest_uncovered_anchor() {
        // Check 254: Task Manager over the orb at bottom centre.
        let over_orb = task_manager_at(560, 400);
        let home = card_zone(FHD, 1.0, BC);
        let moved = uncovered_anchor(FHD, 1.0, home, &[over_orb]).expect("the cards must move");
        assert!(!overlaps(card_zone(FHD, 1.0, moved), over_orb), "{moved:?} is still covered");
        assert_eq!(moved, Anchor::TopCenter, "the nearest uncovered anchor to bottom centre");
        // Task Manager in the bottom-right corner, over a bottom-right Swift: top right is nearer
        // than bottom left, and free.
        let corner = task_manager_at(1920 - 830, 1040 - 620);
        let home = card_zone(FHD, 1.0, Anchor::BottomRight);
        assert_eq!(uncovered_anchor(FHD, 1.0, home, &[corner]), Some(Anchor::TopRight));
    }

    #[test]
    fn the_owners_anchor_is_kept_when_nothing_covers_it() {
        let home = card_zone(FHD, 1.0, BC);
        assert_eq!(uncovered_anchor(FHD, 1.0, home, &[]), None);
        // Task Manager elsewhere on the screen: Swift stays (and returns) home.
        assert_eq!(uncovered_anchor(FHD, 1.0, home, &[task_manager_at(0, 0)]), None);
        // Touching the card zone's edge isn't covering it.
        let (zx, zy, _, _) = home;
        assert_eq!(uncovered_anchor(FHD, 1.0, home, &[(zx - 100, zy - 100, 100, 100)]), None);
    }

    /// Check 320 failed (owner's run of 2026-11-14 15:00, the other PC): with Windows scaling at 125% or
    /// 150%, a Task Manager of its usual size over the orb overlaps a corner of every anchor's card zone,
    /// so no anchor was wholly uncovered and the cards stayed behind it. They go where least is covered.
    #[test]
    fn at_125_and_150_percent_the_cards_move_where_task_manager_covers_least() {
        for (scale, at_most) in [(1.25, 0.2), (1.5, 0.55)] {
            let area = Area { x: 0, y: 0, w: 1920, h: 1032 };
            let (w, h) = ((830.0 * scale) as i32, (620.0 * scale) as i32);
            let over_orb = (960 - w / 2, 1032 - h, w, h);
            let home_rect = overlay_rect(area, scale, BC);
            let (anchor, rect, moved) = settle(area, scale, BC, home_rect, &[over_orb]);
            assert!(moved, "at {scale}: the cards stayed behind Task Manager");
            assert_eq!(rect, overlay_rect(area, scale, anchor));
            // The least covered: 14% of the card zone at 125%, 49% at 150% (top left; a large card's
            // far corner can still be under it there, and a small card at the screen's corner isn't).
            let hidden = |a: Anchor| covered(card_zone(area, scale, a), &[over_orb]);
            assert!(Anchor::ALL.into_iter().all(|a| hidden(anchor) <= hidden(a)), "at {scale}: {anchor:?} isn't the least covered");
            assert!((hidden(anchor) as f64) < at_most * hidden(BC) as f64, "at {scale}: hardly better than home");
        }
    }

    /// A hotkey places the overlay from the owner's anchor again (`lib.rs`, `Place::Smart` while
    /// uncovered): judged from there, it gets the same uncovered anchor as long as the cover stays,
    /// never home under it (orchestrator's follow-up, 2026-11-14: not reproduced; this pins it).
    #[test]
    fn a_hotkey_while_still_covered_keeps_the_uncovered_anchor() {
        let over_orb = task_manager_at(560, 400);
        let home_rect = overlay_rect(FHD, 1.0, BC);
        let raised = settle(FHD, 1.0, BC, home_rect, &[over_orb]);
        assert!(raised.2 && raised.0 != BC);
        assert_eq!(settle(FHD, 1.0, BC, home_rect, &[over_orb]), raised, "the hotkey moved it");
        assert_eq!(settle(FHD, 1.0, BC, home_rect, &[]), (BC, home_rect, false));
    }

    #[test]
    fn nowhere_uncovered_stays_home() {
        // A maximised Task Manager covers every anchor: moving wouldn't help.
        let home = card_zone(FHD, 1.0, BC);
        assert_eq!(uncovered_anchor(FHD, 1.0, home, &[(0, 0, 1920, 1040)]), None);
    }

    #[test]
    fn a_dropped_overlay_is_judged_where_it_was_dropped() {
        // The owner dropped it in the middle; a window over it reaches up into top centre's zone
        // too, so the nearest uncovered anchor is bottom centre's.
        let dropped = (700, 300, 512, 340);
        let over = (650, 250, 300, 200);
        assert_eq!(uncovered_anchor(FHD, 1.0, dropped, &[over]), Some(Anchor::BottomCenter));
        // Not covered where it was dropped, though bottom centre's zone would be: it stays.
        let low = (700, 800, 300, 200);
        assert_eq!(uncovered_anchor(FHD, 1.0, dropped, &[low]), None);
    }

    #[test]
    fn swift_goes_back_to_the_owners_spot_once_nothing_covers_it() {
        // The owner dropped the overlay low in the middle; Task Manager then came over it.
        let home_rect = dropped_rect(FHD, 1.0, BC, (0.3, 0.45));
        let over = task_manager_at(500, 400);
        let (anchor, rect, moved) = settle(FHD, 1.0, BC, home_rect, &[over]);
        assert!(moved);
        assert_eq!(rect, overlay_rect(FHD, 1.0, anchor));
        assert!(!overlaps(card_zone(FHD, 1.0, anchor), over));
        // Task Manager closed, or moved away: back to exactly where the owner dropped it.
        assert_eq!(settle(FHD, 1.0, BC, home_rect, &[]), (BC, home_rect, false));
        assert_eq!(settle(FHD, 1.0, BC, home_rect, &[task_manager_at(1090, 0)]), (BC, home_rect, false));
    }

    const MON: Rect = (0, 0, 1920, 1080);

    #[test]
    fn the_default_home_is_bottom_right() {
        assert_eq!(Anchor::default(), Anchor::BottomRight);
    }

    #[test]
    fn full_screen_is_covering_the_monitor_unless_maximised_with_a_title_bar() {
        // Chromium's F11 or a player's button: covers the monitor, keeps WS_MAXIMIZE, drops the caption.
        assert!(is_fullscreen(MON, MON, true, false));
        // A game or a borderless player that isn't maximised.
        assert!(is_fullscreen((-8, -8, 1936, 1096), MON, false, false));
        // Maximised Word with an auto-hidden taskbar: covers the monitor, but it's an ordinary window.
        assert!(!is_fullscreen((-11, -11, 1942, 1102), MON, true, true));
        // Snapped to half the screen, or on another monitor.
        assert!(!is_fullscreen((0, 0, 960, 1080), MON, false, true));
        assert!(!is_fullscreen((1920, 0, 1920, 1080), MON, false, false));
    }

    #[test]
    fn over_a_full_screen_window_the_cards_go_to_a_top_corner_clear_of_the_picture_and_subtitles() {
        let area = Area { x: 0, y: 0, w: 1920, h: 1080 }; // auto-hidden taskbar: work area = monitor
        for scale in [1.0, 1.25, 1.5] {
            for home in Anchor::ALL {
                let (anchor, _, moved) = settle(area, scale, home, overlay_rect(area, scale, home), &keep_out(MON));
                let zone = card_zone(area, scale, anchor);
                let [picture, subtitles] = keep_out(MON);
                assert!(!overlaps(zone, subtitles), "{home:?} at {scale}: {anchor:?} is over the subtitles");
                // shortcut: at 125 % and 150 % a top-corner card is wider than a third of a 1920 px screen, so
                // its inner edge reaches 15-128 px into the picture; the narrow card for this case is stage 3.
                let area_of = |(_, _, w, h): Rect| w as i64 * h as i64;
                assert!(covered(zone, &[picture]) * 5 < area_of(zone), "{home:?} at {scale}: {anchor:?} covers the picture");
                assert_eq!(covered(zone, &[picture]) == 0, scale == 1.0, "{home:?} at {scale}");
                assert!(anchor.column() != 0 && anchor.is_top(), "{home:?} at {scale}: {anchor:?}");
                // A top corner is already clear: it stays where the owner put it.
                assert_eq!(moved, !(home.is_top() && home.column() != 0), "{home:?} at {scale}");
            }
        }
        // The new default home goes straight up, not across the screen.
        let (anchor, _, _) = settle(area, 1.0, Anchor::BottomRight, overlay_rect(area, 1.0, Anchor::BottomRight), &keep_out(MON));
        assert_eq!(anchor, Anchor::TopRight);
    }

    #[test]
    fn with_a_second_monitor_the_cards_go_there() {
        let left = (-1920, 0, 1920, 1080);
        assert_eq!(other_monitor(&[MON, left], MON), Some(1));
        assert_eq!(other_monitor(&[MON, left], left), Some(0));
        assert_eq!(other_monitor(&[MON], MON), None);
    }

    #[test]
    fn anchor_ids_round_trip() {
        for anchor in Anchor::ALL {
            assert_eq!(Anchor::from_id(anchor.id()), Some(anchor));
            assert_eq!(anchor.flipped().flipped(), anchor);
            assert_ne!(anchor.flipped().is_top(), anchor.is_top());
        }
        assert_eq!(Anchor::from_id("middle"), None);
    }
}
