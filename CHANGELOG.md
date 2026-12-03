# Changelog

Changes to the `stepwise` plugin. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [SemVer](https://semver.org/) with the [versioning rule](plugins/stepwise/README.md#versioning).

## [Unreleased]

## [2.2.0] - 2026-12-03

### Added
- **`scripts/run_tests.py` reads `flutter test`, Vitest (default reporter) and Playwright (`list` reporter) summaries**, so `Totals:` and `Failures:` are filled instead of generic mode. Flutter: `<MM:SS> +<p> ~<s> -<f>: All tests passed! | All tests skipped. | Some tests failed.`, and a file that doesn't load (`loading <absolute path>.dart`) is an error. Vitest: the `Tests  <counts> (<total>)` line after `Test Files`, `todo` as skipped, a file without a suite and each unhandled error (`Errors  <n>`) as errors, the first value of `Duration`. Playwright: the final count block after `Running <n> tests`, `did not run` as skipped, `interrupted` as failed, errors outside any test (`<n> error was not a part of any test`) as errors, a flaky test as passed with the note `<n> flaky (passed on retry)`, and, when no test passed (no `passed (<t>)` line), the measured time for a single command or `n/a` in a chain. Fixtures are real captures of Flutter 3.44.0, Vitest 5.1.1 and Playwright 1.65.1.
- **`/audit pr <num>` works on the PR's code locally:** with the PR open, from the same repo, not touching Claude Code configuration (`.claude/` at any level, `.mcp.json`, any `CLAUDE.md` or `CLAUDE.local.md`), with its whole list of paths (`changedFiles` matches the files read), no path ignored locally (among the PR's paths and among the files the switch changes from the current branch) and no changes to tracked files, it runs `git fetch origin <headRefName>` and, only if `origin/<headRefName>` is `headRefOid`, `git switch --detach <headRefOid>` with an empty `core.hooksPath` (no local branch created or moved, and no git hook of the PR runs), and reads the code locally only if `HEAD` is `headRefOid` (`code-reviewer` too, with the new `checkout: <sha>` input). It runs the test files the PR changes with `test-runner step` only after the user's yes to the exact list, and not if the checkout's `Tests (step)` line differs from the session's; it reads the PR's paths with `pulls/<num>/files --paginate` (past 100 files, with renames' old names), saves the PR's ADR outside the repo, and goes back to the original branch before showing the draft. With changes in the tree it stops; with a fork, a closed or merged PR, a PR that touches that configuration or an ignored path, or a checkout that doesn't match, it reads from GitHub as before. `pr` now also requires `Tests (step)` and `Traceability`.
- **`/audit pr <num>` follows up a published review:** its new reviews carry stable ids (`R<n> · <type>` in each inline comment, every finding listed in the summary) and the hidden marker `<!-- stepwise:audit-pr -->`. On a PR with such a review (or, without the marker, one the user picks that lists findings with `path:line`), it only follows it up, reading and without tests: each finding located by content in the PR's base (merged) or head (open), later commits by ancestry, and marked `resuelto en #<n>` / `resuelto en <sha>`, `abierto` or `no se puede determinar`; for a merged PR's `blocker` of failing tests, the time the base stayed red, marked `no verificado con CI`. With approval it edits the user's own review with `gh api -X PUT … --input` (a section between `<!-- stepwise:audit-followup -->` markers) or comments on the PR when the review is someone else's.

### Fixed
- **`scripts/run_tests.py` on Windows:** it runs the command from the working directory with its drive letter in uppercase (a session that starts in `c:\...` made Vitest find no suite), and without `CLAUDE_CODE_GIT_BASH_PATH` or `SHELL` (for example from PowerShell) it takes the `bin\bash.exe` of the Git whose `git.exe` comes first on the `PATH` (`<Git>\cmd` or `<Git>\mingw64\bin`), instead of stopping with `shell not found`. It still never looks for `bash` itself on the `PATH`.

## [2.1.0] - 2026-11-21

### Added
- **The `/worktree` skill**, user-invoked only, with a guide in [`docs/worktrees.md`](docs/worktrees.md): `new <folder>` creates a `--detach` worktree from `origin/<Base branch>` in `../<folder>`, creates the `.venv` if `Lint/format` uses it, gives the command to copy the environment files and enters it with `EnterWorktree`; `remove <folder>`, once the main PR is merged, takes the test compose down with `-p <worktree project>`, `rm -s -v -f` and `down --rmi local`, with the user's yes deletes only the volumes with that project's label and prefix (it stops if a container of that project belongs to another folder), and removes the worktree without deleting the branch or using `--force`.
- **The `skills/worktree/scripts/worktree_check.py` script**, read-only and offline, used by `/worktree`. `new <folder>` validates `../<folder>` (the name, that it doesn't exist, and that its Docker Compose project name isn't another worktree's, a `-p` or `--project-directory` of the commands, a top-level `name:` or the folder of a compose file outside the root) and reports the `.venv`, the test compose files and the environment files to copy, by name only. `remove <folder>` checks a registered worktree with a branch and reports its feature, its Compose project and the compose calls to take down.

### Changed
- **The plugin README is now in English**, like the root README and this CHANGELOG. The section names and markers the skills write (`## Pruebas`, `### Tests del paso`, `después del merge`…) don't change and are quoted verbatim. The `Versionado` section is now `Versioning` (`#versioning`).

## [2.0.0] - 2026-11-18

### Added
- **The `/regression` skill:** runs `Tests (full)` once on `<feature>`, with every step merged, in the background from the main session (`run_tests.py full --timeout 3600`, with a manual fallback). When green, it writes `regression.md`, commits and pushes it on `<feature>`, and it is the only skill that takes the main PR out of draft. When red, it fixes nothing and proposes a correction step with `/spec`.

### Changed
- **Major:** `/check` and `/close` run only the step's tests (the ones `/implement` lists under `### Tests del paso`), never `Tests (full)`, and the last `/close` leaves the main PR in draft and asks for `/regression`. A project in the middle of a feature when it updates: `/check` builds the list for a step that has none, and the main PR leaves draft through `/regression`.

## [1.1.0] - 2026-11-10

### Added
- **The optional `Prompts` key** in `## Project commands`: with it, `/spec` saves the exact request text to `<Prompts>/<YYYY-MM-DD>-spec.md` (or `-spec-step-<n>.md` for a new step), with a short header, in the same commit as the ADR, and the ADR links it from "Fuente / Documento". Without the key, nothing changes.
- **Karma in `scripts/run_tests.py`**: it reads Karma's summary (`Totals:` with the skipped count, and `Failures:` with the test, its spec and the message), and it strips ANSI codes from every line before reading and reporting it, also in generic mode.

## [1.0.0] - 2026-11-09
First public release.

### Added
- **Skills**, invoked only by the user (`/stepwise:<skill>`):
  - `/spec`: interviews, investigates and writes the ADR with `CA-n` criteria and steps; with approval, creates the branch and the draft main PR;
  - `/implement <n>`: implements a step test-first on `<feature>-step-<n>`, without committing;
  - `/check`: full suite, migrations, lint and type check, with 3 fix attempts, and records "Pruebas" with the fingerprint;
  - `/audit`: `self` (the step's diff with `code-reviewer`), `comments [<num>]` (a PR's review comments) and `pr <num>` (someone else's PR); never posts without approval;
  - `/close`: `/audit self`, traceability, commit, push, Sub-PR merged with `--merge` and the main PR checklist.
- **Agents:** `explore` (Sonnet, read-only search), `test-runner` (Haiku, runs `scripts/run_tests.py`) and `code-reviewer` (Opus, `blocker`, `suggestion` and `question` findings).
- **`PreToolUse` hooks:** `block_inplace_edits`, `block_env_access` and `ask_gh_api_writes`.
- **Scripts:** `scripts/run_tests.py`, `skills/close/scripts/fingerprint.py` and `skills/check/scripts/settings_alignment.py`.
- **The `## Project commands` contract** in each project's `CLAUDE.md`, with the optional `Docs paths` key.
- **Manual criteria** `(manual: <motivo>)`, projects without tests (`none`) and `después del merge` verifications.
- **The `ask` rule list** in `references/ask-rules.json`, which `/check` compares with the project's `.claude/settings.json`.

[Unreleased]: https://github.com/juanpa1601/stepwise/compare/stepwise--v2.2.0...main
[2.2.0]: https://github.com/juanpa1601/stepwise/compare/stepwise--v2.1.0...stepwise--v2.2.0
[2.1.0]: https://github.com/juanpa1601/stepwise/compare/stepwise--v2.0.0...stepwise--v2.1.0
[2.0.0]: https://github.com/juanpa1601/stepwise/compare/stepwise--v1.1.0...stepwise--v2.0.0
[1.1.0]: https://github.com/juanpa1601/stepwise/compare/stepwise--v1.0.0...stepwise--v1.1.0
[1.0.0]: https://github.com/juanpa1601/stepwise/releases/tag/stepwise--v1.0.0
