# Source reference checks against real app behavior

The trial uses disposable copies of the TiddlyWiki 5.4.1 npm distribution. It records the acceptance ledger before editing, then applies each change independently. Each variant starts the built-in Node HTTP server and checks the actual response. The benchmark checks an archived model containing 82 evidence references plus a stock route inventory. [Raw results](runs/reference-changes.json)

| Source change | Reference checker | Actual HTTP behavior |
| --- | --- | --- |
| Add a comment earlier in the named-read route file | Source range moved from lines 41–42 to 43–44, with the same target hash. The report points to the missing-title rule. | Missing titles still returned 404. After updating the locator and recording the review note, refresh restored a clean check. |
| Change the default exclusion above the collection projection | The target range and hash stayed the same. The nearby-context finding points to the collection-projection rule. | The list began returning tiddler text that the baseline omitted. |
| Add an auto-discovered route file under the stock routes directory | The entry inventory flagged the additional file and the HTTP-read workflow. Neither previous evidence reference changed. | The alias response changed from 404 to 200. |

In the recorded macOS run, the median wall time including interpreter startup was 47.94 ms on the clean source and 45.6 ms when a watched file changed, over 15 checks per condition. These timings describe this reference set and machine.

The CLI tests also verify that missing or ambiguous locations are flagged, linked context reaches the correct rule, same-file entry registration edits are reported, and a missing or stale review cannot refresh the baseline.

## Rerun

From the repository root, with Node.js and Python available:

```sh
python3 -B evals/test_checker.py
python3 -B evals/test_references.py
mkdir -p local-evals/wiki-dist
curl -fL https://registry.npmjs.org/tiddlywiki/-/tiddlywiki-5.4.1.tgz -o local-evals/sources-wiki.tgz
tar -xzf local-evals/sources-wiki.tgz -C local-evals/wiki-dist
python3 -B evals/reference_changes.py local-evals/wiki-dist/package
```

The earlier extraction artifacts remain as recorded. The reference checker requires a literal anchor to resolve to one line. For an older model with repeated tokens, `record` lists the ambiguous references to replace with precise locators before establishing the new baseline.

For migration checks, the Todo.txt and TiddlyWiki archive models recorded directly. Five Pretalx tokens and one Miniflux token identified multiple source lines. After replacing them with verified ranges in temporary copies, both models recorded and returned a clean reference check. The published sample artifacts remain as originally generated.
