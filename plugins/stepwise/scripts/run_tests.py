"""Run the project's tests from its ``## Project commands`` and report them in 10 lines.

Usage, from the project root::

    python3 <path to this script> full | step <paths or test ids...> [--timeout <seconds>]

``full`` runs ``Tests (full)``; ``step`` runs ``Tests (step)`` plus the given paths, modules or test ids (required;
each one matches ``[A-Za-z0-9_./:\\[\\]][A-Za-z0-9_./:\\[\\]-]*``, so no shell syntax and no leading ``-``). The
command comes only from ``CLAUDE.md`` in the working directory and runs once, exactly as written, with the shell of
Claude Code's Bash tool (``-c``): on Windows ``CLAUDE_CODE_GIT_BASH_PATH`` (when it exists and is named ``bash.exe``,
``sh.exe``, ``bash`` or ``sh``), else ``SHELL`` (an absolute path that exists), else the ``bin\\bash.exe`` of the Git
whose ``git.exe`` comes first in the ``PATH`` (``<Git>\\cmd`` or ``<Git>\\mingw64\\bin``); never ``bash`` from the
``PATH`` and never ``System32`` (WSL); elsewhere ``SHELL``, else ``/bin/sh``. On Windows the command runs from the
working directory with its drive letter in uppercase (``c:\\...`` → ``C:\\...``: Vitest finds no suite otherwise).

The output (stdout and stderr together, read as UTF-8 with ``errors="replace"``) loses its ANSI codes (``ESC[`` +
parameters + a letter) line by line, and is then parsed for these summaries:

- pytest and unittest;
- Karma: ``TOTAL: [<k> FAILED, ]<m> SUCCESS``, with the totals of the last ``Executed <x> of <y>`` line before it;
- ``flutter test``: ``<MM:SS> +<p>[ ~<s>][ -<f>]: All tests passed!``, ``All tests skipped.`` or ``Some tests
  failed.``; a file that does not load (``loading <absolute path>.dart``) is an error, not a failure;
- Vitest (default reporter): ``Tests  <counts> (<total>)`` or ``Tests  no tests`` right after ``Test Files``, with
  the first value of ``Duration``; ``todo`` counts as skipped, and a file that runs no test and each unhandled error
  of ``Errors  <n> error(s)`` are errors;
- Playwright (``list`` reporter): the final block of ``<n> passed[ (<t>)]``, ``failed``, ``flaky``, ``skipped``,
  ``did not run`` and ``interrupted`` lines after ``Running <n> tests using <w> workers``; ``did not run`` counts as
  skipped, ``interrupted`` as failed, ``<n> error(s) was/were not a part of any test`` as errors, and a flaky test
  as passed with the note ``<n> flaky (passed on retry)``.
  Without ``passed (<t>)`` the time is the measured one for a single command, ``n/a`` in a chain.

A value chained with ``&&`` gets one total per command (up to 6 commands, so the report fits in 10 lines; with more,
one total and a note): summary k goes to command k. Any other runner (Jest, other reporters) gets its exit code and
its last lines (``runner not recognized``). ``total`` is the runner's own (``Ran N tests``, Karma's ``<y>``,
Flutter's ``p + s + f``, Vitest's ``<total>``, Playwright's sum) or ``passed + failed + errors + skipped + xfailed +
xpassed``, without ``deselected`` or ``warnings``.

After ``--timeout`` seconds (570 by default, below the 600 s of a Bash call) the whole process tree is killed and the
report says ``timeout after <N> s``. The script does not clean up containers or other resources of the stack.

Exit codes: the test command's; 124 on timeout; 2 when nothing ran (missing section or key, ``step`` without paths,
an invalid path or timeout, no shell); 0 when the key is ``none``. It never writes a file. ``Tests output`` (the
retired key of the ``filter-test-output`` hook) is ignored.

Standard library only (Python 3.10 or later).
"""

import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_TIMEOUT: int = 570
TIMEOUT_EXIT: int = 124
STOP_EXIT: int = 2
GRACE: int = 5
MAX_LINES: int = 10
MAX_FAILURES: int = 5
MAX_PARTS: int = 6  # Command + Totals + 6 rows + Failures + 1 failure = 10 lines
MAX_TEXT: int = 200
KEYS: dict[str, str] = {"step": "Tests (step)", "full": "Tests (full)"}
SHELL_NAMES: frozenset[str] = frozenset({"bash.exe", "sh.exe", "bash", "sh"})

_SECTION: str = "## Project commands"
_KEY_LINE: re.Pattern[str] = re.compile(r"-\s+(?P<key>[^:]+?)\s*:\s*(?P<value>.*?)\s*")
_TOKEN: re.Pattern[str] = re.compile(r"[A-Za-z0-9_./:\[\]][A-Za-z0-9_./:\[\]-]*")
_PYTEST_COUNT: str = r"\d+ (?:failed|passed|skipped|deselected|xfailed|xpassed|warnings?|errors?)"
_PYTEST_SUMMARY: re.Pattern[str] = re.compile(
    rf"=*\s*(?P<counts>{_PYTEST_COUNT}(?:, {_PYTEST_COUNT})*|no tests ran) in (?P<time>[0-9.]+s(?: \([0-9:]+\))?)\s*=*"
)
_UNITTEST_RAN: re.Pattern[str] = re.compile(r"Ran (?P<total>\d+) tests? in (?P<time>[0-9.]+s)")
_UNITTEST_RESULT: re.Pattern[str] = re.compile(r"(?P<status>OK|FAILED|NO TESTS RAN)(?: \((?P<counts>[^)]*)\))?")
_PYTEST_HEADER: re.Pattern[str] = re.compile(r"_{3,} (?P<name>.+?) _{3,}")
_PYTEST_SECTION: re.Pattern[str] = re.compile(r"=+ (?P<title>.+?) =+")
_PYTEST_LOCATION: re.Pattern[str] = re.compile(r"(?P<path>(?:[A-Za-z]:)?[^:\s][^:]*?):(?P<line>\d+):(?: .*)?")
_PYTEST_SHORT: re.Pattern[str] = re.compile(r"(?:FAILED|ERROR) (?P<id>\S+)(?: - .*)?")
_UNITTEST_HEADER: re.Pattern[str] = re.compile(r"(?:FAIL|ERROR): (?P<test>\S+) \((?P<dotted>[^)]+)\).*")
_UNITTEST_FRAME: re.Pattern[str] = re.compile(r'  File "(?P<path>.+)", line (?P<line>\d+), in .*')
_KARMA_TOTAL: re.Pattern[str] = re.compile(r"TOTAL: (?:(?P<failed>\d+) FAILED, )?(?P<success>\d+) SUCCESS")
_KARMA_TIME: str = r"(?:\d+ mins? )?[0-9.]+ secs?"  # Karma's helper.formatTimeInterval
_KARMA_EXECUTED: re.Pattern[str] = re.compile(
    r"(?P<browser>.+?): Executed \d+ of (?P<total>\d+)(?: \((?P<failed>\d+) FAILED\))?(?: \(skipped (?P<skipped>\d+)\))?"
    r"(?: SUCCESS)? \((?:(?P<mins>\d+) mins? )?(?P<secs>[0-9.]+) secs? / " + _KARMA_TIME + r"\)"
)
_KARMA_FRAME: re.Pattern[str] = re.compile(r"\s+at .*\((?P<path>[^()]+?):(?P<line>\d+):\d+\)")
_URL_SCHEME: re.Pattern[str] = re.compile(r"[A-Za-z][\w+.-]+:")  # http:, webpack:; not a drive letter
_FLUTTER_PROGRESS: re.Pattern[str] = re.compile(
    r"(?P<mins>\d{2,}):(?P<secs>\d{2}) \+(?P<passed>\d+)(?: ~(?P<skipped>\d+))?(?: -(?P<failed>\d+))?: (?P<text>.*)"
)
_FLUTTER_END: frozenset[str] = frozenset({"All tests passed!", "All tests skipped.", "Some tests failed."})
_FLUTTER_TEST: re.Pattern[str] = re.compile(r"(?:(?P<file>(?:[A-Za-z]:)?[/\\].*?\.dart): )?(?P<name>.+)")
_FLUTTER_LOADING: re.Pattern[str] = re.compile(r"loading (?P<path>(?:[A-Za-z]:)?[/\\].*\.dart)")
_FLUTTER_FRAME: re.Pattern[str] = re.compile(r"\s+(?P<path>(?:[A-Za-z]:)?[^:\s]+) (?P<line>\d+):\d+\s+.*")
_FLUTTER_COMPILE: re.Pattern[str] = re.compile(
    r"(?P<path>(?:[A-Za-z]:)?[^\s:=\"]+\.dart):(?P<line>\d+):\d+: (?P<error>Error: .+)"
)
_VITEST_COUNTS: str = r"\d+ [a-z]+(?: \| \d+ [a-z]+)*"
_VITEST_FILES: re.Pattern[str] = re.compile(rf"\s*Test Files  (?P<counts>{_VITEST_COUNTS}) \(\d+\)")
_VITEST_TESTS: re.Pattern[str] = re.compile(rf"\s*Tests  (?:(?P<counts>{_VITEST_COUNTS}) \((?P<total>\d+)\)|no tests)")
_VITEST_ERRORS: re.Pattern[str] = re.compile(r"\s*Errors  (?P<errors>\d+) errors?")
_VITEST_DURATION: re.Pattern[str] = re.compile(r"\s*Duration  (?P<time>[0-9.]+m?s)(?: \(.*\))?")
_VITEST_HEADER: re.Pattern[str] = re.compile(r"\s*FAIL  (?P<name>.+?)(?: \[ (?P<file>.+) \])?")
_VITEST_LOCATION: re.Pattern[str] = re.compile(r"\s*❯ (?:\S+ )?(?P<path>(?:[A-Za-z]:)?[^\s:]+):(?P<line>\d+):\d+")
_PLAYWRIGHT_RUNNING: re.Pattern[str] = re.compile(r"Running \d+ tests? using \d+ workers?(?:, .*)?")
_PLAYWRIGHT_COUNT: re.Pattern[str] = re.compile(
    r"  (?P<count>\d+) (?P<word>passed|failed|flaky|skipped|did not run|interrupted)"
    r"(?: \((?P<time>[0-9.]+)(?P<unit>ms|s|m|h)\))?"
)
_PLAYWRIGHT_OUTSIDE: re.Pattern[str] = re.compile(
    r"  (?P<count>\d+) errors? (?:was|were) not a part of any test, see above for details"
)
_PLAYWRIGHT_ENTRY: re.Pattern[str] = re.compile(
    r"(?:\[[^\]]+\] › )?(?P<file>[^\s:]+):(?P<line>\d+):\d+ › (?P<title>.+?)(?: ─+)?"
)
_PLAYWRIGHT_NUMBERED: re.Pattern[str] = re.compile(r"  \d+\) (?P<entry>.+?)(?: ─+)?")
_PLAYWRIGHT_FRAME: re.Pattern[str] = re.compile(
    r"\s+at (?:.*\()?(?P<path>(?:[A-Za-z]:)?[^\s:()]+):(?P<line>\d+):\d+\)?"
)
_PLAYWRIGHT_UNITS: dict[str, float] = {"ms": 0.001, "s": 1, "m": 60, "h": 3600}
_FOREIGN_ABSOLUTE: re.Pattern[str] = re.compile(r"[A-Za-z]:[\\/]")
_ANSI: re.Pattern[str] = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


@dataclass
class Summary:
    """The totals of one runner's summary and the failures printed before it (``- <id> — <where>: <error>``)."""

    total: int
    failed: int
    errors: int
    skipped: int
    time: str
    failures: list[str] = field(default_factory=list)
    failed_status: bool = False  # FAILED or no tests ran, even without failures or errors
    flaky: int = 0  # Playwright's tests that passed on retry, counted as passed

    @property
    def bad(self) -> bool:
        """Return whether this summary is the one of a command that failed."""
        return bool(self.failed or self.errors or self.failed_status)

    def text(self) -> str:
        """Return the totals in the report's format."""
        return (f"{self.total} total, {self.failed} failed, {self.errors} errors, {self.skipped} skipped in "
                f"{self.time or 'n/a'}")


class Stop(Exception):
    """Nothing runs: the message is the whole report and the exit code is ``code``."""

    def __init__(
        self,
        lines: list[str],
        code: int = STOP_EXIT
    ) -> None:
        super().__init__("\n".join(lines))
        self.lines: list[str] = lines
        self.code: int = code


def project_commands(text: str) -> tuple[bool, dict[str, str]]:
    """Return whether ``## Project commands`` exists and its ``- <Key>: <value>`` lines, up to the next ``## ``
    heading. The first line of a repeated key wins."""
    commands: dict[str, str] = {}
    found: bool = False
    inside: bool = False
    for line in text.splitlines():
        stripped: str = line.strip()
        if stripped.startswith("## ") or stripped == "##":
            inside = stripped == _SECTION
            found = found or inside
            continue
        if not inside:
            continue
        match: re.Match[str] | None = _KEY_LINE.fullmatch(stripped)
        if match and match["key"] not in commands:
            commands[match["key"]] = match["value"]
    return found, commands


def contract_command(
    root: Path,
    key: str
) -> str:
    """Return the value of ``key`` in ``root/CLAUDE.md``; raise ``Stop`` when it is missing, empty or ``none``."""
    try:
        text: str = (root / "CLAUDE.md").read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        text = ""
    found, commands = project_commands(text)
    missing: str = f'key "{key}"' if found else f'"{_SECTION}" section'
    value: str = commands.get(key, "")
    if not value:
        raise Stop([f"Missing: {missing} in CLAUDE.md", f"Proposed line: - {key}: <command>"])
    if value == "none":
        raise Stop([f'The project has no "{key}" command (declared as none).'], 0)
    return value


def parse_args(argv: list[str]) -> tuple[str, list[str], int]:
    """Return the mode, the paths and the timeout of ``argv``; raise ``Stop`` when they are not valid."""
    args: list[str] = list(argv)
    timeout: int = DEFAULT_TIMEOUT
    if "--timeout" in args:
        at: int = args.index("--timeout")
        value: str = args[at + 1] if at + 1 < len(args) else ""
        if not re.fullmatch(r"[0-9]+", value) or int(value) < 1:
            raise Stop([f"Invalid timeout: {value}"])
        timeout = int(value)
        del args[at:at + 2]
    if not args or args[0] not in KEYS:
        raise Stop(["Usage: run_tests.py full | step <paths or test ids...> [--timeout <seconds>]"])
    mode, paths = args[0], args[1:]
    if mode == "full" and paths:
        raise Stop(['Mode "full" takes no paths.'])
    if mode == "step" and not paths:
        raise Stop(['Mode "step" needs paths, modules or test ids; none given.'])
    for path in paths:
        if not _TOKEN.fullmatch(path):
            raise Stop([f"Invalid path: {path}"])
    return mode, paths, timeout


def _system_shell(
    path: Path,
    env: dict[str, str]
) -> bool:
    """Return whether ``path`` lives in the Windows system folders (WSL's ``bash.exe``) or in ``WindowsApps``."""
    system_root: Path = Path(env.get("SystemRoot") or env.get("SYSTEMROOT") or r"C:\Windows")
    folder: str = str(path.resolve().parent).lower()
    system: set[str] = {str((system_root / name).resolve()).lower() for name in ("System32", "SysWOW64", "Sysnative")}
    return folder in system or "windowsapps" in folder


def git_bash(env: dict[str, str]) -> str:
    """Return ``<Git>\\bin\\bash.exe`` for the first ``git.exe`` in the ``PATH`` of ``env`` when it is
    ``<Git>\\cmd\\git.exe`` or ``<Git>\\mingw64\\bin\\git.exe``, else ``""``. It walks the ``PATH`` folders itself
    (``shutil.which`` would also look in the working directory) and never looks for ``bash`` in the ``PATH``."""
    for folder in env.get("PATH", "").split(os.pathsep):
        if not folder or not (Path(folder) / "git.exe").is_file():
            continue
        where: Path = Path(folder)
        if where.name.lower() == "cmd":
            return str(where.parent / "bin" / "bash.exe")
        if where.name.lower() == "bin" and where.parent.name.lower() == "mingw64":
            return str(where.parent.parent / "bin" / "bash.exe")
        return ""
    return ""


def choose_shell(
    env: dict[str, str],
    windows: bool
) -> str | None:
    """Return the shell that runs the command, or ``None`` on Windows when neither ``CLAUDE_CODE_GIT_BASH_PATH``,
    ``SHELL`` nor the ``git`` of the ``PATH`` gives a usable one."""
    if not windows:
        shell: str = env.get("SHELL", "")
        return shell if shell and Path(shell).is_absolute() and Path(shell).is_file() else "/bin/sh"
    candidates: list[tuple[str, bool]] = [
        (env.get("CLAUDE_CODE_GIT_BASH_PATH", ""), True), (env.get("SHELL", ""), False), (git_bash(env), True)
    ]
    for value, named in candidates:
        if not value:
            continue
        path: Path = Path(value)
        if named and path.name.lower() not in SHELL_NAMES:
            continue
        if path.is_absolute() and path.is_file() and not _system_shell(path, env):
            return str(path)
    return None


def upper_drive(path: Path) -> Path:
    """Return ``path`` with its drive letter in uppercase (``c:\\x`` → ``C:\\x``); any other path as it is."""
    text: str = str(path)
    if len(text) >= 2 and text[1] == ":" and text[0].isalpha() and text[0].islower():
        return Path(text[0].upper() + text[1:])
    return path


def split_chain(command: str) -> list[str]:
    """Return the parts of ``command`` split on top-level ``&&`` (outside quotes and parentheses), stripped."""
    parts: list[str] = []
    current: list[str] = []
    quote: str = ""
    depth: int = 0
    index: int = 0
    while index < len(command):
        char: str = command[index]
        if quote:
            if char == "\\" and quote == '"' and index + 1 < len(command):
                current.append(command[index:index + 2])
                index += 2
                continue
            quote = "" if char == quote else quote
        elif char == "\\" and index + 1 < len(command):
            current.append(command[index:index + 2])
            index += 2
            continue
        elif char in "'\"":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth = max(depth - 1, 0)
        elif char == "&" and command.startswith("&&", index) and depth == 0:
            parts.append("".join(current).strip())
            current = []
            index += 2
            continue
        current.append(char)
        index += 1
    parts.append("".join(current).strip())
    return [part for part in parts if part]


def output_lines(output: str) -> list[str]:
    """Return the lines of ``output`` without ANSI codes (``ESC[`` + parameters + a letter) or trailing spaces."""
    return [_ANSI.sub("", line).rstrip() for line in output.splitlines()]


def _clip(text: str) -> str:
    """Return ``text`` on one line of at most ``MAX_TEXT`` characters."""
    text = " ".join(text.split())
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT - 3] + "..."


def project_path(
    text: str,
    root: Path
) -> str | None:
    """Return ``text`` relative to ``root`` (POSIX style) when it is project code, else ``None`` (outside the root,
    or in ``site-packages`` / ``dist-packages``)."""
    if os.name != "nt" and _FOREIGN_ABSOLUTE.match(text):
        return None
    path: Path = Path(text.replace("\\", "/"))
    if not path.is_absolute():
        path = root / path
    try:
        relative: Path = path.resolve().relative_to(root.resolve())
    except (ValueError, OSError):
        return None
    if {"site-packages", "dist-packages"} & set(relative.parts):
        return None
    return relative.as_posix()


def _failure(
    test: str,
    location: tuple[str, str] | None,
    error: str
) -> str:
    """Return one failure line of the report."""
    where: str = f"{location[0]}:{location[1]}: " if location else ""
    return _clip(f"- {test} — {where}{error}") if error or where else _clip(f"- {test}")


def pytest_failures(
    lines: list[str],
    root: Path
) -> list[str]:
    """Return the failure lines of a pytest run (``lines`` ends with its summary), in short-summary order."""
    blocks: dict[str, tuple[tuple[str, str] | None, str]] = {}
    section: str = ""
    name: str = ""
    location: tuple[str, str] | None = None
    error: str = ""
    in_error: bool = False
    ids: list[str] = []
    for line in [*lines, "=== end ==="]:
        heading: re.Match[str] | None = _PYTEST_SECTION.fullmatch(line)
        header: re.Match[str] | None = _PYTEST_HEADER.fullmatch(line)
        if (heading or header) and name:
            blocks.setdefault(name, (location, error))
            name = ""
        if heading:
            section = heading["title"]
            continue
        if section == "short test summary info":
            short: re.Match[str] | None = _PYTEST_SHORT.fullmatch(line)
            if short:
                ids.append(short["id"])
            continue
        if section not in ("FAILURES", "ERRORS"):
            continue
        if header:
            name = re.sub(r"^ERROR (?:at (?:setup|teardown) of|collecting) ", "", header["name"])
            location, error, in_error = None, "", False
            continue
        if line.startswith("E "):
            if not in_error:
                error = line[1:].strip()  # the first line of the last group of "E" lines
            in_error = True
            continue
        in_error = False
        found: re.Match[str] | None = _PYTEST_LOCATION.fullmatch(line)
        relative: str | None = project_path(found["path"], root) if found else None
        if found and relative:
            location = (relative, found["line"])
    if not ids:
        ids = list(blocks)
    result: list[str] = []
    for test_id in ids:
        key: str = ".".join(test_id.split("::")[1:]) or test_id  # a collection error has no "::"
        where, error = blocks.get(key, (None, ""))
        result.append(_failure(test_id, where, error))
    return result


def unittest_failures(
    lines: list[str],
    root: Path
) -> list[str]:
    """Return the failure lines of a unittest run (``lines`` ends with its summary), in output order."""
    result: list[str] = []
    index: int = 0
    while index < len(lines):
        header: re.Match[str] | None = _UNITTEST_HEADER.fullmatch(lines[index])
        index += 1
        if not header:
            continue
        frames: list[tuple[str, str]] = []
        error: str = ""
        if index + 1 < len(lines) and not lines[index].startswith(("-----", "=====")) and lines[
            index + 1
        ].startswith("-----"):
            index += 1  # the first line of the test's docstring
        if index < len(lines) and lines[index].startswith("-----"):
            index += 1  # the rule under the header
        while index < len(lines) and not lines[index].startswith(("=====", "-----")):
            line: str = lines[index]
            index += 1
            frame: re.Match[str] | None = _UNITTEST_FRAME.fullmatch(line)
            if frame:
                relative: str | None = project_path(frame["path"], root)
                if relative:
                    frames.append((relative, frame["line"]))
                error = ""
                continue
            if not error and line.strip() and not line.startswith(" ") and not line.startswith("Traceback"):
                error = line
        dotted: str = header["dotted"]
        if dotted.endswith(f".{header['test']}"):
            name: str = ".".join(dotted.split(".")[-2:])
        else:  # Python 3.10 and earlier: "FAIL: test_x (pkg.mod.Case)"
            name = f"{dotted.split('.')[-1]}.{header['test']}"
            dotted = f"{dotted}.{header['test']}"
        test: str = f"{frames[0][0]}::{name}" if frames else dotted
        result.append(_failure(test, frames[-1] if frames else None, error))
    return result


def karma_failures(
    lines: list[str],
    browser: str,
    root: Path
) -> list[str]:
    """Return the failure lines of a Karma run (``lines`` ends with its summary), in output order: the test is the
    line ``<browser> <test> FAILED``, the error its first detail line and the location its first frame in the
    project, outside ``node_modules`` and without a URL scheme (a bundle served by Karma is not a project file)."""
    result: list[str] = []
    index: int = 0
    while index < len(lines):
        line: str = lines[index]
        index += 1
        if not (line.startswith(f"{browser} ") and line.endswith(" FAILED")):
            continue
        error: str = ""
        location: tuple[str, str] | None = None
        while index < len(lines) and lines[index][:1] in ("\t", " "):
            detail: str = lines[index]
            index += 1
            frame: re.Match[str] | None = _KARMA_FRAME.fullmatch(detail)
            if frame:
                relative: str | None = None if _URL_SCHEME.match(frame["path"]) else project_path(frame["path"], root)
                if relative and not location and not relative.startswith("node_modules/"):
                    location = (relative, frame["line"])
            elif not error and not detail.strip().startswith("at "):
                error = detail.strip()
        result.append(_failure(line[len(browser) + 1:-len(" FAILED")], location, error))
    return result


def flutter_failures(
    lines: list[str],
    root: Path
) -> tuple[list[str], int]:
    """Return the failure lines of a ``flutter test`` run (``lines`` ends with its summary), in output order, and how
    many files did not load. A failure is a progress line ending in `` [E]``: ``loading <file>``, with ``<file>`` an
    absolute ``.dart`` path, is a file that did not load (its location and error come from the first
    ``<file>.dart:<line>:<col>: Error: ...`` of its own block, else of the lines before it); any other is a test
    (``[<file>: ]<name>``, where ``<file>`` is absolute, so a test named ``loading ...`` is still a test),
    with its first detail line as the error and its first frame in the
    project (``<path> <line>:<col>  <member>``, not ``package:`` or ``dart:``) as the location."""
    result: list[str] = []
    loads: int = 0
    previous: int = -1  # the last progress line before the failure
    for index, line in enumerate(lines):
        progress: re.Match[str] | None = _FLUTTER_PROGRESS.fullmatch(line)
        if not progress:
            continue
        text: str = progress["text"]
        if not text.endswith(" [E]"):
            previous = index
            continue
        end: int = index + 1
        while end < len(lines) and not _FLUTTER_PROGRESS.fullmatch(lines[end]):
            end += 1
        details: list[str] = [detail.strip() for detail in lines[index + 1:end] if detail.strip()]
        location: tuple[str, str] | None = None
        error: str = details[0] if details else ""
        loading: re.Match[str] | None = _FLUTTER_LOADING.fullmatch(text[:-len(" [E]")])
        if loading:
            loads += 1
            path: str = loading["path"]
            test: str = f"loading {project_path(path, root) or path}"
            for around in [*lines[index + 1:end], *lines[previous + 1:index]]:  # its own block first
                compiled: re.Match[str] | None = _FLUTTER_COMPILE.search(around)
                relative: str | None = project_path(compiled["path"], root) if compiled else None
                if compiled and relative:
                    location, error = (relative, compiled["line"]), compiled["error"]
                    break
        else:
            named: re.Match[str] = _FLUTTER_TEST.fullmatch(text[:-len(" [E]")])  # type: ignore[assignment]
            for detail in lines[index + 1:end]:
                frame: re.Match[str] | None = _FLUTTER_FRAME.fullmatch(detail)
                relative = project_path(frame["path"], root) if frame else None
                if frame and relative:
                    location = (relative, frame["line"])
                    break
            file: str | None = project_path(named["file"], root) if named["file"] else None
            file = file or (location[0] if location else None)
            test = f"{file}::{named['name']}" if file else named["name"]
        result.append(_failure(test, location, error))
        previous = index
    return result, loads


def vitest_failures(
    lines: list[str],
    root: Path
) -> tuple[list[str], int]:
    """Return the failure lines of a Vitest run (``lines`` ends with its summary), in output order, and how many
    files failed as a whole (``FAIL  [|<project>| ]<file> [ <file> ]``: no suite, or an error loading it). The test
    is the header ``FAIL  <file> > <describe> > <test>`` (consecutive headers share one error block), the error the
    first line of its block and the location its first ``❯ [<function> ]<path>:<line>:<col>`` in the project, outside
    ``node_modules`` (not ``node:``); a ``⎯`` rule closes the block."""
    result: list[str] = []
    files: int = 0
    names: list[str] = []
    location: tuple[str, str] | None = None
    error: str = ""
    for line in [*lines, "⎯"]:
        header: re.Match[str] | None = _VITEST_HEADER.fullmatch(line)
        if names and (line.lstrip().startswith("⎯") or (header and (error or location))):
            result += [_failure(name, location, error) for name in names]
            names, location, error = [], None, ""
        if header:
            names.append(header["name"])
            files += header["file"] is not None  # Vitest adds "[ <file> ]" to file tasks only
            continue
        if not names or not line.strip():
            continue
        found: re.Match[str] | None = _VITEST_LOCATION.fullmatch(line)
        if found:
            relative: str | None = project_path(found["path"], root)
            if relative and not location and not relative.startswith("node_modules/"):
                location = (relative, found["line"])
        elif not error:
            error = line.strip()
    return result, files


def _playwright_key(text: str) -> str:
    """Return a test entry of Playwright's report without its indent and its trailing ``─`` rule."""
    return re.sub(r"\s*─+$", "", text.strip())


def playwright_failures(
    lines: list[str],
    entries: list[str],
    root: Path
) -> list[str]:
    """Return the failure lines of a Playwright run (``list`` reporter): one per entry of its ``failed`` and
    ``interrupted`` lists (``[<project>] › <file>:<line>:<col> › <title>``), with the error and the location of its
    numbered block (``<k>) <entry>``: the first line, and the first ``at`` frame in the project, outside
    ``node_modules``; else the entry's ``<file>:<line>``). ``lines`` ends before the summary."""
    blocks: dict[str, tuple[tuple[str, str] | None, str]] = {}
    index: int = 0
    while index < len(lines):
        numbered: re.Match[str] | None = _PLAYWRIGHT_NUMBERED.fullmatch(lines[index])
        index += 1
        if not numbered:
            continue
        location: tuple[str, str] | None = None
        error: str = ""
        while index < len(lines) and not _PLAYWRIGHT_NUMBERED.fullmatch(lines[index]) and not lines[
            index
        ].lstrip().startswith("Retry #"):
            frame: re.Match[str] | None = _PLAYWRIGHT_FRAME.fullmatch(lines[index])
            relative: str | None = project_path(frame["path"], root) if frame else None
            if frame and relative and not location and not relative.startswith("node_modules/"):
                location = (relative, frame["line"])
            elif not frame and not error and lines[index].strip():
                error = lines[index].strip()
            index += 1
        blocks.setdefault(_playwright_key(numbered["entry"]), (location, error))
    result: list[str] = []
    for entry in entries:
        found: re.Match[str] | None = _PLAYWRIGHT_ENTRY.fullmatch(entry)
        where, error = blocks.get(entry, (None, ""))
        if not found:
            result.append(_failure(entry, where, error))
            continue
        file: str = project_path(found["file"], root) or found["file"].replace("\\", "/")
        result.append(_failure(f"{file}::{found['title']}", where or (file, found["line"]), error))
    return result


def playwright_summary(
    lines: list[str],
    start: int,
    index: int,
    root: Path
) -> tuple[Summary, int]:
    """Return the summary of the Playwright count block that starts at ``lines[index]`` and the index right after
    it. ``did not run`` counts as skipped, ``interrupted`` as failed and ``flaky`` as passed (with its own count);
    ``<n> error(s) was/were not a part of any test`` (a ``globalTeardown`` that throws, for example) are errors."""
    counts: dict[str, int] = {}
    outside: int = 0
    seconds: str = ""
    entries: list[str] = []
    current: str = ""
    end: int = index
    while end < len(lines):
        count: re.Match[str] | None = _PLAYWRIGHT_COUNT.fullmatch(lines[end])
        if count:
            current = count["word"]
            counts[current] = counts.get(current, 0) + int(count["count"])
            if count["time"]:
                seconds = f"{round(float(count['time']) * _PLAYWRIGHT_UNITS[count['unit']], 3):g}s"
        elif caught := _PLAYWRIGHT_OUTSIDE.fullmatch(lines[end]):
            outside += int(caught["count"])
            current = ""
        elif lines[end].startswith("    ") and current in ("failed", "flaky", "interrupted"):
            if current != "flaky":
                entries.append(_playwright_key(lines[end]))
        else:
            break
        end += 1
    failed: int = counts.get("failed", 0) + counts.get("interrupted", 0)
    skipped: int = counts.get("skipped", 0) + counts.get("did not run", 0)
    summary: Summary = Summary(sum(counts.values()), failed, outside, skipped, seconds,
                               playwright_failures(lines[start:index], entries, root),
                               failed_status=bool(failed or outside), flaky=counts.get("flaky", 0))
    return summary, end


def summaries(
    output: str,
    root: Path
) -> list[Summary]:
    """Return the pytest, unittest, Karma, ``flutter test``, Vitest and Playwright (``list`` reporter) summaries of
    ``output``, in order, each with the failures printed after the previous one."""
    lines: list[str] = output_lines(output)
    found: list[Summary] = []
    start: int = 0
    index: int = 0
    running: int = -1  # the last "Running <n> tests using <w> workers" line of Playwright
    while index < len(lines):
        line: str = lines[index]
        pytest: re.Match[str] | None = _PYTEST_SUMMARY.fullmatch(line)
        ran: re.Match[str] | None = _UNITTEST_RAN.fullmatch(line)
        karma: re.Match[str] | None = _KARMA_TOTAL.fullmatch(line)
        flutter: re.Match[str] | None = _FLUTTER_PROGRESS.fullmatch(line)
        if flutter and flutter["text"] not in _FLUTTER_END:
            flutter = None
        vitest: re.Match[str] | None = _VITEST_TESTS.fullmatch(line) if index else None
        files: re.Match[str] | None = _VITEST_FILES.fullmatch(lines[index - 1]) if vitest else None
        if _PLAYWRIGHT_RUNNING.fullmatch(line):
            running = index
        playwright: bool = running >= start and bool(_PLAYWRIGHT_COUNT.fullmatch(line))
        if pytest:
            counts: dict[str, int] = {}
            for part in re.findall(r"(\d+) (\w+)", pytest["counts"]):
                word: str = part[1].rstrip("s") if part[1] in ("errors", "warnings") else part[1]
                counts[word] = int(part[0])
            total: int = sum(counts.get(word, 0) for word in ("passed", "failed", "error", "skipped", "xfailed", "xpassed"))
            summary: Summary = Summary(total, counts.get("failed", 0), counts.get("error", 0), counts.get("skipped", 0),
                                       pytest["time"], failed_status=total == 0)
            summary.failures = pytest_failures(lines[start:index + 1], root)
            found.append(summary)
            start = index + 1
        elif ran:
            result: re.Match[str] | None = None
            end: int = index + 1
            while end < len(lines) and end <= index + 3:
                result = _UNITTEST_RESULT.fullmatch(lines[end])
                if result:
                    break
                end += 1
            if result:
                fields: dict[str, int] = {
                    key.strip(): int(value) for key, value in re.findall(r"([a-z ]+)=(\d+)", result["counts"] or "")
                }
                summary = Summary(int(ran["total"]), fields.get("failures", 0), fields.get("errors", 0),
                                  fields.get("skipped", 0), ran["time"], failed_status=result["status"] != "OK")
                summary.failures = unittest_failures(lines[start:end + 1], root)
                found.append(summary)
                start = end + 1
                index = end
        elif karma:
            executed: re.Match[str] | None = None
            for previous in lines[start:index]:  # the last progress line before the summary
                executed = _KARMA_EXECUTED.fullmatch(previous) or executed
            if executed:
                seconds: str = executed["secs"]
                if executed["mins"]:
                    seconds = f"{int(executed['mins']) * 60 + float(seconds):.3f}".rstrip("0").rstrip(".")
                summary = Summary(int(executed["total"]), int(executed["failed"] or 0), 0,
                                  int(executed["skipped"] or 0), f"{seconds}s")
                summary.failures = karma_failures(lines[start:index + 1], executed["browser"], root)
                found.append(summary)
                start = index + 1
        elif flutter:
            failed: int = int(flutter["failed"] or 0)
            skipped: int = int(flutter["skipped"] or 0)
            failures, loads = flutter_failures(lines[start:index + 1], root)
            summary = Summary(int(flutter["passed"]) + skipped + failed, max(failed - loads, 0), loads, skipped,
                              f"{int(flutter['mins']) * 60 + int(flutter['secs'])}s",
                              failures, failed_status=flutter["text"] == "Some tests failed.")
            found.append(summary)
            start = index + 1
        elif vitest and files:
            duration: re.Match[str] | None = None
            unhandled: int = 0
            end = index + 1
            while end < len(lines) and end <= index + 4:  # "Type Errors", "Errors", "Start at", then "Duration"
                duration = _VITEST_DURATION.fullmatch(lines[end])
                if duration:
                    break
                caught: re.Match[str] | None = _VITEST_ERRORS.fullmatch(lines[end])
                unhandled += int(caught["errors"]) if caught else 0
                end += 1
            if duration:
                tests: dict[str, int] = {word: int(number) for number, word in re.findall(r"(\d+) ([a-z]+)",
                                                                                          vitest["counts"] or "")}
                failed_files: int = sum(int(number) for number in re.findall(r"(\d+) failed", files["counts"]))
                failures, whole = vitest_failures(lines[start:index + 1], root)
                summary = Summary(int(vitest["total"] or 0), tests.get("failed", 0),
                                  min(whole, failed_files) + unhandled, tests.get("skipped", 0) + tests.get("todo", 0),
                                  duration["time"], failures, failed_status=bool(failed_files or unhandled))
                found.append(summary)
                start = end + 1
                index = end
        elif playwright:
            summary, end = playwright_summary(lines, start, index, root)
            found.append(summary)
            start = end
            index = end - 1
        index += 1
    return found


def kill_tree(
    process: subprocess.Popen[bytes],
    windows: bool
) -> None:
    """Kill ``process`` and every process it started."""
    if windows:
        taskkill: Path = Path(os.environ.get("SystemRoot") or r"C:\Windows") / "System32" / "taskkill.exe"
        subprocess.run([str(taskkill), "/T", "/F", "/PID", str(process.pid)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=GRACE)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def execute(
    command: str,
    shell: str,
    timeout: int,
    windows: bool,
    cwd: Path
) -> tuple[str, int, bool, float]:
    """Run ``command`` once with ``shell -c`` from ``cwd`` (the project root); return its output, exit code, whether
    it timed out and the seconds it took."""
    options: dict[str, object] = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if windows else {"start_new_session": True}  # type: ignore[attr-defined]
    )
    start: float = time.monotonic()
    process: subprocess.Popen[bytes] = subprocess.Popen(
        [shell, "-c", command], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        **options  # type: ignore[arg-type]
    )
    timed_out: bool = False
    try:
        raw, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        kill_tree(process, windows)
        try:
            raw, _ = process.communicate(timeout=GRACE * 2)
        except subprocess.TimeoutExpired:
            process.kill()
            raw = b""
    code: int = process.returncode if process.returncode is not None else 1
    return raw.decode("utf-8", errors="replace"), code if code >= 0 else 128 - code, timed_out, time.monotonic() - start


def _seconds(value: float) -> str:
    """Return a measured duration in the runners' style."""
    return f"{value:.1f}s"


def _merged(
    found: list[Summary],
    elapsed: float
) -> Summary:
    """Return one summary with the sums of ``found`` and the measured time."""
    merged: Summary = Summary(0, 0, 0, 0, _seconds(elapsed))
    for summary in found:
        merged.total += summary.total
        merged.failed += summary.failed
        merged.errors += summary.errors
        merged.skipped += summary.skipped
        merged.failures += summary.failures
    return merged


def report(
    command: str,
    output: str,
    code: int,
    timed_out: bool,
    elapsed: float,
    timeout: int,
    root: Path
) -> list[str]:
    """Return the report lines (at most ``MAX_LINES``)."""
    parts: list[str] = split_chain(command) or [command]
    found: list[Summary] = summaries(output, root)
    head: list[str] = [f"Command: {command}"]
    note: str = ""
    failures: list[str] = [line for summary in found for line in summary.failures]
    if not found and not timed_out:
        last: list[str] = [line[:MAX_TEXT] for line in output_lines(output) if line.strip()]
        head += [f"Totals: not available (exit {code})", "Note: runner not recognized; last lines:"]
        room: int = MAX_LINES - len(head)
        return head + (last[-room:] if room > 0 else [])
    if len(parts) == 1:
        if timed_out:
            head.append(f"Totals: timeout after {timeout} s")
        else:
            if len(found) == 1 and not found[0].time:
                found[0].time = _seconds(elapsed)  # Playwright without "passed (<t>)": the measured time
            head.append(f"Totals: {(found[0] if len(found) == 1 else _merged(found, elapsed)).text()}")
    else:
        rows: list[str] | None = (
            chain_rows(parts, found, code, timed_out, timeout) if len(parts) <= MAX_PARTS else None
        )
        if rows is None:
            head.append(f"Totals: {_merged(found, elapsed).text()}")
            note = "Note: per-command totals not available" + (f"; timeout after {timeout} s" if timed_out else "")
        else:
            head += ["Totals:", *rows]
            if timed_out and not any("timeout after" in row for row in rows):
                note = f"Note: timeout after {timeout} s"
    flaky: int = sum(summary.flaky for summary in found)
    if flaky:
        note = f"{note or 'Note:'}{';' if note else ''} {flaky} flaky (passed on retry)"
    tail: list[str] = [note] if note else []
    if not failures:
        return head + ["Failures: none"] + tail
    room = MAX_LINES - len(head) - len(tail) - 1
    shown: list[str] = failures[:max(min(MAX_FAILURES, room), 0)]
    if not shown:
        return head + [f"Failures: {len(failures)} not shown (no room in the report)"] + tail
    return head + ["Failures:", *shown] + tail


def chain_rows(
    parts: list[str],
    found: list[Summary],
    code: int,
    timed_out: bool,
    timeout: int
) -> list[str] | None:
    """Return one ``Totals`` row per part of a chain, or ``None`` when the summaries cannot be matched to the parts."""
    count: int = len(found)
    if count > len(parts):
        return None
    rows: list[str] = [f"- {part}: {summary.text()}" for part, summary in zip(parts, found)]
    if count == len(parts):
        return rows
    if timed_out:
        stopped: int = count
        rows.append(f"- {parts[stopped]}: timeout after {timeout} s")
    elif code == 0:
        return None
    elif count and found[-1].bad:
        stopped = count - 1
    else:
        stopped = count
        rows.append(f"- {parts[stopped]}: not available (exit {code})")
    reason: str = "timed out" if timed_out else "failed"
    rows += [f"- {part}: not run ({parts[stopped]} {reason})" for part in parts[stopped + 1:]]
    return rows


def main(argv: list[str]) -> int:
    """Run the mode of ``argv``, print the report and return the exit code."""
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    windows: bool = os.name == "nt"
    root: Path = upper_drive(Path.cwd()) if windows else Path.cwd()
    try:
        mode, paths, timeout = parse_args(argv)
        command: str = " ".join([contract_command(root, KEYS[mode]), *paths])
        shell: str | None = choose_shell(dict(os.environ), windows)
        if shell is None:
            raise Stop(["shell not found"])
    except Stop as stop:
        print("\n".join(stop.lines))
        return stop.code
    output, code, timed_out, elapsed = execute(command, shell, timeout, windows, root)
    print("\n".join(report(command, output, code, timed_out, elapsed, timeout, root)))
    return TIMEOUT_EXIT if timed_out else code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
