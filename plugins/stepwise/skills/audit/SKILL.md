---
name: audit
description: Reviews code in three modes. "self" reviews the current step's local diff with stepwise:code-reviewer against the ADR, fixes blockers, asks once about suggestions and questions, re-reviews only the fixes and writes the "Code review" section of the step's traceability (run by /close, or by hand). "comments [<num>]" fetches the unresolved review comments of a PR (by default the feature's main PR), verifies each one against the real code, classifies it and, with approval, turns the valid ones into a new ADR step or a new feature. "pr <num>" reviews someone else's PR, on a verified detached checkout of its head when that is safe (tests only after the user says yes), and drafts inline comments with stable ids (R1, R2…); on a PR it already reviewed, it only follows up each finding (resolved, open or undetermined, and how long the base stayed red) and edits that review with PUT, or comments if it is someone else's. Never posts on GitHub without explicit approval.
argument-hint: self | comments [<pr number>] | pr <pr number>
disable-model-invocation: true
---

# /audit

Run the mode in `$ARGUMENTS`: `self`, `comments [<num>]` or `pr <num>`. With anything else, list the three modes and stop. Talk to the user in their language. Write every file with the Write and Edit tools (shell edits are blocked by the `stepwise` hooks).

**Never publish on GitHub without explicit approval** of the exact text: no `gh pr comment`, `gh pr review`, `gh pr edit`, `gh api` with a method other than GET (`POST`, `PUT`; except the read-only `gh api graphql` queries below, which are POST but do not write) or any GraphQL `mutation` (thread resolution) until the user says yes to what you showed.

**Never put a body on the command line** (no `-f body=`, `--body`, `--field body`): quotes, backticks, `$(...)`, line breaks or accents break it or run in the shell. Write the JSON (`{"body": "<text>"}`, or the review JSON) with the Write tool in a temporary directory **outside the repo** (the session's scratchpad if there is one) and send it with `gh api -X POST <endpoint> --input <file>` (or `gh api -X PUT <endpoint> --input <file>` to edit a review, section 4.8), or pass a text file with `--body-file <file>`.

## 0. Common preconditions (change nothing yet)

1. **Project commands.** Read `CLAUDE.md` at the project root (the session directory), only the `## Project commands` section. Keys needed: `self` needs `Tests (step)`, `Lint/format`, `Type check`, `Decision docs`, `Traceability`; `comments` needs `Base branch` only without `<num>`, and `Decision docs` to find comments already handled (section 2.2) and to write an ADR step (check them when you get there; reading and classifying needs none; without `Decision docs`, skip the "already handled" search, say so and propose the line); `pr` needs `Decision docs`, `Tests (step)` and `Traceability`, read before any checkout (section 3.2).
   <!-- shared:project-commands -->
   - If the section or a key is missing, change nothing. Reply with every missing key and the exact line to add, and stop:
     ```
     Missing: <"## Project commands" section | keys "<key>", ...> in CLAUDE.md
     Proposed lines:
     - <key>: <value>
     ```
     Use a value the project already documents (cite `path:line`); otherwise write `<value>`. Never edit `CLAUDE.md` without approval and never guess.
   <!-- /shared:project-commands -->
   - A value of `none` means that check does not apply. In `Decision docs` and `Traceability`, replace `<feature>` and `<n>`; if `Traceability` ends with `/`, the file is `<dir>step-<n>.md`.
2. **Branch name.** A step branch matches `^(?P<feature>.+)-step-(?P<n>\d+)$`, taking the **last** `-step-`: `multi-step-form-step-2` is feature `multi-step-form`, step `2`. A name that contains `-step-` without a trailing number (`multi-step-form`) is a feature branch, not an error.
3. **GitHub** (`comments` and `pr`). `git remote get-url origin` must contain `github.com` and `gh auth status` must be logged in. Take `<owner>/<repo>` from `gh repo view --json nameWithOwner -q .nameWithOwner`. Otherwise stop and say so.

## 1. `self`: the step's diff before closing

1. **Branch.** It must be a step branch (section 0.2). Otherwise stop and say so. The ADR is `Decision docs` for `<feature>`; it must exist.
2. **Review.** Delegate to `stepwise:code-reviewer` with: the ADR path, step `<n>`, and the diff range "local `git diff <feature>...HEAD` plus uncommitted changes (`git diff HEAD`, and untracked files from `git status --short`)".
3. **One round with the user**, only if there are suggestions or questions. Ask in a single round, before fixing anything:
   - **suggestions:** one multiple-choice question, "which do we fix now?", listing each one (`R<n>: <problem>`). Unchosen ones are debt.
   - **questions:** asked as they are.
   - Use `AskUserQuestion` when it exists (`multiSelect: true` for suggestions; 4 options per question at most, so split them into several questions of the same call). Without it (for example in `claude -p`), ask in plain text as a numbered list and **end the turn**; continue when the answers arrive.
   - If an answer changes the ADR, update it with Edit in this step.
4. **Fix** in the main session, without asking, every `blocker`, plus the suggestions the user chose. Fix only what the finding says. If a fix needs a design change or contradicts the ADR, stop and propose the ADR change: never merge a step with an open blocker.
   - **Apply every fix before the second pass**, including text in the ADR or the traceability: nothing is completed after it.
   - **Totals in `## Pruebas` or `## Evidencia de regresión` that a fix made stale** (for example a test was added) are not edited by hand: rerun what produced them (`test-runner`) and replace them with that output. When `/close` runs this mode, the totals of the step's tests are rewritten by its section 2; say so in the finding's result. A fix that creates or modifies a test adds it to `## Pruebas` → `### Tests del paso`.
5. **Tests of the fixes.** If the fixes changed code or tests, run `stepwise:test-runner step <paths of the touched tests>` (always with paths), <!-- shared:test-runner-foreground -->in the foreground (never `run_in_background`; wait for its report, the agent's own message with `Command:` and `Totals:` and not the notice that its task finished, without `sleep`, polling or other work meanwhile)<!-- /shared:test-runner-foreground --> until green, then `Lint/format` and `Type check` exactly as declared (skip `none`), keeping only changes to the step's files. **If `Tests (step)` is `none`**, skip `test-runner`; lint and type check still run. **Manual CAs**, whatever the fixes changed (code, tests, documentation or configuration): for each manual CA the fixes touched (every CA with `Tests (step): none`, or one the ADR marks `(manual: <reason>)`), run again its manual verification (`## Pruebas` → `### Verificación manual`) and update its `Obtenido`, or mark it `pendiente` for the user.
6. **Second pass, once.** Delegate to `stepwise:code-reviewer` again with the same input plus "re-review only these fixes: `<id>: <what changed, path:line>`". There is no third pass.
   - Every fix `fixed`: go on.
   - A fix wrong or incomplete, or a **new `blocker`**: stop and ask the user what to do. Do not fix or complete it without review, and do not go on to `/close`'s next section until the user answers.
   - A new suggestion: record it as debt; do not fix it (no unreviewed fixes).
7. **Traceability.** Write the `## Code review` section of the `Traceability` file: create the file if it does not exist; if it exists, keep the rest (`## Evidencia de regresión`, `## Pruebas`). **Do not commit.**
   - **No `## Code review` yet:** write it with the format below.
   - **`## Code review` already exists** (for example `/close` ran again after a failure): **do not replace it.** Keep every earlier round as it is and append the new one at the end of the section, under `### Ronda <k> (<YYYY-MM-DD>)`, with the same format minus the `## Code review` heading. `<k>` is the number of rounds already there plus one; a section without `### Ronda` headings counts as round 1.
   ```markdown
   ## Code review
   `stepwise:code-reviewer` sobre el diff local del paso: **<N> bloqueantes, <N> sugerencias y <N> preguntas.** <who chose what>.

   | id | Tipo | Hallazgo | Resultado |
   |---|---|---|---|
   | R1 | blocker | <problem> | Arreglado sin preguntar: <what changed> |
   | R2 | suggestion | <problem> | Arreglado | Deuda (elección del usuario) |
   | R3 | question | <question> | <answer, and the ADR change if any> |

   - **Pasada sobre los arreglos:** <ids> `fixed` | <what it found and what the user decided>.
   - **Deuda:** <ids with their reason> | ninguna.
   - **Huella:** sha256:<hex>
   ```
   With no findings: `` `stepwise:code-reviewer` sobre el diff local del paso: sin hallazgos. ``, no table, and the `Huella` line.
   - **`Huella` of the round:** the fingerprint of the **final** diff, after every fix and the second pass, computed from the project root with `python3 "<this skill's directory>/../close/scripts/fingerprint.py" <feature> <Traceability file> <ADR file>` (it only reads and prints `sha256:<hex>`). Every round records it; if the script fails, write `- **Huella:** no disponible (<error>)`. `/close` skips a new review when the last round has the current fingerprint and no open `blocker`.
8. **Report** (at most 6 lines): the counts, what was fixed, the debt, the traceability path and one line **`Code changed by fixes: yes | no`** ("yes" when a fix touched anything other than the ADR or the traceability), and the round's `Huella`. `/close` decides whether to rerun the step's tests by comparing fingerprints, not by that line.

## 2. `comments [<num>]`: review comments on a PR

1. **PR.** `<num>` if given. Otherwise the feature's main PR: take `<feature>` from the current branch (section 0.2; a branch that is not a step branch is the feature itself) and run `gh pr list --head <feature> --base <Base branch> --state all --json number,state,url`. With several results, take the open one; if none or several are open, ask. If there is none, stop and ask for the number.
   **`<feature>` is always the PR's:** read `gh pr view <num> --json state,url,headRefName,baseRefName` and take `<feature>` from `headRefName` (section 0.2), never from the current branch. Its ADR is `Decision docs` for that `<feature>`.
2. **Fetch with `gh`** (`--paginate`; GET, plus the read-only GraphQL query):
   - inline comments: `gh api repos/<owner>/<repo>/pulls/<num>/comments`;
   - reviews: `gh api repos/<owner>/<repo>/pulls/<num>/reviews` (state and body);
   - general comments: `gh api repos/<owner>/<repo>/issues/<num>/comments`;
   - thread state and author, with a read-only query (no `mutation`):
     ```bash
     gh api graphql --paginate -F owner=<owner> -F name=<repo> -F number=<num> -f query='
       query($owner: String!, $name: String!, $number: Int!, $endCursor: String) {
         repository(owner: $owner, name: $name) { pullRequest(number: $number) { state url
           reviewThreads(first: 100, after: $endCursor) { pageInfo { hasNextPage endCursor }
             nodes { id isResolved isOutdated path line
               comments(first: 50) { nodes { databaseId author { login } body url } } } } } } }'
     ```

   **Ignore resolved threads.** Also skip review bodies that only summarize the PR (for example Copilot's "Pull request overview"), empty bodies, and your own or the PR author's replies; say how many you skipped. Keep `isOutdated` threads, marked as such.

   **Already handled:** a comment may be cited in this feature's ADR (an earlier "Atender review" step) or in the ADR of another feature (a `/spec` made after the PR was merged). For each comment, search **every** ADR under `Decision docs` (replace `<feature>` with `*`, e.g. `docs/decisions/*/business-rules.md`) with Grep for the anchor of its URL, which also matches the full URL, ending in a word boundary so `discussion_r1001` does not match `discussion_r10012`: `discussion_r<databaseId>\b` (inline), `issuecomment-<id>\b` (general) or `pullrequestreview-<id>\b` (review).
   - **In one ADR, under the `CA-n` of one step:** it is `atendido`; do not classify it again. Take `<feature>` from that ADR's folder and the step `<n>` whose `CA-n` cites it. Find the commit of its fix: the merge of `<feature>-step-<n>` into `<feature>` (`gh pr list --head <feature>-step-<n> --state merged --json mergeCommit`, or `git log --merges --first-parent <feature>`). If it is merged, take the reply drafted under that CA, put the commit link in it and offer it for publication (section 2.7). If it is not merged yet, list it as pending (feature and step) and go on.
   - **In several ADRs, or in the `CA-n` of several steps of one ADR** (for example a redone "Atender review"): ask the user which feature and step handle it, and which drafted reply to offer; do not guess.
   - **In none:** classify it (sections 2.3 and 2.4).
3. **Verify each comment against the real code.** Do not assume it is correct: a premise (Copilot's or a human's) can be false. For each one, check its claim in the code as it is now (on the PR's head branch, or `<feature>` if you are on it): read the cited `path:line` yourself when it is one place, or launch `stepwise:explore` agents in parallel, one per comment, with the claim to verify. Every verdict cites `path:line`.
4. **Classify:**
   - `válido`: the claim holds and needs a fix;
   - `no aplica`: the claim is false, already handled, or out of the feature's scope; the reason is the reply;
   - `requiere decisión`: it holds, but fixing it is a product or design choice; ask the user.
5. **Show a table and ask for approval** (the user can change any classification):

   | id | Autor | Dónde | Comentario | Verificación | Clase | Acción / respuesta propuesta |
   |---|---|---|---|---|---|---|
   | C1 | `<login>` | `<path>:<line>` | <one line> | <what the code shows, path:line> | válido | <fix> |

   Ask the `requiere decisión` ones in the same round (section 1.3 rules). End the turn and wait.
6. **With the approval:**
   - **Draft the replies first** (section 2.7), so they go into the ADR before its commit.
   - **PR open:** add a new step "Atender review" to the ADR, as `/spec` adds a new step: you must be on `<feature>` with a clean tree and up to date (`git fetch`, or `gh api repos/<owner>/<repo>/branches/<feature> -q .commit.sha` if the fetch fails; if you cannot confirm it, stop and ask). Append one `CA-n` per `válido` comment in Given/When/Then, continuing the numbering; under each, the comment URL and its drafted reply (`Respuesta: Arreglado en <commit link>.`). Touch nothing already done. Commit only the ADR (`docs(<feature>): add step <n> to ADR`), push it (same HTTPS fallback as `/close`), and add the step as an unchecked item to the main PR checklist (`gh pr edit <num> --body-file <file>`, changing nothing else). Then tell the user to go on with `/implement <n>`.
   - **PR merged:** do not touch that ADR. Propose the `/spec` line for a new feature with those fixes, ready to copy: `/spec <summary>: C1 <url>, C2 <url>…`, and ask `/spec` to put each comment URL and its drafted reply under its `CA-n`, so a later run finds them as `atendido`.
7. **Replies.** Draft one reply per comment and show them: `no aplica` with the reason; `válido` with "Arreglado en <commit link>" pending the commit. Publish only with explicit approval of the exact text:
   - `válido`: only after the fix is merged into the PR's branch, with the link to the commit (`https://github.com/<owner>/<repo>/commit/<sha>`). Until then, the drafts stay in the ADR under each CA, and a later run of this mode finds them as `atendido` (section 2.2) and offers them.
   - Write each body as JSON with Write outside the repo (see the rule at the top) and publish with `--input`. Which id each endpoint takes:

     | To | Command | Id |
     |---|---|---|
     | Reply in an inline thread | `gh api -X POST repos/<owner>/<repo>/pulls/<num>/comments/<databaseId>/replies --input <file>` | `databaseId` (REST id) of the thread's **root** comment: the first node of `comments` in the GraphQL query (2.2); the same as `id` in `pulls/<num>/comments`. Never the thread's `id` |
     | Answer a general comment or a review body | `gh api -X POST repos/<owner>/<repo>/issues/<num>/comments --input <file>` | the PR number (GitHub has no replies there); quote or link the comment's URL in the text |
     | Resolve a thread | `gh api graphql -F threadId=<id> -f query='mutation($threadId: ID!) { resolveReviewThread(input: {threadId: $threadId}) { thread { isResolved } } }'` | the thread's GraphQL `id` (`PRRT_…`) from the query in 2.2 |

     The file holds only `{"body": "<text>"}`, with the text escaped as JSON (`\"`, `\\`, `\n`).
   - Resolve the thread only with the same approval.
8. **Report** (at most 6 lines): PR, counts by class, skipped comments, what was written (ADR step or `/spec` line) and what is still unpublished.

## 3. `pr <num>`: someone else's PR

**Where the code is read.** `## Project commands` is read once, in section 0.1, before any checkout: the PR may change `CLAUDE.md`, and the session's values rule.
- **With `checkout: <headRefOid>`** (step 2 checked out the PR's head and verified it), until step 7 goes back: the checkout is the PR. Read its files locally (Read, Grep, Glob, `git log`), and so does `code-reviewer`. Something on the base branch is still read from GitHub (below).
- **Without it** (a fork, a closed or merged PR, a PR that touches Claude Code configuration or a path ignored here, a checkout that failed, or after step 7): **the local checkout is not the PR** (it may be another branch, or the PR may be merged since). The only local file you read is `CLAUDE.md` at the project root, for `## Project commands`. Every other file of the repository, also to confirm something on the base branch, is read from GitHub as plain text: `gh api "repos/<owner>/<repo>/contents/<path>?ref=<headRefOid or base branch>" -H "Accept: application/vnd.github.raw"`. To find files, list the tree: `gh api "repos/<owner>/<repo>/git/trees/<headRefOid>?recursive=1" -q '.tree[].path'`. Never Read, Grep or Glob on the project directory, and never `git grep`, `git show` or `git log` on it, in that case.
- Files you saved outside the repo (the ADR) are always read with Read.

1. **Read the PR:** `gh pr view <num> --json number,title,author,state,url,baseRefName,headRefName,headRefOid,isCrossRepository,changedFiles,mergedAt,mergeCommit,body`. **The PR's paths:** `gh api "repos/<owner>/<repo>/pulls/<num>/files" --paginate -q '.[] | [.filename, (.previous_filename // "")] | @tsv'`, one line per file: its path, and after a tab the old name of a renamed one (empty otherwise). The PR's paths are both columns: every path it adds, changes, deletes or renames (the old name too). Not `gh pr view --json files`: it stops at 100 files and has no old name. The API stops at 3000 files: if `changedFiles` is greater than the number of lines read (one per file, old names not counted), the list is cut, so there is no checkout (say so in the summary).

   **Published reviews**, before step 2: `gh api "repos/<owner>/<repo>/pulls/<num>/reviews" --paginate` (`id`, `user.login`, `commit_id`, `submitted_at`, `html_url`, `body`).
   - **Reviews with the marker `<!-- stepwise:audit-pr -->`** in their body are from this mode: this run is **follow-up only** (section 4), with no new review. With more than one, list them (id, author, `submitted_at`, link) and ask which one to follow.
   - **No review with the marker:** a review whose body lists findings with `path:line` (a numbered list, or ids `R<n>`; for example one written before the marker existed) can be followed too. List those reviews (same columns) and ask: follow one (section 4) or make a new review. A review that lists no finding with `path:line` is never followed.
   - **None of either:** a new review, steps 2 to 10.
2. **Checkout of the PR's head**, only when `state` is `OPEN`, `isCrossRepository` is `false`, the list of paths is whole, and none of the PR's paths is configuration or instructions Claude Code reads: a `.claude/` folder at any level (`.claude/…` or `…/.claude/…`), `.mcp.json`, or a `CLAUDE.md` or `CLAUDE.local.md` at any level, the root one included. Such files would sit on disk during the session, and Claude Code may load them (for example into `code-reviewer`). Otherwise there is no checkout: go on reading from GitHub and say why in the summary (step 6): fork, closed, merged, a cut list, or the Claude Code paths it touches.
   1. **Clean tree.** `git status --short --untracked-files=no` must be empty. If it is not, stop before switching branches: tell the user to save or commit their work and run `/audit pr <num>` again. Never `stash`, `reset` or a worktree: nothing in the tree changes. Untracked files do not stop it; if one is in the way, `git switch` fails and item 6 applies.
   2. **Ignored paths.** `git switch` overwrites an **ignored** file without asking. If `git ls-files --others --ignored --exclude-standard -- <the PR's paths>` prints anything, the PR versions a path the user keeps ignored here: there is no checkout. Go on reading from GitHub and name those paths in the summary.
   3. **Original branch.** Keep `git branch --show-current`; if it is empty (detached HEAD), keep `git rev-parse HEAD`. Tell the user in one line before switching, so they can go back by hand if the session stops.
   4. **Fetch and compare, before switching:** `git fetch origin <headRefName>`, then `git rev-parse origin/<headRefName>` must equal `headRefOid`. If the fetch fails or the SHA differs (a push after `gh pr view`: the paths of that commit were not checked above), there is no switch: go on reading from GitHub and say why in the summary. With the same SHA, repeat item 2 on the paths the switch itself changes, which may be more than the PR's (the current branch is not necessarily the PR's base): `git diff --name-only --no-renames HEAD <headRefOid>`. If `git ls-files --others --ignored --exclude-standard -- <those paths>` prints anything, there is no switch: go on reading from GitHub and name those paths in the summary.
   5. **Switch, detached and without git hooks:** `git -c core.hooksPath="<no-hooks>" switch --detach <headRefOid>`, where `<no-hooks>` is a path outside the repo that does not exist (for example `<session scratchpad>/no-hooks`). A detached HEAD creates and moves no local branch (the user may have one with that name). The empty `core.hooksPath` keeps a `post-checkout` hook from running the PR's code: with `core.hooksPath` on a tracked folder (`.husky/`), it would be the PR's version. Never `--force`, `reset`, `stash`, a commit or a push.
   6. **Verify.** `git rev-parse HEAD` must equal `headRefOid`: then keep `checkout: <headRefOid>`. If the switch fails, or the SHA differs, go back to the original branch now (step 7), do not read the checkout, go on reading from GitHub and say why in the summary.

   Once the branch has changed, step 7 runs before the draft is shown, and before stopping if this mode stops earlier.
3. **ADR.** Take `<feature>` from `headRefName` (section 0.2) and look for `Decision docs` for it among the PR's paths or at its head. With `checkout`, read it locally. Without it, read it as plain text: `gh api "repos/<owner>/<repo>/contents/<path>?ref=<headRefOid>" -H "Accept: application/vnd.github.raw"` (without that header the content comes in base64). In both cases save its text with Write in a temporary directory outside the repo and pass that path: after step 7 the local file is the current branch's version, or nothing. If it does not exist, pass `none` and say so. Only step 2 changes branches: never `git fetch` or `git checkout` the PR anywhere else.
4. **Review.** Delegate to `stepwise:code-reviewer` with: the ADR path (or `none`), scope `PR`, the diff `gh pr diff <num>`, `<owner>/<repo>`, `headRefOid`, the line `checkout: <headRefOid>` only when step 2 verified it, and the `Tests (step)` and `Traceability` values from section 0.1 (the same source as this session, so both use the same values). To check a finding yourself afterwards, follow the reading rule above.
5. **The PR's tests**, only with `checkout` and `Tests (step)` other than `none`:
   1. From the PR's paths that exist in the checkout (not deleted files nor the old names of renamed ones), list the test files it adds or modifies, by the project's test conventions (`CLAUDE.md`, the READMEs). With none, say so in the summary and go to step 6.
   2. Compare the `Tests (step)` line of the checkout's `CLAUDE.md` with the one read in section 0.1, always (the user's branch may differ from the PR's base). If they differ, do not run the tests and say so: the script reads the command from the checkout's `CLAUDE.md`.
   3. **Ask before running them**, showing the exact list and saying that it runs the PR's code on this machine, not only its tests (fixtures, `conftest.py`, the modules and the configuration files it changes, which you also list).
   4. With a yes, run `stepwise:test-runner step <those paths>`, <!-- shared:test-runner-foreground -->in the foreground (never `run_in_background`; wait for its report, the agent's own message with `Command:` and `Totals:` and not the notice that its task finished, without `sleep`, polling or other work meanwhile)<!-- /shared:test-runner-foreground -->. Each failure goes into the draft as a `blocker`: the test file as `where`, the test id and its failure line as `problem`. Do not fix anything.
   5. With a no, say so in the summary. With a yes, the summary says that only those files ran: an existing test elsewhere that the PR breaks is caught by `/regression` or the project's CI.
6. **Draft** in the user's language (or the PR's, if different, ask which):
   - **stable ids**, so section 4 can follow them later: each finding keeps the `R<n>` id `code-reviewer` gave it, and the failures of step 5 continue the numbering;
   - one inline comment per finding, anchored to a line the diff adds or changes (`path`, `line`, `side: RIGHT`), starting with `R<n> · <type>` (`blocker`, `suggestion` or `question`): what is wrong and the proposed fix; a finding on a line outside the diff goes only into the summary;
   - a summary that lists **every** finding, blockers first, one per line as `R<n> · <type> · <path>:<line> · <one line>` (also those with an inline comment); then the counts and what was reviewed: the local checkout at `headRefOid`, or GitHub and why (fork, closed, merged, a cut list of paths, Claude Code configuration, ignored paths, a push after `gh pr view`, or the checkout failed); and the tests: their totals, or why they did not run (no checkout, `none`, no test files, a changed `Tests (step)`, or the user said no);
   - the summary ends with the line `<!-- stepwise:audit-pr -->`, an HTML comment GitHub does not show: it marks the review as this mode's (step 1).
7. **Back to the original branch**, whenever step 2 switched branches, before showing the draft (publishing needs only `headRefOid`, not the checkout): `git -c core.hooksPath="<no-hooks>" switch <original branch>`, or `git -c core.hooksPath="<no-hooks>" switch --detach <sha>` if it was detached (the same `<no-hooks>` as step 2). If it fails (for example, the tests left changes in tracked files), stop: show the error, `git status --short` and the command for the user to run; never `--force`, `stash` or `reset`.
8. **Show the draft and ask for the verdict:** `COMMENT`, `REQUEST_CHANGES` or `APPROVE`. **The user chooses it; never pick it yourself**, not even as a default. GitHub rejects `REQUEST_CHANGES` and `APPROVE` on your own PR: say so if the PR is the user's.
9. **Publish only with explicit approval** of the draft and the verdict: write the review JSON (`{"commit_id": "<headRefOid>", "event": "<verdict>", "body": "<summary, with the marker>", "comments": [{"path", "line", "side", "body"}]}`) with Write in a temporary directory outside the repo and run `gh api -X POST repos/<owner>/<repo>/pulls/<num>/reviews --input <file>`. Always with `--input`, never with `-f`/`-F` fields (the rule at the top).
10. **Report:** the review link, or "draft not published"; the checkout (used at `headRefOid`, or why not); the tests (totals, or why they did not run); and the branch you are back on.

## 4. Follow-up of a published review (`pr <num>`)

Runs when section 3 step 1 chose a review to follow, after section 3 step 2 (a checkout only for an open PR; its conditions and reading rule are the same). It **only reads**: no `code-reviewer`, no `test-runner`, no ADR (section 3 steps 3 to 6 and 8 to 10 do not run). A PR closed without merge has nothing to follow: say so, go back (section 3 step 7) and stop.

1. **Findings of the chosen review** (`id`, `user.login`, `commit_id`, `html_url`, `body`) and its inline comments: `gh api "repos/<owner>/<repo>/pulls/<num>/comments" --paginate -q '.[] | select(.pull_request_review_id == <id>)'` (`path`, `original_line`, `original_commit_id`, `diff_hunk`, `body`). Ignore what is between `<!-- stepwise:audit-followup -->` and `<!-- /stepwise:audit-followup -->` (an earlier follow-up).
   - **With the marker:** each `R<n> · <type> · <path>:<line>` of the summary; an inline comment starting with `R<n> · <type>` is the same finding.
   - **Without it:** each list item with a `path:line`. An item that already carries an id `R<n>` keeps it; otherwise `R<n>` is its number in a numbered list; items without a number continue after the highest one, in order, and so does an inline comment whose `path:line` is not already a finding. The type comes from the heading that groups the item: `Bloqueantes` or `Blockers` → `blocker`, `Preguntas` or `Questions` → `question`, anything else → `suggestion`.
2. **The code to compare with, and the later commits, by ancestry (never by date):**
   - **Merged PR:** the code of `baseRefName` (the PR's base, not the session's `Base branch`), read from GitHub (`contents/<path>?ref=<baseRefName>`). The commits **before the merge** come first, the author's fixes inside the PR after the review: the PR's own commits, which GitHub keeps listing after a squash or rebase merge too, `gh api "repos/<owner>/<repo>/pulls/<num>/commits" --paginate -q '.[].sha'` (oldest first; 250 at most, say so if the list reaches it), those after the review's `commit_id` in that list that touch the finding's path (for a `blocker` of failing tests, also the test file and the module it names, as for the later commits below; what each one changed, with the call at the end of this item). If the review's `commit_id` is not in that list (a force push), no commit counts as before the merge. Then the later commits: those of `gh api "repos/<owner>/<repo>/compare/<mergeCommit.oid>...<baseRefName>" --paginate -q '.commits[].sha'` that also touch the finding's path: `gh api "repos/<owner>/<repo>/commits?sha=<baseRefName>&path=<path>" --paginate -q '.[].sha'`. For a `blocker` of failing tests, run that call also with the test file and with the module the finding names as `path`: a fix may touch only one of them. The PR that brought a commit into `baseRefName` (not `commits/<sha>/pulls`, which may list only a Sub-PR into another branch): among the PRs merged into it afterwards, `gh pr list --base <baseRefName> --state merged --search "merged:><mergedAt>" --limit 200 --json number,mergedAt,mergeCommit --jq 'sort_by(.mergedAt) | .[] | "\(.number) \(.mergedAt) \(.mergeCommit.oid)"'`, the one whose merge commit contains it and whose merge commit's first parent does not: `gh api "repos/<owner>/<repo>/compare/<sha>...<merge commit>" -q .status` is `ahead` or `identical`, and `compare/<sha>...<first parent>` is neither (the first parent: `gh api "repos/<owner>/<repo>/commits/<merge commit>" -q '.parents[0].sha'`). Every later merge also contains the commit, so only that pair of checks names the PR that brought it. With no such PR (a direct push, or a list of 200, which may be cut), cite the short sha instead of `#<p>`.
   - **Open PR:** the code at `headRefOid`, in the checkout if section 3 step 2 verified it, otherwise from GitHub. The later commits are those of `compare/<review commit_id>...<headRefOid>` (same command) that touch the path (for a `blocker` of failing tests, also the test file and the module it names). If its `status` (`-q .status`, without `--paginate`) is `diverged` or `behind`, the review's commit is no longer in the branch (a force push): no commit counts as later.
   - What a commit changed in a path: `gh api "repos/<owner>/<repo>/commits/<sha>" -q '.files[] | select(.filename == "<path>" or .previous_filename == "<path>") | .patch'`.
3. **Locate each finding by content.** The line number only serves to cite. Take the cited lines at the review's commit (`contents/<path>?ref=<commit_id>`, the line and its neighbors; for an inline comment, the end of its `diff_hunk`) and search them in the code of item 2. Found: that is its current `path:line`.
4. **State of each finding**, with these exact labels:
   - **`resuelto en #<p> (<YYYY-MM-DD of its merge>)`** (merged PR, fixed by a later PR `#<p>`; `resuelto en <short sha>` when item 2 found no PR) or **`resuelto en <short sha>`** (open PR, or a merged PR fixed before its merge by one of its own commits): the first commit of item 2 (for a merged PR, first the commits before the merge, then the PR with the earliest `mergedAt`) that changed or deleted the cited lines, when reading the code shows the problem no longer holds. For a `blocker` of failing tests, the test file and the module the finding names count as cited lines, and the state adds `no verificado corriendo tests`.
   - **`abierto`**, with its current `path:line`: the cited lines did not change, or they changed and the problem still holds.
   - **`no se puede determinar`**, with the original `path:line` and the reason: the lines are not found and no later commit explains it (a moved file, a force push, a path the API does not list). Never `resuelto` without both conditions above.
5. **Time in red**, only for a merged PR and a `blocker` that says tests fail (it is inferred, never checked with CI):
   - `resuelto en #<p>`: add `en rojo <h> h <m> min (merge #<num> → merge #<p>), según R<k>; no verificado con CI`, from `mergedAt` of this PR to `mergedAt` of `#<p>`, minutes rounded down, where `R<k>` is the id of this `blocker` (the finding that says the tests fail). Resolved before the merge (by a commit of the PR): no time in red, the base never had it. Resolved by a later commit with no PR (`resuelto en <short sha>`): `en rojo desde <mergedAt, UTC> hasta un commit sin PR identificado; no verificado con CI`, with no duration.
   - `abierto`: add `en rojo desde <mergedAt, UTC>, sin corrección encontrada; no verificado con CI`.
6. **Draft** the section, in the language of the review, keeping the labels of items 4 and 5 as they are:
   ```markdown
   <!-- stepwise:audit-followup -->
   **Seguimiento (<YYYY-MM-DD>)**, contra `<baseRefName>` en <short sha> | el head del PR en <short sha>, leído <del checkout local | desde GitHub: why>:
   - **R<n> · <type>** · `<path>:<line>` → <state>[. <time in red>]
   <!-- /stepwise:audit-followup -->
   ```
7. **Back to the original branch** (section 3 step 7), whenever section 3 step 2 switched, before showing the draft.
8. **Publish only with explicit approval** of the exact text. Compare the review's `user.login` with `gh api user -q .login`:
   - **Your own review:** the new body is the review's body with the section: between the markers, if the body has them (replace from the opening marker to the closing one), or appended after a blank line. Show the whole new body. Write `{"body": "<new body>"}` with Write outside the repo and run `gh api -X PUT repos/<owner>/<repo>/pulls/<num>/reviews/<id> --input <file>`. Say that the inline comments and the verdict do not change: `PUT` only edits the review's main text.
   - **Someone else's review:** say that GitHub only lets its author edit it, and propose a general comment instead: `{"body": "Seguimiento de <html_url of the review>\n\n<section>"}` with `gh api -X POST repos/<owner>/<repo>/issues/<num>/comments --input <file>`.
9. **Report:** the review or comment link, or "seguimiento no publicado"; the counts by state; the time in red, if any; the checkout (used at `headRefOid`, or why not); and the branch you are back on.
