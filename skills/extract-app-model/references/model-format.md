# Model artifact

Use `app-model.json` as the primary artifact. The model describes a fixed source snapshot. The optional `APP-MODEL.md` is rendered from that JSON, so the two views can be regenerated together. Use meaningful IDs with lowercase ASCII letters, digits, and hyphens. Human-facing descriptions may use the user's language.

## Required objects and fields

| Object | Fields |
| --- | --- |
| `app` | `name`, `purpose`, `revision`, `profile`, `areas` |
| Every `app.areas[]` | `id`, `name`, `purpose`, `evidence` |
| Every `concepts[]` | `id`, `name`, `kind`, `meaning`, `evidence` |
| Every `relations[]` | `id`, `from`, `to`, `relationship`, `cardinality`, `evidence` |
| Every `workflows[]` | `id`, `name`, `form`, `concepts`, `coverage`, `columns`, `rows` |
| Every `workflows[].coverage` | `status`, `entrypoints`, `answerable`, `excluded`, `unresolved`. Optional `entry_inventory` watches registration files. |
| Every `excluded[]` or `unresolved[]` item | `question`, `inspect` |
| Every `rows[]` | `id`, `cells`, `evidence` |
| Every `evidence[]` | `id`, `kind`, `path`, `locator`, `note`. Optional `context` links related evidence, and `markers` track an edited range. |

Strings are nonempty. `evidence`, `entrypoints`, and `inspect` inside other objects are arrays of evidence IDs. `workflows[].concepts` and the endpoints of a relation use concept IDs. IDs are unique within each object collection. Give `cardinality` as `{ "targets_per_source": "1|0..1|0..*|1..*|unknown", "sources_per_target": "…" }` using one value for each direction. An example is one submission per schedule slot and zero or more slots per submission across versions. Bounds describe instances of the stated concepts. For example, one command invocation can use one configuration even though the command definition can be run under many configurations. State temporal and identity scopes with the relation and qualify defaults; use actual constraints and entry behavior to verify both directions. Use `unknown` when the source does not establish a bound.

### Formal tables

Each `columns` array uses unique lowercase names. Each row supplies a string value for every column in `cells`, keyed by column. Short concrete predicates, explicit outcomes, and ordered actions make rows usable as rules. State changes and effects share a row or reference a second row with a stable ID. Include rows for disallowed or unchanged cases when they matter to the scope. Distinguish `none` (established) from `unknown` (unverified).

| `form` | Required columns |
| --- | --- |
| `state-machine` | `from`, `trigger`, `guard`, `to`, `effects` |
| `decision-table` | `input`, `condition`, `outcome`, `effects` |
| `sequence` | `order`, `actor`, `action`, `outcome` |
| `data-flow` | `order`, `input`, `operation`, `output` |
| `invariant` | `condition`, `invariant`, `violation` |

Extra columns are allowed. A sequence or data flow can have several paths, with a `path` and a `condition` column to identify branches. Record externally observable ordering only where evidence establishes it. Tables express the abstract behavior and do not prescribe code generation.

### Coverage and evidence

`coverage.status` is `bounded` after the entry inventory and behavior relevant to the listed `answerable` questions are checked. Use `partial` when that inventory is incomplete or evidence has gaps material to those questions. Keep unchecked questions in `unresolved` and deliberately omitted questions in `excluded`. Include code directions in `inspect` for either case. `answerable` describes questions that these rows answer for the named profile, not a list of future features or product decisions.

Evidence `path` is relative to the source root and `locator` is a range such as `L47-L59` or an exact source token. Prefer lines or symbols that point to the operative decision. Use `source` for implementation, `test-source` for a test inspected but not executed, and `observed` only for a run you executed. For `observed`, retain the source anchor and put the reproducible command, narrow setup and actual outcome in `note`. If no tests run, source and test-source remain useful and should carry their real labels. Record external behavior separately if it cannot be confirmed from this repository.

To check and render the result:

```sh
python3 /path/to/extract-app-model/scripts/check_model.py app-model/app-model.json \
  --source /path/to/app --markdown app-model/APP-MODEL.md
```

[Reference maintenance](reference-maintenance.md) describes the optional tracking fields and the auditable baseline and refresh routine.
