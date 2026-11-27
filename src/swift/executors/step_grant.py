"""B2: which commands a step card may approve ahead (owner, 2026-11-13).

Swift decides, never the agent: a command is reversible only when it is one plain command, in printable
ASCII with no shell syntax, that fits one known shape below, option by option (PLAN-07: leading words alone let
``git remote -v remove origin``, ``--show-token`` or ``//host/share`` through). Everything else is irreversible
or ambiguous (a delete, a send, a payment, anything unknown), so a grant never covers it and it asks on
its own card. Deleting always asks (ADR-019) because no delete is on the list.

shortcut: a short allowlist, so most commands still ask; widen it only with the owner's say-so, one
command shape at a time, each with a test that its destructive forms stay out.

Not stopped, on purpose: an allowed ``git commit`` (or ``git add``) still runs the hooks and filters the
owner's own repository already has (husky and the like), in the run's own folder only: ``-C`` never counts, since
another folder's ``.git/config`` names code of its own (PLAN-10). The owner saw that exact command on the card.
What is stopped is a step installing new ones: ``git init --template`` would let a later commit in the
same step run code with no card.
"""

from __future__ import annotations

import re
import shlex

# A command is covered only when it fits one of these shapes exactly: the named options and plain operands only.
# Anything not named is refused, never "refused if known bad". Not here on purpose: anything that sends or publishes
# (git push, gh repo create), signs in, deletes or discards (rm, git rm/clean/checkout/reset), runs code, opens a
# browser (gh repo view --web), prints a token, or takes a path on another machine (UNC, "//", "\\").
# shortcut: gh auth status / gh repo view still ask GitHub with the owner's login (read only); the owner chose them
# in B2, so they stay until he says otherwise.
_SYNTAX = re.compile(r"""[;&|<>`$(){}\[\]!%^\\*?]""")  # chain, redirect, expand or hide another command
# Words split by spaces only, each plain or quoted whole (PLAN-08): a shell joins '"/"/host' into //host, which the
# word checks below would see as two harmless words.
_WORD = r"""(?:"[^"]*"|'[^']*'|[^\s"']+)"""
_WORDS = re.compile(rf"{_WORD}(?: +{_WORD})*")
_OPTS = {
    "status": {"-s", "--short", "-b", "--branch", "--porcelain"},
    "log": {"--oneline", "--stat", "--graph", "--decorate", "--name-only"},
    "diff": {"--stat", "--staged", "--cached", "--name-only", "--name-status"},
    "show": {"--stat", "--oneline", "--name-only"},
    "add": {"-A", "--all", "-u"},
    "init": set(),
}
_PATH = re.compile(r"[\w.~+@,=:/ -]+")
_REPO = re.compile(r"[\w][\w.-]*/[\w][\w.-]*")  # OWNER/REPO: one slash, a name on each side
_DRIVE = re.compile(r"[A-Za-z]:(?:/[^:]*)?")  # "C:" or "C:/…", and no other colon
_NAME = re.compile(r"[\w][\w.-]*")
_URL = re.compile(r"https://[\w.-]+(:\d+)?/[\w./-]+|git@[\w.-]+:[\w./-]+")  # not file://, ext:: or a bare path
_LS = {"-a", "-l", "-h", "-1", "-la", "-al", "-lh", "-lah", "-alh"}


def _unquote(word: str) -> str:
    if len(word) > 1 and word[0] == word[-1] and word[0] in "\"'":
        return word[1:-1]
    return word


def _path(word: str) -> bool:
    """A plain place on this PC: never an option, and never "//" anywhere (another machine, threat model T5). A colon
    only as one drive letter ("C:/notes"): PowerShell's ls is Get-ChildItem, and "env:", "HKCU:" or "Cert:" are its
    drives of secrets and settings (PLAN-09).
    shortcut: a mapped letter (Z:) can still be another machine; telling needs the drive's type, not the text."""
    inner = _unquote(word)
    return bool(_PATH.fullmatch(inner)) and inner == inner.strip() and "//" not in inner and not inner.startswith("-") and (
        " " not in inner or inner != word) and (":" not in inner or bool(_DRIVE.fullmatch(inner)))


def _args(args: list[str], opts: set[str], most: int = 8) -> bool:
    return len(args) <= most and all(a in opts or (not a.startswith("-") and _path(a)) for a in args)


def _git(words: list[str]) -> bool:
    # Only in the run's own folder: another folder's .git/config (core.fsmonitor, filters, textconv) runs its own
    # code, so "-C" never counts (PLAN-10), nor "-c", which sets such config.
    if not words or words[0].startswith("-"):
        return False
    sub, args = words[0].lower(), words[1:]
    if sub == "remote":
        return args == ["-v"] or (len(args) == 3 and args[0] == "add" and bool(_NAME.fullmatch(args[1])) and bool(_URL.fullmatch(args[2])))
    if sub == "commit":  # the message is one word or one quoted string; nothing else, so no --amend, --no-verify or --template
        return len(args) in (2, 3) and args[-2] == "-m" and (len(args) == 2 or args[0] == "-a") and "//" not in args[-1] and not args[-1].startswith("-")
    if sub in ("show", "diff", "log") and any(":" in a for a in args):  # "HEAD:.env" reads a file by name, past the read folders
        return False
    return sub in _OPTS and _args(args, _OPTS[sub], 1 if sub == "init" else 8)


def reversible(command: str) -> bool:
    """True only for one plain command Swift knows can be undone. Unknown or ambiguous: False."""
    if not command or command != command.strip() or not all(" " <= c <= "~" for c in command) or _SYNTAX.search(command):
        return False
    if not _WORDS.fullmatch(command):
        return False
    try:
        words = shlex.split(command, posix=False)
    except ValueError:
        return False
    if not words:
        return False
    lead, args = words[0].lower().removesuffix(".exe"), words[1:]
    if lead == "git":
        return _git(args)
    if lead == "gh":
        pair = [a.lower() for a in args[:2]]
        # repo view: this folder's repository, or OWNER/REPO on GitHub; never HOST/OWNER/REPO, another host (PLAN-11)
        return (pair == ["auth", "status"] and len(args) == 2) or (
            pair == ["repo", "view"] and (len(args) == 2 or (len(args) == 3 and bool(_REPO.fullmatch(args[2])))))
    if lead == "mkdir":
        return _args(args, {"-p"})
    if lead in ("ls", "dir"):
        return _args(args, _LS)
    return lead == "pwd" and not args
