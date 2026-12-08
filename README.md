# Extract App Model from Code

`extract-app-model` is a Codex Skill for understanding an existing application from its source. It produces an app-wide, lightweight ontology of business concepts and relationships, plus formal tables for the core workflows you want to understand. Every rule comes with a source reference and each workflow states what it can answer. For questions outside its coverage, the Skill follows the real entry point back into the code.

## Use the Skill

Clone the repository and place `skills/extract-app-model/` in your agent's skills directory. You can also point a session at [SKILL.md](skills/extract-app-model/SKILL.md) directly. Start with a request like this.

> Use $extract-app-model to help me take over this app. Map the entire app at concept level and formalize the workflow for accepting and scheduling a proposal. Record where I need to inspect the source for more detail.

The outputs are `app-model.json` and its generated `APP-MODEL.md` view. The Python checker validates structure, evidence locations and cross-references. To check whether rules describe the actual app, compare them with the source, tests and narrow runtime probes.

### Maintain source references

Record a source-reference ledger with a reviewed model and run the same check after source changes. It lists affected rules when lines move, code or nearby context changes, a linked source reference changes, or an entry inventory gains a new file. Refresh takes an explicit review report. [Command and review workflow](skills/extract-app-model/references/reference-maintenance.md)

## Evaluation

The Skill was exercised on four real projects with different code structures. See the [results](evals/REPORT.md), [rubric](evals/cases.json), and [replay instructions](evals/RUN.md). The [reference-change validation](evals/REFERENCE-CHANGES.md) exercises the maintenance workflow against real app behavior.

<details>
<summary>中文使用说明</summary>

这个 Skill 用于理解现有 APP。它先提取全局的轻量本体，再把选定的核心业务写成状态转移表、决策表或交互表。每份模型写明覆盖范围和源码依据。遇到模型尚未覆盖的问题，就按入口回查代码，并把仍不确定的行为明确标出来。

可以这样调用：「用 `$extract-app-model` 帮我接手这个项目。先整理整个 APP 的概念与关系，再建模投稿录用和发布排期的核心规则。」

</details>
