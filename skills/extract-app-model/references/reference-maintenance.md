# Keep source references current

Use the normal model JSON with a separate `source-references.json` ledger. Commit the ledger with the model when both are maintained in source control. Record it from the source snapshot that has actually been reviewed.

```sh
checker=/path/to/extract-app-model/scripts/check_references.py
python3 "$checker" record app-model/app-model.json --source /path/to/app
python3 "$checker" check app-model/app-model.json --source /path/to/app --json > reference-review.json
```

The check exits 0 for a match, 1 for findings that need review, and 2 for invalid input or invocation. Omit `--json` to print a short human-readable list. `--ledger` can override the default ledger path. `record` creates a new baseline and refuses to overwrite an existing one. The check only reads the source, model and baseline.

## What to track

- Record the real rule as evidence. Keep its repository-relative path and the range or line token in `locator`. A literal token must identify exactly one line. A range records its start and end, its SHA-256, and independent hashes of up to eight lines immediately before and after it. The ledger stores hashes and positions without copying source text. Unchanged files are reused within each check. Line endings and whitespace are part of the hashes.
- For a range likely to move and change, add `markers` such as `{"start":"def withdraw(", "end_before":"def cancel("}`. Each marker is a unique literal on one line of that file. The first marker's line is included, the next marker's line is excluded. The model's line locator must agree at acceptance. With line-only references, the script searches for the previously fingerprinted range in the same file after movement. If it cannot place it with confidence, it reports it as unresolved for an agent to locate.
- Add a `context` array of evidence IDs where an entry, permission guard, configuration branch or caller affects what a rule does. When a context changes, its transitive rules and other consumers are listed too. These explicit dependencies cover relevant code in other files or beyond the nearby window.
- For a stated entry set, add `coverage.entry_inventory`, an array of repository-relative file paths or globs. Include registration files and auto-discovery paths used by that profile, for example `["src/http/routes.py", "src/plugins/routes/*.py"]`. The script tracks the set and full content of matching files. It flags additions, removals and modifications for review, including a new discovered route when all earlier anchors are identical. Use narrow paths for proportional reviews. A glob that currently matches no file can watch for future additions.

Watchers detect changes in the evidence and inventories you register. Source history, external configuration, and untracked entry points still need examination where they affect the answer. A change inside an inventory file may be an edit to an existing entry or its implementation. Inspect the reported file to decide what the change means.

## Review and refresh

1. Open each reported path and compare the source with the last accepted revision. For line moves, check the changed lines and nearby or linked context. Use the reported new line positions to update a moved range locator when the behavior remains the same. For new or changed behavior, update the affected rules or coverage and run a focused check when possible. Resolve missing or ambiguous targets in the model.
2. After completing any model edits, run `check --json` again. In the resulting report, fill `review_notes` with one nonempty note per finding, using the exact finding IDs under `findings`. State what you checked and why the model was updated or stays valid. Keep the reviewed report if a decision trail is needed.
3. Refresh from that reviewed report and run `check` once more.

```sh
python3 "$checker" refresh app-model/app-model.json --source /path/to/app --review reference-review.json
python3 "$checker" check app-model/app-model.json --source /path/to/app
```

Refresh writes the ledger. The JSON report binds the review to the current model, prior ledger, and source observations, so an intervening change to tracked inputs rejects the refresh. Refresh also requires current, resolvable locators. Update the model's revision or profile to the source you reviewed and regenerate its readable view as needed.
