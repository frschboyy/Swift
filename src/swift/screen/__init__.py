"""TRIAL (2026-12-19): Swift reads and works in a Windows app through cua-driver. Off unless
``desktop.screen_control_python`` names the separate environment's Python (docs/explorations/screen-control-trial.md).

``host.py`` runs in that environment, in its own process; ``driver.py`` talks to it and can kill it; ``hands.py``
notices a stop or the owner's hands; ``rules.py`` decides what each step needs; ``tools.py`` is what the agent calls.
"""
