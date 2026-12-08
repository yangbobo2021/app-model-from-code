---
name: extract-app-model
description: Extract an app-wide lightweight ontology and formal models of core business behavior from an existing source tree. Use to understand an unfamiliar app, document its concepts and workflows, or build a source-backed entry point for later change analysis. 适用于从现有 APP 源码提取全局本体和核心业务模型。
---

# Extract an app model

Produce a model people and agents can use to understand the app and find the code that answers deeper questions. Keep the source tree read-only. Put the model in the requested destination, or in `app-model/` when the user has not named one. Read [the artifact contract](references/model-format.md) before writing it.

## Establish the baseline

Record the source root, Git revision or supplied snapshot identifier, and the runtime profile examined. Mark a dirty or unidentified tree. Start from the executable, application bootstrap, route or command registrations, and tests. Use documentation for orientation. Label features separately when registration depends on a profile, configuration, plugin, or deployment assumption.

## Map the whole app at concept level

Identify what the app does, who uses it, its major business areas, and their entry points. Choose concepts and typed relationships that explain the app across those areas. Candidate concepts are actors, domain objects, records with business identity, and significant events or artifacts. Take names from the project when they convey business meaning. State what one instance of a concept represents before assigning relationship bounds. Keep a command definition separate from one invocation, and an identity separate from a temporary address or version. Check both directions against scoping and uniqueness in the evidence. Use `unknown` when bounds cannot be established. Include a field or implementation mechanism when omitting it would change a reader’s understanding of a business rule. Keep infrastructure and routine data plumbing at the source link.

## Formalize the requested or core workflows

Choose the highest-value workflows from user goals and actual entry points. Give each a bounded question and trace it from the entry through decision points to persisted or visible effects. Add meaningful success, rejection, no-op and failure cases. When an entry delegates, check the caller and the actual callee, including a configuration-selected alternative or an inline handler. Give business-visible differences their own rules. Keep incidental diagnostics in evidence or outside the workflow when they do not answer its questions. Distinguish completed transitions, returned responses, and side effects such as notifications or work queued for later. Use a state table, decision table, ordered interaction, data-flow table, or invariant with concrete counterexamples. Give each row a stable ID and attach source evidence at the rule it supports.

## State what the model can answer

Name the versions, inputs, entry points, and business questions each workflow covers. Mark unchecked behavior as unresolved or excluded and give the next code location to inspect. An omitted transition, effect or relation establishes no absence on its own. State that a behavior is absent only when the relevant entry set and guards support the exclusion. Keep proposed or desired policy separate from what the source actually does.

## Verify and hand off

Review the map against the entry points and the formal rules against their cited code. Try an adjacent input or a second official entry that would disprove any material guard, relationship bound, or no-effect claim. Use existing tests or run a small, isolated smoke trace when practical and record exactly what ran. Mark static analysis and observed execution independently. Run the bundled check before handing off. Use `--markdown` to derive a readable view from the same model. It checks shape, references and source locations, while behavioral accuracy depends on the evidence.

## Keep evidence current

For a maintained model, attach source evidence for gates and callers that can change the rule without editing its main implementation. Track the real registration files or discovery directories for workflows that claim coverage of a set of entry points. Record an accepted baseline in `source-references.json` alongside the model. [Reference maintenance](references/reference-maintenance.md) gives the command and review protocol.

When answering from an existing model, check the revision and recorded references first. Treat each reported change, including a line move, as a reason to inspect the source diff and relevant surrounding code. Check changed inventory entries for new or removed behavior. Update the model or its line locator as needed. Refresh the baseline only after accounting for every finding. For questions outside the checked scope or on an unreviewed rule, trace from the actual entry point and state what remains unverified.
