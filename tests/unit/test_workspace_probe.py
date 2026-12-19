"""The workspace-context spike (spikes/workspace/probe.py): the context rules of §5.1 from recorded readings."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("workspace_probe", ROOT / "spikes" / "workspace" / "probe.py")
assert _spec is not None and _spec.loader is not None
probe = importlib.util.module_from_spec(_spec)
sys.modules["workspace_probe"] = probe  # dataclasses look their module up
_spec.loader.exec_module(probe)
R, classify = probe.Reading, probe.classify


def test_recorded_on_this_pc_a_full_screen_chromium_app_is_immersive_not_sharing() -> None:
    # 2026-11-29 14:24:47: flags=fullscreen,near_full,audio idle=74s quns=2 (BUSY, explained by the full screen).
    r = R(idle_s=74, fullscreen=True, near_full=True, audio=True, busy=True, presenting=probe.presenting(2))
    assert classify(r) == (probe.IMMERSIVE, ["fullscreen"])


def test_owner_run_full_screen_films_read_immersive_not_sharing() -> None:
    # Owner run 14:41:34, 14:46:31, 14:54:48: flags=near_full,audio quns=2, idle 1-43 s. They read Sharing. They were
    # never `fullscreen` only because of the IsZoomed test, since fixed: the re-run's film read `fullscreen` (15:32:16).
    for idle in (1, 7, 43):
        r = R(idle_s=idle, fullscreen=True, near_full=True, audio=True, busy=True, presenting=probe.presenting(2))
        assert classify(r) == (probe.IMMERSIVE, ["fullscreen"])
    # As logged (no `fullscreen`), BUSY isn't trusted (CAMP2-04): only 20 s without input makes it Immersive.
    assert classify(R(idle_s=7, near_full=True, audio=True, busy=True)) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=43, near_full=True, audio=True, busy=True))[0] == probe.IMMERSIVE


def test_owner_run_a_busy_blink_while_typing_stays_working() -> None:
    # Owner run 14:38:42: flags=audio quns=2 idle=0s, one poll between quns=5 polls.
    r = R(idle_s=0, audio=True, busy=True, presenting=probe.presenting(2))
    assert classify(r) == (probe.WORKING, ["typing"])


def test_owner_run_maximised_film_word_and_desktop() -> None:
    # 14:39:26 maximised film (audio_match=tree), 14:41:00 typing in a maximised window, 14:53:26 Win+D; all quns=5.
    assert classify(R(idle_s=20, near_full=True, audio=True)) == (probe.IMMERSIVE,
                                                                  ["near_full", "audio", "no_input_20s"])
    assert classify(R(idle_s=0, near_full=True)) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=0, desktop=True)) == (probe.FREE, ["desktop"])


def test_only_presentation_mode_is_presenting() -> None:
    assert probe.presenting(4)
    assert not probe.presenting(2)  # BUSY: any full-screen app
    assert not probe.presenting(3)  # D3D: a game
    assert not probe.presenting(5)  # ACCEPTS_NOTIFICATIONS


def test_a_maximised_window_with_a_title_bar_is_not_full_screen() -> None:
    assert probe.fullscreen(covers_monitor=True, maximised=False, caption=False)  # a player's own full screen
    assert probe.fullscreen(covers_monitor=True, maximised=True, caption=False)  # Chromium F11 from maximised
    assert not probe.fullscreen(covers_monitor=True, maximised=True, caption=True)  # Word, auto-hidden taskbar
    assert not probe.fullscreen(covers_monitor=False, maximised=False, caption=False)


def test_owner_rerun_full_screen_store_game_reads_immersive_while_played() -> None:
    # Re-run 15:31:06: Sudoku (Store app) full screen, constant input. Logged flags=audio,busy, audio_match=pid,
    # quns=2, gap=0,976,0,0: the probe measured a 1920x104 strip, so as logged it read Working.
    as_logged = R(idle_s=0, audio=True, busy=probe.busy(2))
    assert classify(as_logged) == (probe.WORKING, ["typing"])
    # Measured on the app's largest window, it covers the monitor: full screen beats typing.
    assert classify(R(idle_s=0, fullscreen=True, audio=True, busy=True)) == (probe.IMMERSIVE, ["fullscreen"])
    # Near-full (a maximised game) with Windows' full-screen state no longer beats typing (CAMP2-04: BUSY and APP go
    # stale), with or without sound.
    assert classify(R(idle_s=0, near_full=True, busy=probe.busy(7))) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=0, near_full=True, audio=True, busy=probe.busy(2))) == (probe.WORKING, ["typing"])


def test_busy_and_app_mean_a_full_screen_app() -> None:
    assert probe.busy(2) and probe.busy(7)  # 15:30:50 read quns=7 (QUNS_APP) for the Store game
    assert not probe.busy(3) and not probe.busy(4) and not probe.busy(5)


def test_the_front_app_is_the_run_of_its_windows_from_the_top() -> None:
    strip, game, browser, other = 1, 2, 3, 4
    assert probe.leading_run([(strip, 50), (game, 50), (browser, 60), (other, 50)]) == [strip, game]
    assert probe.leading_run([(browser, 60), (strip, 50)]) == [browser]
    assert probe.leading_run([(strip, 50)]) == [strip]
    assert probe.leading_run([]) == []


def test_input_counts_only_on_the_foreground_monitor() -> None:
    assert probe.monitor_idle(0, foreground_here=True) == 0
    away = probe.monitor_idle(0, foreground_here=False)
    # Final run 04:19:45: typing on monitor 1; monitor 2's near-full window read Working with the global idle.
    assert classify(R(idle_s=0, near_full=True)) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=away, near_full=True)) == (probe.FREE, ["no_input_2m"])
    # A maximised film there, with sound, stays Immersive; a full-screen one does whatever the idle.
    assert classify(R(idle_s=away, near_full=True, audio=True)) == (probe.IMMERSIVE,
                                                                    ["near_full", "audio", "no_input_20s"])
    assert classify(R(idle_s=away, fullscreen=True)) == (probe.IMMERSIVE, ["fullscreen"])


def test_a_film_in_a_maximised_window_needs_sound_and_20_s_without_input() -> None:
    assert classify(R(idle_s=25, near_full=True, audio=True)) == (probe.IMMERSIVE,
                                                                  ["near_full", "audio", "no_input_20s"])
    assert classify(R(idle_s=10, near_full=True, audio=True)) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=30, near_full=True)) == (probe.WORKING, ["typing"])  # a silent document
    assert classify(R(idle_s=25, audio=True)) == (probe.WORKING, ["typing"])  # a small window with sound


def test_free_working_and_the_gap_between() -> None:
    assert classify(R(idle_s=5, desktop=True)) == (probe.FREE, ["desktop"])
    assert classify(R(idle_s=59)) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=90)) == (None, ["between"])
    assert classify(R(idle_s=120)) == (probe.FREE, ["no_input_2m"])


def test_sharing_wins_and_d3d_is_immersive() -> None:
    assert classify(R(idle_s=0, fullscreen=True, call=True)) == (probe.SHARING, ["call"])
    assert classify(R(idle_s=0, presenting=True, call=True)) == (probe.SHARING, ["call", "presenting"])
    assert classify(R(idle_s=0, d3d=True)) == (probe.IMMERSIVE, ["d3d"])


def test_a_context_takes_effect_after_5_s() -> None:
    h = probe.Hysteresis()
    assert not h.step(probe.WORKING, 0) and not h.step(probe.WORKING, 4)
    assert h.step(probe.WORKING, 5) and h.current == probe.WORKING
    assert not h.step(probe.FREE, 6) and not h.step(probe.IMMERSIVE, 10)  # flicker restarts the 5 s
    assert h.step(probe.IMMERSIVE, 15) and h.current == probe.IMMERSIVE


def test_immersive_ends_only_after_10_s_and_an_alt_tab_does_not_end_it() -> None:
    h = probe.Hysteresis(current=probe.IMMERSIVE)
    assert not h.step(probe.WORKING, 0) and not h.step(probe.WORKING, 2)
    assert not h.step(probe.IMMERSIVE, 4)  # back to the film: nothing happened
    for t in (6, 8, 10, 12, 14):
        assert not h.step(probe.WORKING, t)
    assert h.step(probe.WORKING, 16) and h.current == probe.WORKING


def test_the_gap_keeps_the_context() -> None:
    h = probe.Hysteresis(current=probe.WORKING)
    assert not h.step(None, 0) and not h.step(None, 60) and h.current == probe.WORKING


def test_audio_match_follows_the_process_tree() -> None:
    procs = {10: ("browser.exe", 1), 11: ("browser.exe", 10), 12: ("browser.exe", 11), 20: ("browser.exe", 1),
             30: ("player.exe", 1)}
    assert probe.audio_match(30, {30}, procs) == "pid"
    assert probe.audio_match(10, {11}, procs) == "tree"  # recorded here: the audio service, one level down
    assert probe.audio_match(10, {12}, procs) == "tree"
    assert probe.audio_match(20, {11}, procs) == "name"  # another window of the same browser: not counted
    assert probe.audio_match(30, {11}, procs) == "-"
    assert probe.audio_match(10, set(), procs) == "-"


def test_a_stale_busy_does_not_make_a_silent_window_immersive() -> None:
    # Owner, 2026-12-06 ~14:30 (checks 492/493): "Holding 1 while you watch" with nothing playing. WatchProbe read
    # idle 13 s, near_full (the Claude app, not maximised), busy (quns 2, no full-screen window), no sound, no d3d.
    # QUNS is PC-wide, so BUSY says nothing about this window; its own sound has to.
    assert classify(R(idle_s=13.3, near_full=True, busy=probe.busy(2))) == (probe.WORKING, ["typing"])
    # Re-read on the same PC while fixing it: the Claude app maximised with a title bar, quns 2, 108 s idle.
    assert classify(R(idle_s=108, near_full=True, busy=True)) == (None, ["between"])


def test_a_stale_busy_does_not_hold_a_chromium_window_with_an_open_stream_while_typed_in() -> None:
    # PR #8 review: BUSY stuck at 2, Chrome maximised with a paused or background tab (its audio service keeps a stream
    # open: audio_match=tree), the owner typing. Only 20 s without input makes a near-full window with sound Immersive.
    assert classify(R(idle_s=0, near_full=True, audio=True, busy=True)) == (probe.WORKING, ["typing"])
    assert classify(R(idle_s=20, near_full=True, audio=True, busy=True)) == (probe.IMMERSIVE,
                                                                             ["near_full", "audio", "no_input_20s"])
