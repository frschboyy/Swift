"""PLAN-07 and PLAN-05: what a step or plan card may cover is an allow-list of exact command shapes, and the card
stays short enough to read. A command table: covered, or it asks on its own card."""
from __future__ import annotations

import asyncio

import pytest
from test_b2_step_grant import _asks, _executor

from swift.executors import plan_card
from swift.executors.step_grant import reversible

BS = "\\"
COVERED = [
    "git init", "git init notes", "git add notes.md", "git add -A", "git status", "git status -s", "git log --oneline",
    "git diff --stat", "git show --stat HEAD~1", 'git commit -m "First notes"', 'git commit -a -m "More"', "git remote -v",
    "git remote add origin https://github.com/someone/notes.git", "git remote add o git@github.com:someone/notes.git",
    "GIT.EXE status", "mkdir a", "mkdir -p a/b", "ls", "ls -la src",
    "dir src", "pwd", "gh auth status", "gh repo view", "gh repo view someone/notes",
]
ASKS = [
    # PLAN-07 reproductions and their relatives
    "git -C C:/p status", 'git -C "C:/My notes" add a.md',  # PLAN-10: only in the run's own folder
    "git remote -v remove origin", "git remote -v update", "git remote -v x", "git remote", "git remote remove origin",
    "git remote set-url origin https://x.example/y", "git remote add --fetch o https://x.example/y",
    "git remote add o //x.example/y", "git remote add o ext::sh", "git remote add o file:///x", "git remote add o /x",
    "git remote add -f o https://x.example/y", "git remote add o https://x.example/y extra",
    "ls //h/s", "ls -la //h/s", "dir //h/s", "mkdir //h/s/x", "mkdir -p //h/s", "git -C //h/s/r status", "git status //h/s",
    "git add //h/s/f", 'ls "//h/s"', "ls C://x", f"ls {BS}{BS}h{BS}s", "git add ..//x", "git diff a//b",
    "gh auth status --show-token", "gh auth status -t", "gh auth token", "gh auth status extra", "gh repo view --web",
    "gh repo view -w", "gh repo view a b", "gh repo view //h/x", "gh auth login", "gh api user", "gh pr view",
    # options not named are not covered
    "git status --ignored", "git log -p", "git log --output=x", "git diff --no-index a b", "git diff --ext-diff",
    "git show --textconv x", "git add -f x", "git add --force x", "git add -p", "git add --chmod=+x x", "git init --bare",
    "git init a b", "git commit --amend", "git commit -m", 'git commit -m "a" --amend', 'git commit --amend -m "a"',
    'git commit -m "a" -m "b"', "git commit -m --amend", "git commit -a", 'git commit -m "//h/s"', "git commit --no-verify -m x",
    "mkdir -m 777 a", "mkdir --parents a", "ls -R", "ls --color", "pwd x", "pwd -P",
    # shell syntax, quoting and encoding tricks
    "git status && rm x", "git status; rm x", "git status | sh", "git status > f", "git status >> f", "git status < f",
    "git status `x`", "git status $(x)", "git add $HOME/x", "git add %USERPROFILE%/x", "git add ~/.ssh/id_rsa ; x",
    "ls $env:USERPROFILE", "ls (pwd)", "ls {a,b}", "ls *", "ls ?", "ls [a]", f"ls a{BS}b", "git add a^b",
    "git status\nrm x", "git status\trm x", "git status\x00", "gi\u0307t status", "\uff47it status", "git status !", "git add 'x",
    'git add "x', 'git add "a"b"', "git add '' x", "git add ' x'", 'ls ""', "git status  ", " git status", "git  status; x",
    # aliases, config and programs that run code
    "git -c alias.status=!x status", "git -c core.sshCommand=x status", "git --exec-path=x status", "git --git-dir=x status",
    "git -C x -c a=b status", "git -C", "git -C x", "git -C -c x status", "git -C a b", "git -C x git status", "git config -l",
    "git credential fill", "git push", "git fetch", "git pull", "git clone x", "git ls-remote", "git submodule update",
    "git reset --hard", "git clean -fd", "git checkout x", "git rm x", "git restore x", "git stash", "git branch -D x",
    "git tag -d x", "git rebase x", "git gc", "git help status", "git status-x", "gitx status", "git.exe.exe status",
    "powershell ls", "pwsh -c ls", "cmd /c dir", "bash -c ls", "sh -c ls", "env", "set", "printenv", "cat .env", "type .env",
    "Get-Content .env", "Get-ChildItem env:", "echo hi", "curl x", "wget x", "rm x", "del x", "Remove-Item x", "rmdir x",
    "mv a b", "cp a b", "copy a b", "npm publish", "python x.py", "gh release create x", "ssh h", "scp a h:b", "net use",
    "mklink a b", "git show HEAD:.env", "git diff HEAD:a b", "git log main:x", "icacls x", "", " ", "foo",
]


@pytest.mark.parametrize("command", COVERED)
def test_known_shapes_are_covered(command):
    assert reversible(command), command


@pytest.mark.parametrize("command", ASKS)
def test_everything_else_asks(command):
    assert not reversible(command), f"{command!r} would be covered by a plan"


def test_a_step_with_one_command_that_asks_asks_whole_and_the_row_says_why():
    rows, grants = plan_card.build(
        [{"step": "Look.", "commands": ["git status", "ls //h/s"]}, {"step": "Token.", "commands": ["gh auth status --show-token"]},
         {"step": "Ok.", "commands": ["pwd"]}], lambda c: True, reversible)
    assert [r["covered"] for r in rows] == [False, False, True]
    assert [r["asks"] for r in rows][:2] == ["it reaches another machine", "it shows a login"]
    assert [g.commands for g in grants] == [("pwd",)]


def test_the_reason_is_the_worst_thing_on_the_step_not_the_first_word_that_matches():
    why = plan_card._why
    assert why(["git add token_notes.md", "rm x"]) == "it deletes"
    assert why(["rm //h/s"]) == "it deletes"
    assert why(["git push", "ls //h/s"]) == "it sends"


def _big(n):
    return [{"step": f"Step {i}.", "commands": [f"git add f{i}_{j}.txt" for j in range(12)]} for i in range(n)]


def test_a_plan_that_does_not_fit_folds_whole_steps_and_covers_only_what_it_lists():
    rows, grants = plan_card.build(_big(8), lambda c: True, reversible)
    listed = [c for r in rows for c in r["commands"]]
    assert len(rows) == 8 and [r["covered"] for r in rows] == [True] + [False] * 7  # a step is never cut in half
    assert all(r["asks"] == "the card has no room for it" for r in rows[1:])
    assert listed == [c for g in grants for c in g.commands] and len(listed) <= plan_card.MAX_COMMANDS
    assert sum(len(c) + 1 for c in listed) <= plan_card.MAX_CHARS


async def test_a_folded_step_still_asks_when_it_runs(tmp_path):
    ex, run = _executor(tmp_path)
    proposing = asyncio.create_task(ex._propose_plan(run, "cc-1", {"steps": _big(3)}))
    card = await asyncio.wait_for(run.queue.get(), 5)
    await ex.reply(card.request_id, True)
    await asyncio.wait_for(proposing, 5)
    assert [r["covered"] for r in card.data["plan"]] == [True, False, False]
    assert not await _asks(ex, run, "git add f0_0.txt")
    assert await _asks(ex, run, "git add f1_0.txt"), "a step the card folded was covered anyway"


async def test_a_step_card_lists_only_what_fits(tmp_path):
    ex, run = _executor(tmp_path)
    many = [f"git add file{i}.txt" for i in range(60)]
    proposing = asyncio.create_task(ex._propose_step(run, "cc-1", {"step": "Adds them.", "commands": many}))
    card = await asyncio.wait_for(run.queue.get(), 5)
    await ex.reply(card.request_id, True)
    await asyncio.wait_for(proposing, 5)
    assert len(card.detail.splitlines()) <= plan_card.MAX_COMMANDS and len(card.detail) <= plan_card.MAX_CHARS
    assert await _asks(ex, run, many[-1])
