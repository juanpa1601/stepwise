"""Tests of ``run_tests.py``: run the real script in a temporary project.

The fixtures are real outputs of pytest 8.2.2 and unittest (Python 3.14, Windows), captured from sample suites; the
root of each capture is written as ``{ROOT}``, and ``emit.py`` puts the temporary project's root in its place, so
the frames of the capture fall inside the project the script reads. ``karma_*.txt`` are real outputs of Karma 6.4.4
(Angular 18.2.8, CLI 18.2.9, Chrome Headless 157, Windows), from temporary specs. The ``ESC`` byte of an ANSI code is
written as ``{ESC}`` (``karma_*.txt``, and ``pytest_color_*.txt``: ``--color=yes`` and its plain pair, from the same
suite), and ``emit.py`` puts the byte back. ``flutter_*.txt`` are real outputs of ``flutter test`` (Flutter 3.44.0,
Dart 3.12.0, Windows, through a pipe: no ANSI), from temporary tests; the blank lines of their error blocks lose the
two spaces Flutter prints, which the script strips anyway. ``vitest_*.txt`` are real outputs of Vitest 5.1.1 (default
reporter, Node 24, Windows, through a pipe: no ANSI), from temporary tests, and ``playwright_*.txt`` of Playwright
1.65.1 (``list`` reporter, Chromium, through a pipe), from a temporary config and specs with ``page.setContent``, no
``globalSetup`` or ``webServer``.

Standard library only (``unittest``). From the root of this repository::

    python3 -m unittest discover plugins/stepwise/scripts/tests -v
"""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import ModuleType

SCRIPT: Path = Path(__file__).resolve().parents[1] / "run_tests.py"
FIXTURES: Path = Path(__file__).resolve().parent / "fixtures"
PY: str = Path(sys.executable).as_posix()

EMIT: str = """import os
import sys
from pathlib import Path

data = Path(sys.argv[1]).read_bytes().replace(b"{ROOT}", os.getcwd().encode("utf-8")).replace(b"{ESC}", b"\\x1b")
for arg in sys.argv[3:]:
    if arg.startswith("log="):
        with open(arg[4:], "a", encoding="utf-8") as log:
            log.write(sys.argv[1] + "\\n")
sys.stdout.buffer.write(data)
sys.stdout.flush()
sys.exit(int(sys.argv[2]))
"""
TOUCH: str = 'open("ran.txt", "w").close()\n'
SPAWN: str = """import subprocess
import sys
import time

subprocess.Popen([sys.executable, "beat.py"])
time.sleep(60)
"""
BEAT: str = """import time

count = 0
while True:
    count += 1
    with open("beat.txt", "w", encoding="utf-8") as beat:
        beat.write(str(count))
    time.sleep(0.1)
"""
JEST: str = """ PASS  src/sum.test.js
 FAIL  src/app.test.js
  * app > renders
    expect(received).toBe(expected)
Tests:       1 failed, 2 passed, 3 total
Time:        1.2 s
"""


def load_module() -> ModuleType:
    """Import ``run_tests.py`` without writing bytecode next to it."""
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("run_tests", SCRIPT)
    module: ModuleType = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    return module


def emit(
    name: str,
    code: int = 0,
    log: str | None = None
) -> str:
    """Return the command that prints the fixture ``name`` (from the project root) and exits with ``code``."""
    return f'"{PY}" emit.py {name} {code}' + (f" log={log}" if log else "")


class ProjectCase(unittest.TestCase):
    """A temporary project with the helper scripts, the fixtures and a ``CLAUDE.md`` written per test."""

    def setUp(self) -> None:
        self._tmp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory()
        self.root: Path = Path(self._tmp.name)
        for name, text in (("emit.py", EMIT), ("touch.py", TOUCH), ("spawn.py", SPAWN), ("beat.py", BEAT)):
            (self.root / name).write_text(text, encoding="utf-8")
        (self.root / "jest.txt").write_text(JEST, encoding="utf-8")
        for fixture in FIXTURES.iterdir():
            shutil.copyfile(fixture, self.root / fixture.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assert_no_escape(self, lines: list[str]) -> None:
        """Fail when any report line holds the ``ESC`` byte."""
        self.assertFalse([line for line in lines if "\x1b" in line], lines)

    def contract(self, **commands: str) -> None:
        """Write ``CLAUDE.md`` with ``## Project commands`` and the given keys (``step``, ``full``, ``output``)."""
        keys: dict[str, str] = {"step": "Tests (step)", "full": "Tests (full)", "output": "Tests output"}
        lines: list[str] = ["# Project", "", "## Project commands"]
        lines += [f"- {keys[key]}: {value}" for key, value in commands.items()]
        lines += ["- Base branch: develop", "", "## Other", "- Tests (full): ignored"]
        (self.root / "CLAUDE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def variant(
        self,
        name: str,
        old: str,
        new: str
    ) -> str:
        """Write ``variant.txt``: the fixture ``name`` with ``old`` replaced by ``new`` (``new`` empty drops it)."""
        text: str = (FIXTURES / name).read_text(encoding="utf-8")
        self.assertIn(old, text)
        (self.root / "variant.txt").write_text(text.replace(old, new), encoding="utf-8")
        return "variant.txt"

    def run_script(
        self,
        *args: str,
        env: dict[str, str] | None = None,
        cwd: str | None = None
    ) -> tuple[list[str], int]:
        """Run the script in the project (or in ``cwd``, the same folder spelled another way); return its output lines
        (UTF-8, at most 10) and its exit code."""
        result: subprocess.CompletedProcess[bytes] = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root if cwd is None else cwd,
            capture_output=True,
            env=os.environ.copy() if env is None else env,
            timeout=120
        )
        self.assertEqual(result.stderr, b"")
        lines: list[str] = result.stdout.decode("utf-8").splitlines()
        self.assertLessEqual(len(lines), 10, lines)
        return lines, result.returncode


class PytestTests(ProjectCase):
    """CA-1: pytest summaries, the ``total`` formula and the failures."""

    FAILURES: list[str] = [
        "- tests/test_sample.py::test_fail — tests/test_sample.py:15: assert 1 == 2",
        "- tests/test_sample.py::TestGroup::test_method_fail — tests/helpers.py:5: "
        "json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)",
        "- tests/test_sample.py::TestGroup::test_param[2] — tests/test_sample.py:53: AssertionError: n must be 1",
        "- tests/test_sample.py::test_error — tests/test_sample.py:20: RuntimeError: fixture boom",
    ]

    def test_quiet_green(self) -> None:
        self.contract(full=emit("pytest_q_pass.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('pytest_q_pass.txt')}",
            "Totals: 3 total, 0 failed, 0 errors, 0 skipped in 0.22s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)

    def test_quiet_with_failures_errors_and_rfe(self) -> None:
        self.contract(full=emit("pytest_q_fail.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('pytest_q_fail.txt', 1)}",
            "Totals: 10 total, 3 failed, 1 errors, 1 skipped in 0.23s",
            "Failures:",
            *self.FAILURES,
        ])
        self.assertEqual(code, 1)

    def test_verbose_leaves_out_deselected(self) -> None:
        self.contract(full=emit("pytest_verbose.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 10 total, 3 failed, 1 errors, 1 skipped in 0.27s")
        self.assertEqual(lines[2:], ["Failures:", *self.FAILURES])
        self.assertEqual(code, 1)

    def test_collection_error(self) -> None:
        self.contract(full=emit("pytest_collect.txt", 2))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 1 total, 0 failed, 1 errors, 0 skipped in 0.24s",
            "Failures:",
            "- tests/test_broken.py — tests/test_broken.py:1: ModuleNotFoundError: No module named 'missing_module_xyz'",
        ])
        self.assertEqual(code, 2)

    def test_at_most_five_failures(self) -> None:
        self.contract(full=emit("pytest_many.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 7 total, 7 failed, 0 errors, 0 skipped in 0.18s")
        self.assertEqual(lines[3:], [
            f"- tests/test_many.py::test_many[{n}] — tests/test_many.py:6: AssertionError: value {n}" for n in range(5)
        ])
        self.assertEqual(code, 1)


class UnittestTests(ProjectCase):
    """CA-2: unittest summaries and failures located in the project's last frame."""

    def test_ok(self) -> None:
        self.contract(full=emit("unittest_ok.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], ["Totals: 2 total, 0 failed, 0 errors, 0 skipped in 0.000s", "Failures: none"])
        self.assertEqual(code, 0)

    def test_ok_with_skipped(self) -> None:
        self.contract(full=emit("unittest_skip.txt"))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 2 total, 0 failed, 0 errors, 1 skipped in 0.000s")

    def test_failed(self) -> None:
        self.contract(step=emit("unittest_fail.txt", 1))
        lines, code = self.run_script("step", "tests/test_bad.py")
        self.assertEqual(lines, [
            f"Command: {emit('unittest_fail.txt', 1)} tests/test_bad.py",
            "Totals: 5 total, 1 failed, 2 errors, 1 skipped in 0.009s",
            "Failures:",
            "- tests/test_bad.py::BadCase.test_errors — tests/helpers.py:5: "
            "json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)",
            "- tests/test_bad.py::BadCase.test_stdlib_error — tests/test_bad.py:18: json.decoder.JSONDecodeError: "
            "Expecting property name enclosed in double quotes: line 1 column 2 (char 1)",
            "- tests/test_bad.py::BadCase.test_fails — tests/test_bad.py:12: "
            "AssertionError: '�and�' != 'nandu'",
        ])
        self.assertEqual(code, 1)


    def test_docstring_between_header_and_traceback(self) -> None:
        self.contract(full=emit("unittest_doc.txt", 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 2 total, 1 failed, 0 errors, 0 skipped in 0.003s",
            "Failures:",
            "- tests/test_doc.py::DocCase.test_documented — tests/test_doc.py:7: AssertionError: 1 != 2",
        ])

    def test_python_310_header(self) -> None:
        # Python 3.10 and earlier print "FAIL: test_x (mod.Case)": the real 3.14 header, without the method.
        text: str = (FIXTURES / "unittest_fail.txt").read_text(encoding="utf-8")
        (self.root / "old.txt").write_text(text.replace(".BadCase.test_fails)", ".BadCase)"), encoding="utf-8")
        self.contract(full=emit("old.txt", 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[-1], "- tests/test_bad.py::BadCase.test_fails — tests/test_bad.py:12: "
                                    "AssertionError: '�and�' != 'nandu'")


class GenericTests(ProjectCase):
    """CA-3: an unknown runner reports its exit code and its last lines."""

    def test_unknown_runner(self) -> None:
        self.contract(full=emit("jest.txt", 3))
        lines, code = self.run_script("full")
        self.assertEqual(lines[:3], [
            f"Command: {emit('jest.txt', 3)}",
            "Totals: not available (exit 3)",
            "Note: runner not recognized; last lines:",
        ])
        self.assertEqual(lines[-2:], ["Tests:       1 failed, 2 passed, 3 total", "Time:        1.2 s"])
        self.assertEqual(code, 3)


class AnsiTests(ProjectCase):
    """ANSI codes are removed before parsing and before reporting."""

    ANSI: str = (
        "\x1b[32mstarting\x1b[39m\n"
        "\x1b[1A\x1b[2KProgress: 1 of 2\n"
        "\x1b[2K\n"
        "\x1b[31mDone with errors\x1b[39m\n"
    )

    def test_generic_mode_without_escape(self) -> None:
        (self.root / "ansi.txt").write_text(self.ANSI, encoding="utf-8")
        self.contract(full=emit("ansi.txt", 3))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('ansi.txt', 3)}",
            "Totals: not available (exit 3)",
            "Note: runner not recognized; last lines:",
            "starting",
            "Progress: 1 of 2",
            "Done with errors",
        ])
        self.assertEqual(code, 3)

    def test_pytest_color_green(self) -> None:
        self.contract(full=emit("pytest_color_pass.txt"))
        lines, code = self.run_script("full")
        self.assert_no_escape(lines)
        self.assertEqual(lines[1:], ["Totals: 2 total, 0 failed, 0 errors, 0 skipped in 0.09s", "Failures: none"])
        self.assertEqual(code, 0)
        self.contract(full=emit("pytest_color_pass_plain.txt"))
        plain, _ = self.run_script("full")
        self.assertEqual(plain[1:], ["Totals: 2 total, 0 failed, 0 errors, 0 skipped in 0.08s", "Failures: none"])

    def test_pytest_color_failure(self) -> None:
        expected: list[str] = [
            "Failures:",
            "- tests/test_color.py::test_fail — tests/test_color.py:7: assert 1 == 2",
        ]
        self.contract(full=emit("pytest_color_fail.txt", 1))
        lines, code = self.run_script("full")
        self.assert_no_escape(lines)
        self.assertEqual(lines[1:], ["Totals: 2 total, 1 failed, 0 errors, 0 skipped in 0.34s", *expected])
        self.assertEqual(code, 1)
        self.contract(full=emit("pytest_color_fail_plain.txt", 1))
        plain, _ = self.run_script("full")
        self.assertEqual(plain[1:], ["Totals: 2 total, 1 failed, 0 errors, 0 skipped in 0.27s", *expected])


class KarmaTests(ProjectCase):
    """Karma summaries, its failures and lines that only look like them."""

    def test_green(self) -> None:
        self.contract(full=emit("karma_ok.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('karma_ok.txt')}",
            "Totals: 2 total, 0 failed, 0 errors, 0 skipped in 0.011s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)

    def test_failure(self) -> None:
        self.contract(full=emit("karma_fail.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 2 total, 1 failed, 0 errors, 0 skipped in 0.008s",
            "Failures:",
            "- tmp failing check fails on purpose — src/app/tmp-karma-capture/tmp-karma-fail.spec.ts:7: "
            "Expected 1 to be 2.",
        ])
        self.assertEqual(code, 1)

    def test_skipped(self) -> None:
        self.contract(full=emit("karma_skip.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], ["Totals: 2 total, 0 failed, 0 errors, 1 skipped in 0.008s", "Failures: none"])
        self.assertEqual(code, 0)

    def test_chain_with_unittest(self) -> None:
        first, second = emit("karma_ok.txt"), emit("unittest_ok.txt")
        self.contract(full=f"{first} && {second}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals:",
            f"- {first}: 2 total, 0 failed, 0 errors, 0 skipped in 0.011s",
            f"- {second}: 2 total, 0 failed, 0 errors, 0 skipped in 0.000s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)

    def test_without_total_line_is_generic(self) -> None:
        name: str = self.variant("karma_fail.txt", "{ESC}[31mTOTAL: 1 FAILED, 1 SUCCESS{ESC}[39m\n", "")
        self.contract(full=emit(name, 1))
        lines, code = self.run_script("full")
        self.assert_no_escape(lines)
        self.assertEqual(lines[1:3], ["Totals: not available (exit 1)", "Note: runner not recognized; last lines:"])
        self.assertEqual(lines[-1], "Chrome Headless 157.0.0.0 (Windows 10): Executed 2 of 2 (1 FAILED) "
                                    "(0.008 secs / 0.004 secs)")
        self.assertEqual(code, 1)

    def test_minutes_and_singular_seconds(self) -> None:
        # Karma 6.4.4, helper.formatTimeInterval: "<m> min(s) <s> sec(s)" from 60 s on, "sec" for exactly 1 s.
        for times, total in (("1 min 5.5 secs / 1 sec", "65.5s"), ("2 mins 0 secs / 1 min 59.9 secs", "120s"),
                             ("1 sec / 0.5 secs", "1s")):
            name: str = self.variant("karma_ok.txt", "0.011 secs / 0.002 secs", times)
            self.contract(full=emit(name))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[1], f"Totals: 2 total, 0 failed, 0 errors, 0 skipped in {total}", times)

    def test_failed_and_skipped(self) -> None:
        # Karma 6.4.4, BaseReporter.renderBrowser: " (<k> FAILED)" before " (skipped <s>)".
        name: str = self.variant("karma_fail.txt", "Executed 2 of 2{ESC}[31m (1 FAILED){ESC}[39m (0.008 secs",
                                 "Executed 2 of 3{ESC}[31m (1 FAILED){ESC}[39m (skipped 1) (0.008 secs")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 3 total, 1 failed, 0 errors, 1 skipped in 0.008s")

    def test_location_skips_node_modules(self) -> None:
        name: str = self.variant("karma_fail.txt",
                                 "\t    at UserContext.apply (src/app/tmp-karma-capture/tmp-karma-fail.spec.ts:7:15)\n", "")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[-1], "- tmp failing check fails on purpose — Expected 1 to be 2.")

    def test_location_skips_url_frames(self) -> None:
        frame: str = "\t    at UserContext.apply (src/app/tmp-karma-capture/tmp-karma-fail.spec.ts:7:15)\n"
        for url in ("http://localhost:9876/_karma_webpack_/main.js:123:45", "webpack:///./src/app/x.spec.ts:3:9"):
            name: str = self.variant("karma_fail.txt", frame, f"\t    at Object.check ({url})\n{frame}")
            self.contract(full=emit(name, 1))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[-1], "- tmp failing check fails on purpose — "
                                        "src/app/tmp-karma-capture/tmp-karma-fail.spec.ts:7: Expected 1 to be 2.", url)

    def test_lookalike_lines_are_not_karma(self) -> None:
        for lookalike in ("TOTAL: 3 tests", "Grand TOTAL: 2 SUCCESS", "TOTAL: 2 SUCCESS, 0 FAILED"):
            name: str = self.variant("karma_ok.txt", "TOTAL: 2 SUCCESS", lookalike)
            self.contract(full=emit(name))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[1], "Totals: not available (exit 0)", lookalike)


class FlutterTests(ProjectCase):
    """``release-2.2.0`` CA-4 to CA-7: ``flutter test`` summaries, its failures and lines that only look like them."""

    FAILURE: str = ("- test/tmp_capture/tmp_fail_test.dart::tmp capture fails on purpose — "
                    "test/tmp_capture/tmp_fail_test.dart:10: Expected: <2>")

    def test_green(self) -> None:
        """CA-4: ``+<p> ~<s>``, with the skipped test in the total and ``MM:SS`` in seconds."""
        self.contract(full=emit("flutter_ok.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('flutter_ok.txt')}",
            "Totals: 2 total, 0 failed, 0 errors, 1 skipped in 0s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)

    def test_minutes_and_seconds(self) -> None:
        """CA-4: the minutes have two digits or more (``80:05`` after an hour)."""
        for clock, seconds in (("05:17", "317s"), ("80:05", "4805s")):
            name: str = self.variant("flutter_ok.txt", "00:00 +1 ~1: All tests passed!",
                                     f"{clock} +1 ~1: All tests passed!")
            self.contract(full=emit(name))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[1], f"Totals: 2 total, 0 failed, 0 errors, 1 skipped in {seconds}", clock)

    def test_all_skipped(self) -> None:
        """CA-4: ``+0 ~<s>: All tests skipped.`` is a green summary (measured in Flutter 3.44.0)."""
        self.contract(full=emit("flutter_skip.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], ["Totals: 2 total, 0 failed, 0 errors, 2 skipped in 0s", "Failures: none"])
        self.assertEqual(code, 0)

    def test_failure(self) -> None:
        """CA-5: ``+<p> ~<s> -<f>``, and the failing test with its file, its frame in the project and its error."""
        self.contract(full=emit("flutter_fail.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], ["Totals: 4 total, 1 failed, 0 errors, 1 skipped in 0s", "Failures:", self.FAILURE])
        self.assertEqual(code, 1)

    def test_failure_of_a_single_file(self) -> None:
        """CA-5: with one file, ``flutter test`` does not print its path before the test; the frame gives it."""
        name: str = self.variant("flutter_fail.txt", "{ROOT}/test/tmp_capture/tmp_fail_test.dart: tmp capture fails on "
                                 "purpose [E]", "tmp capture fails on purpose [E]")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[-1], self.FAILURE)

    def test_failure_without_a_frame_in_the_project(self) -> None:
        """CA-5: frames of ``package:`` and ``dart:`` are not locations."""
        name: str = self.variant("flutter_fail.txt", "  test\\tmp_capture\\tmp_fail_test.dart 10:7            "
                                 "main.<fn>.<fn>\n", "")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[-1], "- test/tmp_capture/tmp_fail_test.dart::tmp capture fails on purpose — Expected: <2>")

    def test_test_name_with_dart_and_colon(self) -> None:
        """CA-5: with one file, a name holding ``.dart: `` is not read as a file unless it starts with an absolute
        path, as ``flutter test`` prints it."""
        for test in ("parses config.dart: empty", "parses lib/config.dart: empty"):
            name: str = self.variant("flutter_fail.txt", "{ROOT}/test/tmp_capture/tmp_fail_test.dart: tmp capture fails "
                                     "on purpose [E]", f"{test} [E]")
            self.contract(full=emit(name, 1))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[-1], f"- test/tmp_capture/tmp_fail_test.dart::{test} — "
                                        "test/tmp_capture/tmp_fail_test.dart:10: Expected: <2>", test)

    def test_file_that_does_not_load(self) -> None:
        """CA-6: a file that does not compile is one error, not a failed test, and the failure names it."""
        self.contract(full=emit("flutter_load.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 3 total, 0 failed, 1 errors, 1 skipped in 0s",
            "Failures:",
            "- loading test/tmp_capture/tmp_load_test.dart — test/tmp_capture/tmp_load_test.dart:5: "
            "Error: A value of type 'String' can't be assigned to a variable of type 'int'.",
        ])
        self.assertEqual(code, 1)

    def test_test_named_loading_is_a_failure(self) -> None:
        """CA-6: with one file, a failing test whose name starts with ``loading `` is a failed test, not a file that
        did not load."""
        name: str = self.variant("flutter_fail.txt", "{ROOT}/test/tmp_capture/tmp_fail_test.dart: tmp capture fails on "
                                 "purpose [E]", "loading spinner shows [E]")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 4 total, 1 failed, 0 errors, 1 skipped in 0s",
            "Failures:",
            "- test/tmp_capture/tmp_fail_test.dart::loading spinner shows — "
            "test/tmp_capture/tmp_fail_test.dart:10: Expected: <2>",
        ])

    def test_two_files_that_do_not_load_in_a_row(self) -> None:
        """CA-6: each file takes the compile error of its own block, not the one of the file before it."""
        text: str = (FIXTURES / "flutter_load.txt").read_text(encoding="utf-8")
        second: str = (
            "00:00 +0 -2: loading {ROOT}/test/tmp_capture/tmp_other_test.dart [E]\n"
            '  Failed to load "{ROOT}/test/tmp_capture/tmp_other_test.dart":\n'
            "  Compilation failed for testPath={ROOT}/test/tmp_capture/tmp_other_test.dart: "
            "test/tmp_capture/tmp_other_test.dart:9:3: Error: Expected ';' after this.\n"
        )
        passes: str = "00:00 +0 -1: {ROOT}/test/tmp_capture/tmp_ok_test.dart: tmp capture passes\n"
        self.assertIn(passes, text)
        text = text.replace(passes, second + passes)
        text = text.replace("+1 ~1 -1: Some tests failed.", "+1 ~1 -2: Some tests failed.")
        (self.root / "variant.txt").write_text(text, encoding="utf-8")
        self.contract(full=emit("variant.txt", 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 4 total, 0 failed, 2 errors, 1 skipped in 0s",
            "Failures:",
            "- loading test/tmp_capture/tmp_load_test.dart — test/tmp_capture/tmp_load_test.dart:5: "
            "Error: A value of type 'String' can't be assigned to a variable of type 'int'.",
            "- loading test/tmp_capture/tmp_other_test.dart — test/tmp_capture/tmp_other_test.dart:9: "
            "Error: Expected ';' after this.",
        ])

    def test_lookalike_lines_are_not_flutter(self) -> None:
        """CA-7: a progress line, a summary without time or with a one-digit minute, and other endings."""
        for lookalike in ("00:01 +3: tmp capture passes", "+1 ~1: All tests passed!", "+3 -1: Some tests failed.",
                          "0:00 +1 ~1: All tests passed!", "00:00 +1 ~1: All tests passed",
                          "00:00 +1 ~1: Some tests passed!"):
            name: str = self.variant("flutter_ok.txt", "00:00 +1 ~1: All tests passed!", lookalike)
            self.contract(full=emit(name))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[1], "Totals: not available (exit 0)", lookalike)


class VitestTests(ProjectCase):
    """``release-2.2.0`` CA-9 to CA-12: Vitest summaries, its failures and lines that only look like them."""

    FAILURE: str = ("- tests/tmp-capture/fail.test.ts > tmp capture > fails on purpose — "
                    "tests/tmp-capture/fail.test.ts:9: AssertionError: expected 1 to be 2 // Object.is equality")

    def test_green(self) -> None:
        """CA-9: the total in brackets of ``Tests``, skipped + todo, and the first value of ``Duration``."""
        self.contract(full=emit("vitest_ok.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('vitest_ok.txt')}",
            "Totals: 3 total, 0 failed, 0 errors, 2 skipped in 1.67s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)

    def test_failure(self) -> None:
        """CA-10: the failing test, its first location in the project and its error; ``Duration`` in ``ms``."""
        self.contract(full=emit("vitest_fail.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 5 total, 1 failed, 0 errors, 2 skipped in 985ms",
            "Failures:",
            self.FAILURE,
        ])
        self.assertEqual(code, 1)

    def test_location_skips_node_modules(self) -> None:
        """CA-10: a location in ``node_modules`` is not the test's."""
        name: str = self.variant("vitest_fail.txt", " ❯ tests/tmp-capture/fail.test.ts:9:15\n",
                                 " ❯ node_modules/@vitest/expect/dist/index.js:1:1\n")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[-1], "- tests/tmp-capture/fail.test.ts > tmp capture > fails on purpose — "
                                    "AssertionError: expected 1 to be 2 // Object.is equality")

    def test_frame_with_a_function_name(self) -> None:
        """CA-10: ``❯ <function> <path>:<line>:<col>`` gives ``<path>``, not ``<function> <path>`` (measured in
        Vitest 5.1.1)."""
        self.contract(full=emit("vitest_frame.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 1 total, 1 failed, 0 errors, 0 skipped in 1.80s",
            "Failures:",
            "- tests/tmp-capture/frame.test.ts > tmp capture > calls a helper that throws — "
            "tests/tmp-capture/helper.ts:2: Error: boom from helper",
        ])
        self.assertEqual(code, 1)

    def test_file_without_suite(self) -> None:
        """CA-11: ``Tests  no tests`` and a file that ran no test: one error, and the failure names the file."""
        self.contract(full=emit("vitest_nosuite.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:3], ["Totals: 0 total, 0 failed, 1 errors, 0 skipped in 795ms", "Failures:"])
        error: str = "- tests/tmp-capture/nosuite.test.ts — Error: No test suite found in file "
        self.assertTrue(lines[3].startswith(error), lines)
        self.assertEqual(len(lines), 4)
        self.assertNotEqual(code, 0)

    def test_unhandled_errors(self) -> None:
        """CA-11: ``Errors  <n> error(s)``: Vitest exits with 1 though every test passed; each one is an error and
        the command failed, so a chain stops there (measured in Vitest 5.1.1)."""
        self.contract(full=emit("vitest_unhandled.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], ["Totals: 1 total, 0 failed, 1 errors, 0 skipped in 909ms", "Failures: none"])
        self.assertEqual(code, 1)
        first, second = emit("vitest_unhandled.txt", 1), emit("unittest_ok.txt")
        self.contract(full=f"{first} && {second}")
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1:4], [
            "Totals:",
            f"- {first}: 1 total, 0 failed, 1 errors, 0 skipped in 909ms",
            f"- {second}: not run ({first} failed)",
        ])

    def test_file_without_suite_in_a_project(self) -> None:
        """CA-11: with Vitest ``projects``, the header starts with ``|<project>| `` and the file still counts."""
        name: str = self.variant("vitest_nosuite.txt", " FAIL  tests/tmp-capture/nosuite.test.ts [",
                                 " FAIL  |web| tests/tmp-capture/nosuite.test.ts [")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 0 total, 0 failed, 1 errors, 0 skipped in 795ms")

    def test_type_errors_and_errors_before_duration(self) -> None:
        """CA-11: ``Type Errors`` and ``Errors`` between ``Tests`` and ``Duration`` keep the summary."""
        tests: str = "      Tests  1 passed | 1 skipped | 1 todo (3)\n"
        name: str = self.variant("vitest_ok.txt", tests, tests + " Type Errors  no errors\n     Errors  1 error\n")
        self.contract(full=emit(name, 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 3 total, 0 failed, 1 errors, 2 skipped in 1.67s")

    def test_lookalike_lines_are_not_vitest(self) -> None:
        """CA-12: ``Tests`` without its total, ``Test Files`` alone, and ``Tests`` without ``Test Files`` before it."""
        tests: str = "      Tests  1 passed | 1 skipped | 1 todo (3)\n"
        for old, new in ((tests, "      Tests  3 passed\n"), (tests, ""), (" Test Files  1 passed (1)\n", "")):
            name: str = self.variant("vitest_ok.txt", old, new)
            self.contract(full=emit(name))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[1], "Totals: not available (exit 0)", (old, new))


class PlaywrightTests(ProjectCase):
    """``release-2.2.0`` CA-13 to CA-17: Playwright summaries (``list`` reporter), its failures, the flaky note and
    chains with Vitest."""

    def test_green(self) -> None:
        """CA-13: the sum of the counts, the skipped ones and the time of ``passed (<t>)`` in seconds."""
        self.contract(full=emit("playwright_ok.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            f"Command: {emit('playwright_ok.txt')}",
            "Totals: 2 total, 0 failed, 0 errors, 1 skipped in 5.9s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)

    def test_time_units(self) -> None:
        """CA-13: ``ms``, ``s``, ``m`` and ``h`` in seconds."""
        for time, seconds in (("950ms", "0.95s"), ("1.4m", "84s"), ("1h", "3600s")):
            name: str = self.variant("playwright_ok.txt", "1 passed (5.9s)", f"1 passed ({time})")
            self.contract(full=emit(name))
            lines, _ = self.run_script("full")
            self.assertEqual(lines[1], f"Totals: 2 total, 0 failed, 0 errors, 1 skipped in {seconds}", time)

    def test_failure(self) -> None:
        """CA-14: the test's title and ``<spec>:<line>`` (its frame in the project), with its first error line."""
        self.contract(full=emit("playwright_fail.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 2 total, 1 failed, 0 errors, 0 skipped in 1.5s",
            "Failures:",
            "- tests/tmp-pw/fail.spec.ts::tmp capture › fails on purpose — tests/tmp-pw/fail.spec.ts:11: "
            "Error: expect(received).toBe(expected) // Object.is equality",
        ])
        self.assertEqual(code, 1)

    def test_spec_under_test_dir(self) -> None:
        """CA-14: with ``testDir: './e2e'``, Playwright 1.65.1 still prints the spec relative to the project root, so
        the test and its frame name the same file (measured)."""
        self.contract(full=emit("playwright_testdir.txt", 1))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 2 total, 1 failed, 0 errors, 0 skipped in 1.9s",
            "Failures:",
            "- tests/tmp-pw/e2e/login.spec.ts::tmp capture › fails on purpose — tests/tmp-pw/e2e/login.spec.ts:11: "
            "Error: expect(received).toBe(expected) // Object.is equality",
        ])

    def test_flaky(self) -> None:
        """CA-15: a flaky test counts as passed and adds the note."""
        self.contract(full=emit("playwright_flaky.txt"))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals: 2 total, 0 failed, 0 errors, 0 skipped in 1.4s",
            "Failures: none",
            "Note: 1 flaky (passed on retry)",
        ])
        self.assertEqual(code, 0)

    def test_flaky_note_joins_another_note(self) -> None:
        """CA-15: the flaky note is joined with ``; `` to another note."""
        parts: list[str] = [emit("unittest_ok.txt")] * 6 + [emit("playwright_flaky.txt")]
        self.contract(full=" && ".join(parts))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[-1], "Note: per-command totals not available; 1 flaky (passed on retry)")

    def test_no_test_passed(self) -> None:
        """CA-16: without ``passed (<t>)``, ``did not run`` is skipped and the time is the one the script measured."""
        self.contract(full=emit("playwright_stop.txt", 1))
        lines, code = self.run_script("full")
        self.assertRegex(lines[1], r"^Totals: 3 total, 1 failed, 0 errors, 2 skipped in \d+\.\ds$")
        self.assertEqual(lines[2:], [
            "Failures:",
            "- tests/tmp-pw/stop.spec.ts::tmp capture › fails first — tests/tmp-pw/stop.spec.ts:8: "
            "Error: expect(received).toBe(expected) // Object.is equality",
        ])
        self.assertEqual(code, 1)

    def test_interrupted(self) -> None:
        """CA-16: ``interrupted`` counts as failed, and its list goes to ``Failures:``."""
        name: str = self.variant("playwright_fail.txt", "  1 failed\n", "  1 interrupted\n")
        self.contract(full=emit(name, 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:3], ["Totals: 2 total, 1 failed, 0 errors, 0 skipped in 1.5s", "Failures:"])
        self.assertTrue(lines[3].startswith("- tests/tmp-pw/fail.spec.ts::tmp capture › fails on purpose — "), lines)
        self.assertEqual(code, 1)

    def test_errors_outside_tests(self) -> None:
        """CA-16: ``<n> error was not a part of any test`` (a ``globalTeardown`` that throws) is an error and the
        command failed, though every test passed (measured in Playwright 1.65.1)."""
        self.contract(full=emit("playwright_teardown.txt", 1))
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], ["Totals: 1 total, 0 failed, 1 errors, 0 skipped in 1s", "Failures: none"])
        self.assertEqual(code, 1)
        second: str = emit("unittest_ok.txt")
        self.contract(full=f"{emit('playwright_teardown.txt', 1)} && {second}")
        lines, _ = self.run_script("full")
        self.assertEqual(lines[3], f"- {second}: not run ({emit('playwright_teardown.txt', 1)} failed)")

    def test_counts_without_running_line_are_not_playwright(self) -> None:
        """CA-16: the count block only counts after ``Running <n> tests using <w> workers``."""
        name: str = self.variant("playwright_ok.txt", "Running 2 tests using 1 worker\n", "")
        self.contract(full=emit(name))
        lines, _ = self.run_script("full")
        self.assertEqual(lines[1], "Totals: not available (exit 0)")

    def test_chain_with_vitest(self) -> None:
        """CA-17: one row per command; with Vitest red, Playwright is ``not run``; in a chain, a Playwright run
        without ``passed (<t>)`` has no time (CA-16)."""
        vitest, playwright = emit("vitest_ok.txt"), emit("playwright_ok.txt")
        self.contract(full=f"{vitest} && {playwright}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:], [
            "Totals:",
            f"- {vitest}: 3 total, 0 failed, 0 errors, 2 skipped in 1.67s",
            f"- {playwright}: 2 total, 0 failed, 0 errors, 1 skipped in 5.9s",
            "Failures: none",
        ])
        self.assertEqual(code, 0)
        red: str = emit("vitest_fail.txt", 1)
        self.contract(full=f"{red} && {playwright}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:4], [
            "Totals:",
            f"- {red}: 5 total, 1 failed, 0 errors, 2 skipped in 985ms",
            f"- {playwright}: not run ({red} failed)",
        ])
        self.assertEqual(code, 1)
        stop: str = emit("playwright_stop.txt", 1)
        self.contract(full=f"{vitest} && {stop}")
        lines, _ = self.run_script("full")
        self.assertEqual(lines[3], f"- {stop}: 3 total, 1 failed, 0 errors, 2 skipped in n/a")


class ChainTests(ProjectCase):
    """CA-4: a ``&&`` value runs once, with one total per command."""

    def test_second_command_fails(self) -> None:
        first, second = emit("unittest_ok.txt", 0, "calls.log"), emit("unittest_fail.txt", 1, "calls.log")
        self.contract(full=f"{first} && {second}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:4], [
            "Totals:",
            f"- {first}: 2 total, 0 failed, 0 errors, 0 skipped in 0.000s",
            f"- {second}: 5 total, 1 failed, 2 errors, 1 skipped in 0.009s",
        ])
        self.assertEqual(lines[4], "Failures:")
        self.assertTrue(lines[5].startswith("- tests/test_bad.py::BadCase.test_errors — "), lines)
        self.assertEqual(code, 1)
        calls: list[str] = (self.root / "calls.log").read_text(encoding="utf-8").splitlines()
        self.assertEqual(calls, ["unittest_ok.txt", "unittest_fail.txt"])

    def test_first_command_fails(self) -> None:
        first, second = emit("unittest_fail.txt", 1), emit("unittest_ok.txt")
        self.contract(full=f"{first} && {second}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:4], [
            "Totals:",
            f"- {first}: 5 total, 1 failed, 2 errors, 1 skipped in 0.009s",
            f"- {second}: not run ({first} failed)",
        ])
        self.assertEqual(code, 1)

    def test_command_fails_without_summary(self) -> None:
        first, second, third = emit("unittest_ok.txt"), emit("jest.txt", 2), emit("unittest_skip.txt")
        self.contract(full=f"{first} && {second} && {third}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:5], [
            "Totals:",
            f"- {first}: 2 total, 0 failed, 0 errors, 0 skipped in 0.000s",
            f"- {second}: not available (exit 2)",
            f"- {third}: not run ({second} failed)",
        ])
        self.assertEqual(code, 2)

    def test_failed_status_without_failures(self) -> None:
        first, second = emit("pytest_none.txt", 5), emit("unittest_ok.txt")
        self.contract(full=f"{first} && {second}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:4], [
            "Totals:",
            f"- {first}: 0 total, 0 failed, 0 errors, 0 skipped in 0.01s",
            f"- {second}: not run ({first} failed)",
        ])
        self.assertEqual(code, 5)

    def test_more_than_six_commands(self) -> None:
        self.contract(full=" && ".join([emit("unittest_ok.txt")] * 8))
        lines, code = self.run_script("full")
        self.assertRegex(lines[1], r"^Totals: 16 total, 0 failed, 0 errors, 0 skipped in [0-9.]+s$")
        self.assertEqual(lines[2:], ["Failures: none", "Note: per-command totals not available"])
        self.assertEqual(code, 0)

    def test_six_commands_keep_one_failure(self) -> None:
        self.contract(full=" && ".join([emit("unittest_ok.txt")] * 5 + [emit("unittest_fail.txt", 1)]))
        lines, code = self.run_script("full")
        self.assertEqual(len(lines), 10)
        self.assertEqual(lines[8], "Failures:")
        self.assertTrue(lines[9].startswith("- tests/test_bad.py::BadCase.test_errors — "), lines)
        self.assertEqual(code, 1)

    def test_summaries_do_not_match_commands(self) -> None:
        first, second = emit("unittest_ok.txt"), emit("jest.txt")
        self.contract(full=f"{first} && {second}")
        lines, code = self.run_script("full")
        self.assertRegex(lines[1], r"^Totals: 2 total, 0 failed, 0 errors, 0 skipped in [0-9.]+s$")
        self.assertEqual(lines[-1], "Note: per-command totals not available")
        self.assertEqual(code, 0)

    def test_no_summary_at_all_is_generic(self) -> None:
        self.contract(full=f"{emit('jest.txt')} && {emit('jest.txt', 4)}")
        lines, code = self.run_script("full")
        self.assertEqual(lines[1:3], ["Totals: not available (exit 4)", "Note: runner not recognized; last lines:"])
        self.assertEqual(code, 4)


class TimeoutTests(ProjectCase):
    """CA-5: the script's own timeout kills the whole process tree."""

    def read_beat(self) -> str:
        """Return the heartbeat counter of the grandchild (empty when it is not there yet)."""
        try:
            return (self.root / "beat.txt").read_text(encoding="utf-8")
        except OSError:
            return ""

    def test_timeout_kills_the_tree(self) -> None:
        self.contract(full=f'"{PY}" spawn.py')
        start: float = time.monotonic()
        lines, code = self.run_script("full", "--timeout", "2")
        self.assertLess(time.monotonic() - start, 30)
        self.assertEqual(lines[1], "Totals: timeout after 2 s")
        self.assertEqual(code, 124)
        self.assertNotEqual(self.read_beat(), "", "the grandchild never started")
        before: str = self.read_beat()
        time.sleep(1.0)
        self.assertEqual(self.read_beat(), before, "the grandchild is still alive")

    def test_timeout_with_more_summaries_than_commands(self) -> None:
        three: bytes = (FIXTURES / "unittest_ok.txt").read_bytes() * 3
        (self.root / "three.txt").write_bytes(three)
        self.contract(full=f'{emit("three.txt")} && "{PY}" spawn.py')
        lines, code = self.run_script("full", "--timeout", "2")
        self.assertEqual(lines[-1], "Note: per-command totals not available; timeout after 2 s")
        self.assertEqual(code, 124)

    def test_default_timeout(self) -> None:
        self.assertEqual(load_module().DEFAULT_TIMEOUT, 570)

    def test_invalid_timeout(self) -> None:
        self.contract(full=emit("unittest_ok.txt"))
        for value in ("0", "abc", "²"):
            lines, code = self.run_script("full", "--timeout", value)
            self.assertEqual(lines, [f"Invalid timeout: {value}"])
            self.assertEqual(code, 2)


class ContractTests(ProjectCase):
    """CA-6: a missing section or key runs nothing; ``none`` is not an error."""

    def test_missing_file_or_section(self) -> None:
        lines, code = self.run_script("full")
        self.assertEqual(lines, [
            'Missing: "## Project commands" section in CLAUDE.md',
            "Proposed line: - Tests (full): <command>",
        ])
        self.assertEqual(code, 2)
        (self.root / "CLAUDE.md").write_text("# Project\n\n## Other\n- Tests (full): x\n", encoding="utf-8")
        self.assertEqual(self.run_script("full"), (lines, 2))

    def test_missing_key(self) -> None:
        self.contract(full=f'"{PY}" touch.py')
        lines, code = self.run_script("step", "tests/test_a.py")
        self.assertEqual(lines, [
            'Missing: key "Tests (step)" in CLAUDE.md',
            "Proposed line: - Tests (step): <command>",
        ])
        self.assertEqual(code, 2)
        self.assertFalse((self.root / "ran.txt").exists())

    def test_none(self) -> None:
        self.contract(full="none")
        lines, code = self.run_script("full")
        self.assertEqual(lines, ['The project has no "Tests (full)" command (declared as none).'])
        self.assertEqual(code, 0)


class StepPathsTests(ProjectCase):
    """CA-7: ``step`` needs valid paths and runs nothing without them."""

    def test_step_without_paths(self) -> None:
        self.contract(step=f'"{PY}" touch.py')
        lines, code = self.run_script("step")
        self.assertEqual(lines, ['Mode "step" needs paths, modules or test ids; none given.'])
        self.assertEqual(code, 2)
        self.assertFalse((self.root / "ran.txt").exists())

    def test_invalid_paths(self) -> None:
        self.contract(step=f'"{PY}" touch.py')
        for token in ("a;b", "$HOME", "a|b", "-k"):
            lines, code = self.run_script("step", "tests/test_a.py", token)
            self.assertEqual(lines, [f"Invalid path: {token}"])
            self.assertEqual(code, 2)
        self.assertFalse((self.root / "ran.txt").exists())

    def test_valid_ids(self) -> None:
        self.contract(step=emit("unittest_ok.txt"))
        lines, code = self.run_script("step", "tests/test_a.py::Case::test_b[1-2]", "pkg.mod.Case.test_c")
        self.assertEqual(lines[0], f"Command: {emit('unittest_ok.txt')} tests/test_a.py::Case::test_b[1-2] "
                                   "pkg.mod.Case.test_c")
        self.assertEqual(code, 0)


class OutputTests(ProjectCase):
    """CA-8: invalid UTF-8 and long outputs give a short report and leave no files."""

    def test_invalid_utf8_and_long_output(self) -> None:
        data: bytes = b"\xff\xfe broken\n" + "ñandú ≠ 1\n".encode("utf-8")
        data += b"".join(b"line %d\n" % n for n in range(1500))
        data += (FIXTURES / "unittest_ok.txt").read_bytes()
        (self.root / "big.bin").write_bytes(data)
        self.contract(full=emit("big.bin"))
        before: set[str] = {path.name for path in self.root.iterdir()}
        lines, code = self.run_script("full")
        self.assertEqual(lines[1], "Totals: 2 total, 0 failed, 0 errors, 0 skipped in 0.000s")
        self.assertEqual(code, 0)
        self.assertEqual({path.name for path in self.root.iterdir()}, before)


class ShellTests(unittest.TestCase):
    """CA-9: the shell is the one Claude Code's Bash uses, never WSL's ``bash`` from the ``PATH``."""

    def setUp(self) -> None:
        self.module: ModuleType = load_module()
        self._tmp: tempfile.TemporaryDirectory[str] = tempfile.TemporaryDirectory()
        self.root: Path = Path(self._tmp.name)
        self.windir: Path = self.root / "Windows"
        self.wsl: Path = self.file("Windows/System32/bash.exe")
        self.git_bash: Path = self.file("Git/bin/bash.exe")
        self.shell: Path = self.file("Git/usr/bin/bash.exe")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def file(self, name: str) -> Path:
        """Create an empty file ``name`` under the temporary directory and return its path."""
        path: Path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
        return path

    def choose(self, **env: str) -> str | None:
        """Return the shell chosen on Windows for ``env`` (with the fake ``SystemRoot``)."""
        return self.module.choose_shell({"SystemRoot": str(self.windir), **env}, windows=True)

    def test_git_bash_path_first(self) -> None:
        self.assertEqual(self.choose(CLAUDE_CODE_GIT_BASH_PATH=str(self.git_bash), SHELL=str(self.shell)),
                         str(self.git_bash))

    def test_git_bash_path_ignored_when_invalid(self) -> None:
        zsh: Path = self.file("Git/bin/zsh.exe")
        for value in (str(zsh), str(self.root / "missing" / "bash.exe"), str(self.wsl)):
            self.assertEqual(self.choose(CLAUDE_CODE_GIT_BASH_PATH=value, SHELL=str(self.shell)), str(self.shell))

    def test_shell_must_exist_be_absolute_and_not_wsl(self) -> None:
        for value in (str(self.root / "missing" / "bash"), "bash.exe", str(self.wsl)):
            self.assertIsNone(self.choose(SHELL=value, PATH=str(self.wsl.parent)))

    def test_never_from_path(self) -> None:
        self.assertIsNone(self.choose(PATH=os.pathsep.join([str(self.wsl.parent), str(self.git_bash.parent)])))

    def test_bash_from_git_cmd(self) -> None:
        """``release-2.2.0`` CA-2: ``<Git>\\cmd\\git.exe`` gives ``<Git>\\bin\\bash.exe``."""
        git: Path = self.file("Git/cmd/git.exe")
        self.assertEqual(self.choose(PATH=os.pathsep.join([str(self.wsl.parent), str(git.parent)])),
                         str(self.git_bash))

    def test_bash_from_git_mingw64(self) -> None:
        """``release-2.2.0`` CA-2: ``<Git>\\mingw64\\bin\\git.exe`` gives ``<Git>\\bin\\bash.exe``."""
        git: Path = self.file("Git/mingw64/bin/git.exe")
        self.assertEqual(self.choose(PATH=str(git.parent)), str(self.git_bash))

    def test_variables_win_over_git(self) -> None:
        """``release-2.2.0`` CA-3: ``CLAUDE_CODE_GIT_BASH_PATH`` and ``SHELL`` keep their order, before ``git``."""
        git: Path = self.file("Git/cmd/git.exe")
        other: Path = self.file("Other/bin/bash.exe")
        self.assertEqual(self.choose(CLAUDE_CODE_GIT_BASH_PATH=str(other), PATH=str(git.parent)), str(other))
        self.assertEqual(self.choose(SHELL=str(other), PATH=str(git.parent)), str(other))

    def test_bash_from_git_must_exist(self) -> None:
        """``release-2.2.0`` CA-3: a ``git`` without ``bin\\bash.exe`` next to it gives no shell."""
        git: Path = self.file("NoBash/cmd/git.exe")
        self.assertIsNone(self.choose(PATH=str(git.parent)))

    def test_bash_from_git_unknown_layout(self) -> None:
        """``release-2.2.0`` CA-3: a ``git.exe`` outside ``cmd`` or ``mingw64\\bin`` gives no shell, even with a
        ``bash.exe`` beside it (that would be ``bash`` from the ``PATH``)."""
        git: Path = self.file("Git/bin/git.exe")
        self.assertIsNone(self.choose(PATH=str(git.parent)))

    def test_bash_from_git_not_in_system_folders(self) -> None:
        """``release-2.2.0`` CA-3: the derived ``bash.exe`` goes through the same exclusions (``WindowsApps``, and
        ``System32`` and the rest through ``_system_shell``)."""
        apps: Path = self.file("WindowsApps/Git/cmd/git.exe")
        self.file("WindowsApps/Git/bin/bash.exe")
        self.assertIsNone(self.choose(PATH=str(apps.parent)))
        git: Path = self.file("Git/cmd/git.exe")
        original = self.module._system_shell
        self.module._system_shell = lambda path, env: path == self.git_bash or original(path, env)
        try:
            self.assertIsNone(self.choose(PATH=str(git.parent)))
        finally:
            self.module._system_shell = original

    def test_upper_drive(self) -> None:
        """``release-2.2.0`` CA-1 on any system: only a lowercase drive letter changes."""
        self.assertEqual(str(self.module.upper_drive(Path("c:/x/y"))), str(Path("C:/x/y")))
        for path in (Path("C:/x"), Path("/home/x"), Path("//server/share/x"), Path("relative/x")):
            self.assertEqual(self.module.upper_drive(path), path)

    def test_posix(self) -> None:
        self.assertEqual(self.module.choose_shell({"SHELL": str(self.shell)}, windows=False), str(self.shell))
        self.assertEqual(self.module.choose_shell({}, windows=False), "/bin/sh")


@unittest.skipUnless(os.name == "nt", "Windows only")
class WindowsShellTests(ProjectCase):
    """CA-9 on a real Windows: Git Bash runs the command, and without it the script stops."""

    def test_runs_in_git_bash(self) -> None:
        self.contract(full="uname -s")
        lines, code = self.run_script("full")
        self.assertEqual(code, 0)
        self.assertRegex("\n".join(lines[3:]), r"MINGW|MSYS")

    @staticmethod
    def without_shell_variables() -> dict[str, str]:
        """Return the environment without ``SHELL`` and ``CLAUDE_CODE_GIT_BASH_PATH``."""
        return {
            key: value for key, value in os.environ.items() if key.upper() not in ("SHELL", "CLAUDE_CODE_GIT_BASH_PATH")
        }

    def test_shell_not_found(self) -> None:
        """Also ``release-2.2.0`` CA-3: without the variables and without ``git`` in the ``PATH``."""
        self.contract(full=f'"{PY}" touch.py')
        env: dict[str, str] = self.without_shell_variables()
        env["PATH"] = os.pathsep.join(
            folder for folder in env.get("PATH", "").split(os.pathsep) if not (Path(folder) / "git.exe").is_file()
        )
        lines, code = self.run_script("full", env=env)
        self.assertEqual(lines, ["shell not found"])
        self.assertEqual(code, 2)
        self.assertFalse((self.root / "ran.txt").exists())

    @unittest.skipUnless(Path(load_module().git_bash(dict(os.environ)) or "missing").is_file(),
                         "the first git.exe of the PATH is not a Git for Windows with bin\\bash.exe")
    def test_git_bash_from_git(self) -> None:
        """``release-2.2.0`` CA-2: without the variables, the ``bash.exe`` of the ``git`` in the ``PATH`` runs it."""
        self.contract(full="uname -s")
        lines, code = self.run_script("full", env=self.without_shell_variables())
        self.assertEqual(code, 0, lines)
        self.assertRegex("\n".join(lines[3:]), r"MINGW|MSYS")

    def lowercase_root(self) -> str:
        """Return the project root with its drive letter in lowercase (``c:\\...``)."""
        text: str = str(self.root)
        self.assertRegex(text, r"^[A-Za-z]:\\")
        return text[0].lower() + text[1:]

    def test_runs_with_uppercase_drive(self) -> None:
        """``release-2.2.0`` CA-1: from ``c:\\...``, the command runs in ``C:\\...``."""
        self.contract(full=f'"{PY}" -c "import os; print(os.getcwd())"')
        lines, code = self.run_script("full", cwd=self.lowercase_root())
        self.assertEqual(code, 0)
        printed: str = lines[-1]
        self.assertEqual(printed[0], printed[0].upper(), lines)
        self.assertEqual(printed.lower(), str(self.root).lower())

    def test_failures_relative_with_lowercase_drive(self) -> None:
        """``release-2.2.0`` CA-1: the failures of a pytest fixture keep their paths relative to the root."""
        self.contract(full=emit("pytest_q_fail.txt", 1))
        expected: tuple[list[str], int] = self.run_script("full")
        self.assertIn("- tests/test_sample.py::test_fail — tests/test_sample.py:15: assert 1 == 2", expected[0])
        self.assertEqual(self.run_script("full", cwd=self.lowercase_root()), expected)


class RetiredKeyTests(ProjectCase):
    """CA-10: ``Tests output`` is ignored without an error."""

    def test_tests_output_is_ignored(self) -> None:
        self.contract(full=emit("pytest_q_fail.txt", 1))
        without: tuple[list[str], int] = self.run_script("full")
        self.contract(full=emit("pytest_q_fail.txt", 1), output="tail -n 50")
        self.assertEqual(self.run_script("full"), without)


if __name__ == "__main__":
    unittest.main()
