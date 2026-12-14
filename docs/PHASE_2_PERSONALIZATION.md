# Phase 2 · Local preference learning

## Working path

The generation command continues to produce seedable sets. The `melodai-library` command adds history and learns from comparisons across imported sets. Default storage is `$XDG_DATA_HOME/melodai/library.sqlite3` or `~/.local/share/melodai/library.sqlite3`. Use `--db` before the subcommand to choose another local file.

```sh
uv run --locked melodai "Calm piano and violin in A minor at 90 BPM" \
  --seed 42 --output .melodai-output
batch=$(uv run --locked melodai-library import .melodai-output/manifest.json \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["batch"])')
uv run --locked melodai-library history
uv run --locked melodai-library rank "$batch" --prior-only
uv run --locked melodai-library vote "$batch" 1 2 b
uv run --locked melodai-library rank "$batch"
uv run --locked melodai-library export "$batch" 2 selected.mid
```

Here `b` votes for the second listed candidate, 2. Use `tie` or `skip` to record those outcomes. Use a new explicit `--event` identifier to record a genuine second session on the same pair. The default pair identifier prevents retry duplicates even if sides are exchanged. An idempotency-key reuse with a different vote raises an error.

`melodai-library profile density 1.25` sets a positive explicit weight. Negative weights prefer less of the feature, and zero clears its effect. See `melodai-library profile --help` for feature names. The profile acts as a ranking prior; its weights never change the composition request or generation engine. `melodai-library reset --confirm` clears all comparisons for this library in one transaction. History and the explicit profile remain accessible.

## Storage and scoring

Import validates the Phase 1 manifest and regenerates each MIDI from its score to check its recorded digest. The library snapshots score events, engine, seed and digest. Reimporting the same logical batch returns its existing content-derived ID, independently of export path or JSON formatting. The library can reconstruct an exported MIDI without the original directory. Reconstruction requires the saved score to match the active encoder, verified by digest. SQLite identifies and versions the schema, uses foreign keys and serializes writes. The application rejects unsupported versions and databases owned by other applications.

The ranker uses normalized measures of note density, offbeat onsets, pitch span, large melodic leaps, simultaneous onsets, tempo, scale and instrument identity. The features are bounded by fixed musical units. The regularized logistic model learns winner-minus-loser feature differences. The penalty shrinks estimates more strongly when eight or fewer decisive observations are available. Ties and skips are counted but excluded from fitting. Learned weights are rebuilt from a consistent SQLite snapshot on each ranking call, including after restart. With no comparisons, ranking uses the explicit prior. Equal scores use candidate number as the tie breaker. A rank operation changes only ordering, with no effect on the stored scores or generator.

## Held-out synthetic validation

The runnable experiment generated four candidates each for eight training prompts and eight different held-out prompts and seeds. It used the same candidate pool for each ranking policy. A simulated listener valued density and offbeats and penalized large leaps. Pair sides were randomized with a fixed seed. The model saw 44 decisive training comparisons and four ties. It received zero votes from the held-out prompts. Of the 48 held-out comparisons, eight were simulated ties.

| Policy | Correct among 40 decisive held-out pairs |
| --- | ---: |
| Cold start, zero explicit weights | 17 / 40 (42.5%) |
| Learned pairwise ranker | 34 / 40 (85.0%) |

The difference is **42.5 percentage points** for this fixture. Eighteen pairs flipped in favor of the learned ordering and one in favor of the cold-start ordering. The synthetic listener uses features the ranker can represent and comparisons share prompts and candidates, so no independent-sample confidence interval or human quality claim follows from this run.

Run again with `uv run --locked python benchmarks/phase2_preferences.py`.

## Proposed listening pilot

Create each participant's library separately. Use identical versioned candidate sets, durations and synth settings for both policies. Collect training A/B comparisons with neutral names and seeded side randomization, then score first-choice policy recommendations on disjoint prompts against that participant's blinded preferences. For policy agreement, record agreement without replaying the same MIDI against itself. Record ties, skips, repeated listens, overall privacy consent and the count of decisive trials. Predeclare the held-out unit at prompt level. In a multi-listener pilot, use a paired analysis with listener/prompt clustering and report absolute differences and uncertainty. No human pilot was run in this phase.
