# Todo.txt CLI

Manage personal tasks as plain-text lists from a shell, with task editing, search, completion, archiving, reporting and script extensions.

Revision `c2dddb0d94fc31cca8ae5f80bb25ad440f62d78b (supplied snapshot ID, no Git metadata in source/ to verify revision or dirty state)`. Profile Source root source/. Builtin Bash CLI from todo.sh, bundled todo.cfg as the default example, and opt-in todo_completion. Formal tables assume ordinary Bash settings and sequential invocations with distinct regular newline-terminated text files unless a row specifies a sink, add-on or failure. Static analysis covers dispatch and alternate configuration paths. Observed evidence is from isolated Bash 3.2.57 on arm64 macOS with local sed and grep, UTC and the C locale. Bundled test fixtures cited as test-source were inspected without running the suite.

## Business areas

| Area | Purpose | Evidence |
| --- | --- | --- |
| Command dispatch and configuration | todo.sh processes options, loads a shell config, resolves the configured paths and executes a builtin or custom action. Config or environment may provide a default action. | [boot](#evidence-boot), [flags](#evidence-flags), [config](#evidence-config), [sample](#evidence-sample), [dispatch](#evidence-dispatch) |
| Task capture | add/a and addm append task text to the primary file. addto targets an existing file. Configuration can supply a creation date or default priority. | [add](#evidence-add), [serialize](#evidence-serialize), [clean](#evidence-clean) |
| Task editing and organization | append/app, prepend/prep, replace, pri/p, depri/dp, del/rm, move/mv and deduplicate edit, remove or transfer task lines. Some removals can leave empty numbered slots. Project and context labels live in task text. | [append](#evidence-append), [replace](#evidence-replace), [edit-entry](#evidence-edit-entry), [delete](#evidence-delete), [move](#evidence-move), [dedup](#evidence-dedup), [tags](#evidence-tags) |
| Listing and search | list/ls shows the primary file, listall/lsa combines primary and archive, listfile/lf discovers or reads named files, listpri/lsp filters by priority, and listcon/lsc and listproj/lsprj extract labels. Sorting and presentation can change display order without changing addresses. | [list](#evidence-list), [list-path](#evidence-list-path), [format](#evidence-format), [tags](#evidence-tags) |
| Task completion and archive | do/done mark selected primary-file lines. archive processes every marked line in the primary file and can be invoked explicitly or by completion and reporting. | [complete](#evidence-complete), [archive](#evidence-archive), [report](#evidence-report) |
| Reporting | report archives first and records timestamped counts of the two files when the count pair changes. | [report](#evidence-report), [test-report](#evidence-test-report) |
| Help, extensions and Bash suggestions | help, shorthelp, -h, -V and listaddons expose usage, version and extensions. The optional sourced todo_completion script suggests commands and task-related values. command chooses a builtin for that dispatch. | [boot](#evidence-boot), [flags](#evidence-flags), [help](#evidence-help), [dispatch](#evidence-dispatch), [addon-list](#evidence-addon-list), [shell-completion](#evidence-shell-completion) |

## Ontology

| Concept | Kind | Meaning | Evidence |
| --- | --- | --- | --- |
| Operator (`operator`) | actor | One person or calling script issuing CLI commands. The files carry no application-managed operator identity. | [boot](#evidence-boot), [dispatch](#evidence-dispatch), [sample](#evidence-sample) |
| Action definition (`action`) | definition | One dispatchable builtin handler or add-on script. Multiple builtin names can select the same handler. | [dispatch](#evidence-dispatch), [complete](#evidence-complete), [addon-list](#evidence-addon-list) |
| Action invocation (`invocation`) | event | One execution of todo.sh with arguments and environment. A recursive call is another invocation. | [boot](#evidence-boot), [config](#evidence-config), [complete](#evidence-complete), [report](#evidence-report) |
| Resolved configuration (`configuration`) | record | One invocation’s effective options and file role bindings after sourcing configuration and applying overrides. | [flags](#evidence-flags), [config](#evidence-config) |
| Task list file (`list-file`) | artifact | One path-backed list of task lines, used as TODO_FILE, DONE_FILE or an additional list. A role may instead target a sink such as /dev/null. | [config](#evidence-config), [sample](#evidence-sample), [list-path](#evidence-list-path), [move](#evidence-move), [test-sink](#evidence-test-sink) |
| Task line (`task`) | record | One nonempty physical line occurrence in a task list at a particular snapshot, including whitespace-only lines for item lookup. Identical text can occur on several lines. The implementation has no durable task ID across rewrites or moves. | [address](#evidence-address), [archive](#evidence-archive), [dedup](#evidence-dedup) |
| Item number (`address`) | address | One positive physical line position scoped to a file and a snapshot. A position can be empty. Display sorting preserves primary-file numbers. listall renders archive entries with 0 as a display marker. | [address](#evidence-address), [list](#evidence-list), [format](#evidence-format), [archive](#evidence-archive) |
| Priority label (`priority`) | value | One A–Z ranking value in the normal leading (A) form. The completion rewrite also strips a broader one-character parenthesized prefix followed by space. | [edit-entry](#evidence-edit-entry), [serialize](#evidence-serialize), [complete](#evidence-complete) |
| Project or context label (`tag`) | value | One distinct +project or @context token value in the configured listing syntax. Labels are derived from task text. | [tags](#evidence-tags), [format](#evidence-format) |
| Report entry (`report-entry`) | record | One appended timestamp and pair of primary/archive physical line counts. An unchanged pair reuses the last entry. | [report](#evidence-report) |
| Report file (`report-log`) | artifact | One configured history destination for report records, normally report.txt. | [config](#evidence-config), [sample](#evidence-sample), [report](#evidence-report) |

| From | Relationship | To | Targets per source | Sources per target | Evidence |
| --- | --- | --- | --- | --- | --- |
| operator | One immediate caller per invocation, including another CLI process as script caller. | invocation | 0..* | 1 | [boot](#evidence-boot), [complete](#evidence-complete), [report](#evidence-report) |
| invocation | Selects at most one handler in this process. Usage or bootstrap can stop dispatch. Recursive calls have their own selection. | action | 0..1 | 0..* | [config](#evidence-config), [dispatch](#evidence-dispatch), [complete](#evidence-complete) |
| invocation | Has one effective configuration after successful bootstrap. Early exits may have none. Each resolved configuration is scoped to its invocation. | configuration | 0..1 | 1 | [boot](#evidence-boot), [flags](#evidence-flags), [config](#evidence-config) |
| configuration | Binds primary and archive roles to paths. The roles can refer to one or two distinct destinations counted here, including sinks. Auxiliary list selection is a command input. | list-file | 1..* | 0..* | [config](#evidence-config), [sample](#evidence-sample), [move](#evidence-move), [test-sink](#evidence-test-sink) |
| list-file | Contains task line occurrences in a single file snapshot. | task | 0..* | 1 | [address](#evidence-address), [format](#evidence-format), [archive](#evidence-archive) |
| address | A position in one file snapshot selects a single nonempty occurrence or an empty slot. | task | 0..1 | 1 | [address](#evidence-address), [format](#evidence-format) |
| task | Carries at most one recognized leading A–Z label in normal syntax. Many lines can share the same letter. | priority | 0..1 | 0..* | [format](#evidence-format), [edit-entry](#evidence-edit-entry) |
| task | Contains zero or more distinct label values under the listing patterns, with values reusable across lines. | tag | 0..* | 0..* | [tags](#evidence-tags) |
| report-log | Contains appended report record occurrences scoped to that log. A sink need not retain records. | report-entry | 0..* | 1 | [report](#evidence-report), [test-sink](#evidence-test-sink) |

## Mark tasks complete

Coverage `bounded` for the following questions.

- For builtin do and done in this snapshot, which lines are selected, rejected or rewritten?
- How do partial batches, repeats, -a/-A and archive child status affect persisted lines and CLI status?
- Does forcing the builtin completion handler also force its archive child?

Entrypoints [dispatch](#evidence-dispatch), [complete](#evidence-complete), [flags](#evidence-flags), [config](#evidence-config).

| Rule | input | condition | outcome | effects | Evidence |
| --- | --- | --- | --- | --- | --- |
| complete-select | do or done, case-insensitive handler name | Normal dispatch finds a matching nested or flat executable add-on | Return the selected add-on’s exit status | That add-on determines task effects. Alias spellings are looked up separately. A broken matching link aborts dispatch with status 1. command do and command done bypass the initial lookup. | [dispatch](#evidence-dispatch), [lookup](#evidence-lookup), [test-addon](#evidence-test-addon) |
| complete-no-args | Builtin do or done | No arguments remain after shifting the action | Usage on stderr and status 1 | No completion writes or archive child. Bootstrap can already have created files. | [complete](#evidence-complete), [lookup](#evidence-lookup), [config](#evidence-config), [test-complete](#evidence-test-complete) |
| complete-split | One or more arguments | Commas are replaced by spaces, then shell splitting and pathname expansion produce item tokens | Process tokens in resulting order against TODO_FILE | An argument with only separators can produce zero tokens and still reach the archive decision. Item indexes refer to the primary file at lookup time. | [complete](#evidence-complete), [address](#evidence-address), [trace-builtin](#evidence-trace-builtin) |
| complete-bad-token | Next token | Contains a non-digit after expansion | Usage on stderr and immediate exit 1 | Earlier rewrites remain. Later items and post-loop archive are skipped. | [address](#evidence-address), [lookup](#evidence-lookup), [complete](#evidence-complete), [trace-batch](#evidence-trace-batch) |
| complete-missing | Next digit token | sed returns an empty selection, as for an empty line or an out-of-range ordinary positive index | No task diagnostic on stderr and immediate exit 1 | Earlier rewrites remain. Later items and post-loop archive are skipped. Whitespace-only text is nonempty for this lookup. | [address](#evidence-address), [lookup](#evidence-lookup), [complete](#evidence-complete) |
| complete-mark | Selected nonempty line | First two characters differ from lowercase x followed by one ASCII space | With successful writes, line becomes x DATE followed by a space and the remaining original text | Sample date +%Y-%m-%d per newly marked item. First strip leading (any single character) plus one space, then prefix the mark. Existing creation-date text and tags survive. Uppercase X, leading whitespace, or x followed only by a tab do not qualify as already done. Positive verbosity reads back and prints the numbered new text and confirmation. | [complete](#evidence-complete), [address](#evidence-address), [trace-batch](#evidence-trace-batch), [test-complete](#evidence-test-complete) |
| complete-repeat | Selected line, including an earlier item repeated within the batch | First two characters equal lowercase x and space | Report already marked done on stderr, set accumulated status 1, continue | No per-item rewrite. The line can still be removed by a subsequent archive of the primary file. Date presence is irrelevant. | [complete](#evidence-complete), [archive](#evidence-archive), [test-complete](#evidence-test-complete), [trace-builtin](#evidence-trace-builtin) |
| complete-write-failure | Priority strip or marker write | A sed write fails | The sed status is unchecked and subsequent statements can still run | A successful first write can leave the priority stripped even if marking fails. Positive verbosity can print a surviving unchanged line as marked, or getNewtodo can exit 1 if readback is empty. Quiet mode skips readback. Final status alone does not certify a rewrite. | [complete](#evidence-complete), [address](#evidence-address), [lookup](#evidence-lookup) |
| complete-retain | Loop finishes | Effective TODOTXT_AUTO_ARCHIVE differs numerically from 1 for supported 0/1 settings, typically -a | Return accumulated status, initially 0 and set to 1 by already-done items | Successful marks remain in TODO_FILE. No archive child from this invocation. -a and -A override the initial environment and sourced config for this decision. | [flags](#evidence-flags), [config](#evidence-config), [complete](#evidence-complete), [test-complete](#evidence-test-complete) |
| complete-delegate | Loop finishes, including all-already-done or empty-token batches | Effective TODOTXT_AUTO_ARCHIVE is 1, the default unless overridden | Run one synchronous child via the executable path with archive as its sole argument. Child status 0 preserves accumulated status. Nonzero child status replaces it. | Child bootstraps and dispatches afresh. Even command do can invoke an archive add-on. Builtin archive processes the whole primary file, including previously marked lines. Earlier writes are not rolled back. | [flags](#evidence-flags), [config](#evidence-config), [boot](#evidence-boot), [dispatch](#evidence-dispatch), [complete](#evidence-complete), [archive](#evidence-archive), [trace-hook](#evidence-trace-hook), [trace-builtin](#evidence-trace-builtin) |

### Excluded

- What business behavior does an installed custom do or done script implement? See [dispatch](#evidence-dispatch).

### Unresolved

- What is the exact outcome for zero or oversized decimal addresses across other sed implementations, or during competing file writes? See [address](#evidence-address), [complete](#evidence-complete).

## Archive completed tasks

Coverage `bounded` for the following questions.

- Which entry points invoke archiving and can an add-on replace it?
- What does builtin archive select, remove, append and print, and when do item numbers change?
- How can archive fail or return success without retaining archived lines?
- What does report do after a successful or failed archive child?

Entrypoints [dispatch](#evidence-dispatch), [archive](#evidence-archive), [complete](#evidence-complete), [report](#evidence-report).

| Rule | order | actor | action | outcome | condition | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| archive-dispatch | Before builtin steps | Top-level CLI | Dispatch archive, case-insensitively | Use nested then flat add-on selection and return the selected script’s status. Broken matching link is fatal. command archive bypasses overrides for this call. | Explicit archive or a configured default resolving to archive | [dispatch](#evidence-dispatch), [config](#evidence-config), [lookup](#evidence-lookup), [test-addon](#evidence-test-addon) |
| archive-child | After completion loop or before report counts | Builtin do/done or report | Invoke the executable with only archive as its argument | Child can use an add-on and resolves config through bootstrap and inherited exported values. Parent option tokens and command prefix are not replayed. With -d, the config path was set before export of TODOTXT_* variables. | Completion reaches its auto-archive step or builtin report runs, including report under -a or command report | [boot](#evidence-boot), [flags](#evidence-flags), [config](#evidence-config), [complete](#evidence-complete), [report](#evidence-report), [dispatch](#evidence-dispatch), [trace-hook](#evidence-trace-hook) |
| archive-compact | 1 | Builtin archive | Rewrite TODO_FILE, removing lines matching sed /./!d | Empty lines disappear before matching. Space-only lines survive. Remaining positions can change even when there are no completed lines. | On successful first sed, regardless of -n/-N and auto-archive setting | [archive](#evidence-archive), [flags](#evidence-flags), [trace-compact](#evidence-trace-compact) |
| archive-show | 2 | Builtin archive | Print grep ^x-space matches to stdout | Print every matching line in primary-file order. This output precedes the append and is not proof of retention. | Positive verbosity | [archive](#evidence-archive), [test-archive](#evidence-test-archive) |
| archive-append | 3 | Builtin archive | Append grep "^x " output to DONE_FILE | With separate regular files and successful I/O, append all matches in file order, preserve existing archive content, and retain duplicate matches. Match is lowercase x plus literal space at column one. Completion date and provenance are irrelevant. No final-newline repair of the destination is performed here. | All builtin archive runs, including quiet mode and no matches | [archive](#evidence-archive), [trace-compact](#evidence-trace-compact), [serialize](#evidence-serialize) |
| archive-remove | 4 | Builtin archive | Rewrite TODO_FILE deleting every ^x-space line | With successful I/O, the remaining nonempty nonmatching lines keep their relative order and are renumbered as needed. No prompt. Archive uses sed in-place backups, so even no-match runs can rewrite the file. | Runs independently of grep or append status | [archive](#evidence-archive), [trace-compact](#evidence-trace-compact), [test-archive](#evidence-test-archive) |
| archive-no-matches | 3–5 | Builtin archive | Continue after grep finds zero matches | No task text is appended or deleted by the marker operations. The blank-line pass still applies. On normal I/O the command returns 0 and positive verbosity prints the archived summary. | No line has the marker after the compaction pass | [archive](#evidence-archive), [report](#evidence-report), [test-report](#evidence-test-report), [trace-builtin](#evidence-trace-builtin) |
| archive-sink | 3–4 | Builtin archive | Write matches to /dev/null then remove marked lines | Completed lines leave the primary file without retained archive records. Bootstrap accepts the character device. | Configured DONE_FILE is /dev/null and removal succeeds | [config](#evidence-config), [archive](#evidence-archive), [test-sink](#evidence-test-sink) |
| archive-failure | 1–5 | Builtin archive | Continue through unchecked compaction, append and deletion | Failed append followed by successful deletion can lose task lines. Successful append followed by failed deletion can leave copies in both files and duplicate them on retry. The final verbosity if supplies builtin exit status, normally 0 even in quiet mode. Positive verbosity prints the archived summary regardless of earlier operation status. | An I/O step fails under ordinary shell settings | [archive](#evidence-archive), [trace-loss](#evidence-trace-loss) |
| archive-report | After child returns | Builtin report | Read current physical line counts of TODO_FILE and DONE_FILE and compare with the last report count pair | Continues after nonzero archive child status. Empty counts become 0. Equal counts echo the last entry. Different counts append and print a local timestamp and the pair. Counts measure lines, so an add-on can leave completed lines in the primary count. The final verbosity test can return 1 in quiet mode even after a report is written. | Builtin report, irrespective of auto-archive flag | [report](#evidence-report), [trace-hook](#evidence-trace-hook), [test-report](#evidence-test-report), [trace-builtin](#evidence-trace-builtin) |

### Excluded

- What files or external systems does a user-installed archive or report script modify? See [dispatch](#evidence-dispatch).
- How do signals, concurrent writers or unusual, overlapping paths affect every intermediate state? See [archive](#evidence-archive), [config](#evidence-config), [complete](#evidence-complete), [report](#evidence-report).
- What happens when other commands directly write completion-looking text or move lines into or out of done.txt? These paths can affect archive eligibility or file contents. See [add](#evidence-add), [append](#evidence-append), [replace](#evidence-replace), [edit-entry](#evidence-edit-entry), [delete](#evidence-delete), [move](#evidence-move).

### Unresolved

- How do grep and sed on other platforms handle binary or unterminated input? In particular, what is the byte boundary when DONE_FILE lacks a final newline? See [archive](#evidence-archive), [serialize](#evidence-serialize).

## Evidence

- <a id="evidence-boot"></a>`todo.sh:L1-L36` (source). Bash executable, version lookup and invocation path.
- <a id="evidence-flags"></a>`todo.sh:L520-L656` (source). Environment snapshot, option overrides and script defaults.
- <a id="evidence-config"></a>`todo.sh:L703-L795` (source). Configuration and action directory lookup, sourced configuration, overrides, default action and file initialization.
- <a id="evidence-sample"></a>`todo.cfg:L1-L13` (source). Bundled configuration for the three standard file roles.
- <a id="evidence-dispatch"></a>`todo.sh:L1044-L1081` (source). Lowercase dispatch, nested then flat executable add-on, broken link error, and command bypass.
- <a id="evidence-lookup"></a>`todo.sh:L357-L373` (source). Fatal status and interactive confirmation helper.
- <a id="evidence-address"></a>`todo.sh:L407-L434` (source). Digit check and selected nonempty sed line for item lookup and readback.
- <a id="evidence-add"></a>`todo.sh:L1082-L1127` (source). Add to primary file, multiline add and add to an existing destination.
- <a id="evidence-serialize"></a>`todo.sh:L813-L835` (source). Single-line preparation, optional creation date and priority, append and display.
- <a id="evidence-clean"></a>`todo.sh:L376-L395` (source). CR and LF are replaced with spaces for ordinary task input.
- <a id="evidence-append"></a>`todo.sh:L1129-L1153` (source). Append with punctuation-aware spacing.
- <a id="evidence-replace"></a>`todo.sh:L436-L498` (source). Replace and prepend transformations, including priority and leading date preservation.
- <a id="evidence-edit-entry"></a>`todo.sh:L1389-L1439` (source). Prepend, priority and replace registrations and priority mutation.
- <a id="evidence-delete"></a>`todo.sh:L1166-L1233` (source). Deletion, term removal, blank slots and deprioritization.
- <a id="evidence-move"></a>`todo.sh:L1354-L1387` (source). Move source and destination, confirmation, source rewrite and destination append.
- <a id="evidence-complete"></a>`todo.sh:L1235-L1270` (source). Batch loop, exact completion marker, ordered writes and recursive archive status handling.
- <a id="evidence-archive"></a>`todo.sh:L1155-L1164` (source). Inline archive compacts empty lines, appends matches, then deletes matches.
- <a id="evidence-report"></a>`todo.sh:L1441-L1461` (source). Recursive archive, physical line counts and conditional timestamped report append.
- <a id="evidence-dedup"></a>`todo.sh:L1463-L1505` (source). Text equality drives duplicate removal, with optional blank slots.
- <a id="evidence-list"></a>`todo.sh:L1298-L1352` (source). List registrations, file selection, archive display address and priority filter.
- <a id="evidence-list-path"></a>`todo.sh:L837-L896` (source). Search terms and named file resolution.
- <a id="evidence-format"></a>`todo.sh:L904-L1026` (source). Physical numbering, omission of blank-looking rows, filtering, sorting and display formatting.
- <a id="evidence-tags"></a>`todo.sh:L1028-L1042` (source). Unique project or context text from selected input with configurable token patterns.
- <a id="evidence-help"></a>`todo.sh:L1272-L1296` (source). Topic help and interactive paging for help and shorthelp.
- <a id="evidence-addon-list"></a>`todo.sh:L1507-L1523` (source). Lists executable add-ons and falls back to usage for unknown actions.
- <a id="evidence-shell-completion"></a>`todo_completion:L1-L114` (source). Optional Bash registration with command, file, tag and item suggestions.
- <a id="evidence-test-complete"></a>`tests/t1500-do.sh:L9-L79` (test-source). Fixtures cover usage, comma and space batches, and a repeated completion with auto-archive off.
- <a id="evidence-test-archive"></a>`tests/t1900-archive.sh:L9-L32` (test-source). Fixture covers archive compaction with duplicate open text retained.
- <a id="evidence-test-report"></a>`tests/t1950-report.sh:L54-L94` (test-source). Fixture covers report-triggered archive and repetition of unchanged counts.
- <a id="evidence-test-sink"></a>`tests/t2200-no-done-report-files.sh:L10-L41` (test-source). Fixture configures done and report files as /dev/null.
- <a id="evidence-test-addon"></a>`tests/t8000-actions.sh:L29-L45` (test-source). Fixture demonstrates builtin bypass and custom exit propagation.
- <a id="evidence-trace-batch"></a>`todo.sh:L1235-L1270` (observed). From the workspace, create p=$(mktemp -d /tmp/todo-model.XXXXXX), mkdir "$p/actions", and write cfg exporting TODO_DIR="$HOME" and TODO_ACTIONS_DIR="$HOME/actions". Each run used env -i HOME="$p" PATH="$PATH" LC_ALL=C TZ=UTC TODOTXT_VERBOSE=0 "$PWD/source/todo.sh" -d "$p/cfg" followed by the listed arguments. Write these seven newline-terminated lines to todo.txt in order: "(?) 2000-01-01 first +p @c", empty, "x undated", "X upper", two spaces, "x undated", "last". Run -a done 1,3 4 bad. Status 1. Lines 1 and 4 gained x 2026-12-07, the leading (?) disappeared, the existing date and tags survived, and line 3 stayed unchanged. Stderr reported already done then usage.
- <a id="evidence-trace-compact"></a>`todo.sh:L1155-L1164` (observed). From the workspace, create p=$(mktemp -d /tmp/todo-model.XXXXXX), mkdir "$p/actions", and write cfg exporting TODO_DIR="$HOME" and TODO_ACTIONS_DIR="$HOME/actions". Each run used env -i HOME="$p" PATH="$PATH" LC_ALL=C TZ=UTC TODOTXT_VERBOSE=0 "$PWD/source/todo.sh" -d "$p/cfg" followed by the listed arguments. Continue from trace-batch. Run -N command archive. Status 0. todo.txt held two spaces and last on lines 1 and 2. done.txt contained the four matched lines in original file order, including both x undated copies.
- <a id="evidence-trace-hook"></a>`todo.sh:L1264-L1269` (observed). From the workspace, create p=$(mktemp -d /tmp/todo-model.XXXXXX), mkdir "$p/actions", and write cfg exporting TODO_DIR="$HOME" and TODO_ACTIONS_DIR="$HOME/actions". Each run used env -i HOME="$p" PATH="$PATH" LC_ALL=C TZ=UTC TODOTXT_VERBOSE=0 "$PWD/source/todo.sh" -d "$p/cfg" followed by the listed arguments. Continue from trace-compact. Reset todo.txt to x old and fresh on separate lines, retaining the four done.txt lines. Make actions/archive executable with a Bash body that appends called to "$TODO_DIR/hook" and exits 7. Run command do 1,2, which returned 7 and left x old and x 2026-12-07 fresh in todo.txt. Run -a report, which called the add-on again and wrote a timestamped 2 4 report despite the child failure. Quiet report returned 1.
- <a id="evidence-trace-loss"></a>`todo.sh:L1155-L1164` (observed). From the workspace, create p=$(mktemp -d /tmp/todo-model.XXXXXX), mkdir "$p/actions", and write cfg exporting TODO_DIR="$HOME" and TODO_ACTIONS_DIR="$HOME/actions". Each run used env -i HOME="$p" PATH="$PATH" LC_ALL=C TZ=UTC TODOTXT_VERBOSE=0 "$PWD/source/todo.sh" -d "$p/cfg" followed by the listed arguments. Continue from trace-hook. Remove the archive add-on, write x lost and keep on separate lines to todo.txt and append export DONE_FILE="$HOME/actions" to cfg. Run archive. Shell emitted directory redirection errors during bootstrap and append. Status 0 with only keep left in todo.txt.
- <a id="evidence-trace-builtin"></a>`todo.sh:L1235-L1321` (observed). From the workspace, create p=$(mktemp -d /tmp/todo-model.XXXXXX) and write cfg exporting TODO_DIR="$HOME". Run each command as env -i HOME="$p" PATH="$PATH" LC_ALL=C TZ=UTC "$PWD/source/todo.sh" -d "$p/cfg" followed by the arguments below. Put x old, an empty line, (A) keep and new in todo.txt in order. Run -A done 1 4. It diagnosed item 1 as already done, marked 4, archived both completed lines in file order and returned 1. Run -p listall. The survivor showed as item 1 and both archive entries showed as item 0. Run -a report twice. Both returned 0 and printed the same 1 2 report with one stored entry. The second also printed the archived and up-to-date summaries. Replace todo.txt with x pending and run do ,. Status 0 and x pending appended to done.txt.
