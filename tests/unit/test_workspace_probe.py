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
    r = R(idle_s=74, fullscreen=True, near_full=True, audio=True, presenting=probe.presenting(2, fg_fullscreen=True))
    assert classify(r) == (probe.IMMERSIVE, ["fullscreen"])


def test_busy_is_presenting_only_without_a_full_screen_window() -> None:
    assert probe.presenting(4, fg_fullscreen=True)
    assert probe.presenting(2, fg_fullscreen=False)
    assert not probe.presenting(2, fg_fullscreen=True)
    assert not probe.presenting(3, fg_fullscreen=False)  # D3D is Immersive, not Sharing
    assert not probe.presenting(5, fg_fullscreen=False)  # ACCEPTS_NOTIFICATIONS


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
