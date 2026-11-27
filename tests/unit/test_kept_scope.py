"""A worker can't read the kept answers, nor what a bad write left beside them (ADR-022, finding 11)."""

import inspect

import pytest

from swift.backend import __main__ as backend
from swift.backend.__main__ import _swift_s_own
from swift.executors.read_scope import ReadScope
from swift.settings import Settings


@pytest.mark.parametrize("name", ["answers.json", "answers.json.bad", "answers.json.tmp"])
def test_a_worker_never_reads_them_even_when_the_log_was_moved_into_a_read_folder(name):
    settings = Settings.model_validate({"logging": {"interactions": r"D:\docs\sw\interactions.jsonl"}})
    scope = ReadScope([r"D:\docs"], _swift_s_own(settings))
    assert scope.verdict(r"D:\docs\sw\notes.txt") == "read" and scope.verdict(rf"D:\docs\sw\{name}") == "never"


def test_the_backend_loads_them_before_it_takes_a_message():
    """Start-up wiring (``_serve`` runs no test: it opens the microphone), so read from its source: the file beside the
    interaction log, with the owner's days, attached before the overlay can send anything."""
    source = inspect.getsource(backend._serve)
    made = 'KeptAnswers(Path(settings.logging.interactions).parent / "answers.json", settings.answers.keep_days)'
    assert source.index(made) < source.index("recent.attach(session, answers, Run)") < source.index("server.set_handler(session.handle)")
