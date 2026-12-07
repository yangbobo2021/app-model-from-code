# Reproduce the evaluation

Run from this repository root. The structural checker and score computation use Python's standard library. The forward-testing runner requires Python 3.12 or later, Git, and a signed-in Codex CLI with access to the model named in the recorded command. The application runtime probes also need the tools stated below.

## Recompute archived results

```sh
python3 -B evals/test_checker.py
python3 -B evals/score.py evals/runs/draft
python3 -B evals/score.py evals/runs/final --require-pass
```

The scorer recomputes grades from recorded semantic judgments. It does not infer correctness from wording or from a file that merely exists at an anchor. Read `review.json` alongside the raw `app-model.json` to check an individual judgment. `run.json` records checker results and source inventory. `frozen.json` identifies the model request and Skill artifact bytes.

## Obtain the four inputs and extract again

```sh
mkdir -p local-evals/sources
git clone --depth 1 --branch v2.13.0 https://github.com/todotxt/todo.txt-cli.git local-evals/sources/todo
git init local-evals/sources/pretalx
git -C local-evals/sources/pretalx fetch --depth 1 https://github.com/pretalx/pretalx.git cd73584d6a59ed00c135d5ede09065ae5cd1a81f
git clone --depth 1 --branch 2.2.8 https://github.com/miniflux/v2.git local-evals/sources/miniflux
curl -fL https://registry.npmjs.org/tiddlywiki/-/tiddlywiki-5.4.1.tgz -o local-evals/sources/tiddlywiki.tgz

python3 evals/run_extractions.py local-evals/new-generation local-evals/sources \
  todo pretalx tiddlywiki miniflux --repeats 2
```

The runner exports each pinned Git revision or the checksummed TiddlyWiki distribution, passes the scenario and Skill to a fresh session and compares the source inventory before and after. Scenarios are deliberately free of benchmark answers. A new model run can vary. Reapply the [published rubric](cases.json) to the new artifacts.

## Replay selected app behavior

```sh
python3 evals/probes.py todo local-evals/sources/todo
mkdir -p local-evals/wiki-dist
tar -xzf local-evals/sources/tiddlywiki.tgz -C local-evals/wiki-dist
python3 evals/probes.py tiddlywiki local-evals/wiki-dist/package
```

These probes use disposable files and the actual CLI and Node HTTP entry points. They independently corroborate selected behavior in the rubric. The Pretalx review used the matching historical source and an independent Django probe from the preceding lifecycle experiment. The repository includes summarized observations, with source pointers in the rubric and extraction artifacts. Miniflux source inspection includes the upstream integration test definitions and its Go/SQL path.

For Miniflux, build the pinned source with `go build -o /path/to/miniflux .`, or download the matching [2.2.8 release](https://github.com/miniflux/v2/releases/tag/2.2.8) binary and verify its published checksum. With `initdb`, `pg_ctl`, and `psql` from PostgreSQL on `PATH`, run `python3 evals/probes.py miniflux /path/to/miniflux`. The probe starts a disposable database, an API listener, and a fixture RSS feed on loopback only. The archived run used the verified Darwin arm64 release and PostgreSQL 14. [Runtime observations](runs/runtime-observations.json)
