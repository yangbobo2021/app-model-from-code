# Extraction acceptance

Test whether readers can understand an app from a compact ontology and get precise answers about a selected workflow. The repository snapshot and five kinds of checks are fixed before an extraction. The agent receives its user prompt, the snapshot ID, the source and this Skill. Expected facts, benchmark cases and probe results stay outside its worktree. Test executions use disposable data on local processes.

## Scoring and release gate

Each case has ten binary checks in `cases.json`, anchored to independent source or runtime evidence. Grant a point only when the model gives the required meaning and cites evidence that supports it. Source location checks are mechanical. Checking that a source span proves a business fact requires semantic review. Score the ontology, workflow and gap handling independently. Mark a release-blocking contradiction when a model inverts an actual reachable outcome, silently assumes a missing path impossible, asserts a business decision not established by the source, or reports runtime observation without the corresponding run. A correctly limited unknown can pass a scope check. It cannot satisfy a positive fact check.

- Development uses Todo.txt CLI and Pretalx. Extract with the draft, inspect failure witnesses, then sample again after revision with the same prompts. Retain both outputs. A correction must improve the failure or be supported by an independent test.
- TiddlyWiki and Miniflux are held out from instruction changes. Run each at least twice in fresh sessions with the same candidate. No case answers are placed in the Skill or given to extraction sessions.
- To stop, require all final sample artifacts to pass the structural checker, each extraction to score at least 9/10, all checks marked `required` to pass and no release-blocking contradictions. If a held-out result forces a change, it becomes a development result. Use a newly held-out case or report the remaining limitation rather than count a tuned rerun as independent evidence.
- Reject artificial structural damage including dangling relations, missing source locations and missing required rule fields. These tests validate the checker. They do not establish semantic accuracy.

Quality is bounded by these workflow and profile samples. Multiple fresh runs of a fixed version test repeatability in this setting. Do not combine case points into a claim about all codebases or all scenarios. Runtime probes corroborate selected facts and are distinct from the extraction session's own observed behavior.
