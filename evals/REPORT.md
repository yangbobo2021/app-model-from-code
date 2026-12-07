# Skill validation

The tested deliverable is an app-wide concept map plus source-backed, formal models of selected business workflows. The evaluation measured whether the model identified the right concepts, represented actual behavior, and stopped at its declared boundary. A mechanically valid schema can still contain a wrong rule or relationship.

## What the first round changed

The Todo.txt draft scored 9/10 and exposed a material ontology error. The model described an action as a reusable command but gave it a cardinality appropriate to one execution. The same command can be invoked by different people and under different configurations. The revised instructions check what one concept instance represents, determine relationship bounds in both directions, and trace actual dispatch or configuration before deciding a rule. Pretalx scored 10/10 on the draft rubric. Its useful distinction between the speaker withdrawal route and the internal method was kept in the revised model. [Draft output and review](runs/draft)

## What was tested

| Project | Challenge | Independent corroboration |
| --- | --- | --- |
| Todo.txt CLI | Bash task completion, automatic archiving, custom action versus builtin | Actual CLI distinguished marked tasks left in the working file, archive overrides and forced builtin dispatch. |
| Pretalx | Historical Django proposal decisions and the consequences for draft versus released schedule | Real Django confirmed that the unguarded reject altered a confirmed proposal, speaker HTTP withdrawal left its draft slot, and an old publication stayed visible until the next release. |
| TiddlyWiki | Stock Node wiki read, list, update and delete routes | Real HTTP distinguished list projection, blocked filter, ETag versus revision checks, and preservation of text on skinny updates. |
| Miniflux | Go API and SQL entry state during refresh | Real HTTP and disposable PostgreSQL confirmed user-scoped bulk writes, differing zero-match responses, star/read retention during content refresh, and physical cleanup of a removed entry that disappears from the feed. |

TiddlyWiki and Miniflux were held out from instruction revision. Each was extracted twice in separate sessions before the outputs were reviewed. The held-out projects did not trigger changes to the Skill. Each case had ten frozen checks and an independent runtime or static reference. Reviewers compared meaning and source evidence, under the same gate described in [DESIGN.md](DESIGN.md). [Frozen case rubric](cases.json) · [Runtime observations](runs/runtime-observations.json)

## Results and review

| Project | Draft | Revised candidate, completed sessions |
| --- | ---: | ---: |
| Todo.txt CLI | 9/10, with the cardinality defect | 10/10, 10/10 |
| Pretalx | 10/10 | 10/10, 10/10 |
| TiddlyWiki | Held out | 10/10, 10/10 |
| Miniflux | Held out | 10/10, 10/10 |

All eight completed candidate sessions passed the structural checker and all frozen semantic checks, including every required check. Two additional revised development sessions produced valid artifacts but timed out after a disconnected model response stream; their raw results and status are retained separately. Their replacement sessions used the same candidate and prompt. The two independent holdout pairs completed without retry. Repeatability here means exhibiting the required semantic behavior under the same protocol. Model wording and table layouts varied.

The review reconciled source inventory hashes across repeated extractions, recovered the frozen draft rubric, checked model references against the pinned source trees, rerendered the committed Markdown example, recomputed the scores, and checked the runtime witness for the Todo.txt dispatcher and Miniflux's removed state. Negative controls for the checker cover dangling concepts, bad anchors, repository path escapes, missing lookup pointers, incomplete rule cells and duplicate JSON keys.

The release gate is met for these four application slices and the recorded CLI model settings. The rubric and source review cover selected behaviors, with one reviewer. Broader business completeness, repeatability with other models, long-running concurrent behavior, and fidelity under different deployment profiles remain outside this result. The model provides source-backed entry points for those questions and makes scope explicit. [Final reviews](runs/final/review.json) · [Interrupted attempts](runs/interrupted) · [Replay](RUN.md)
