# legacy/

The verbatim first-pass copy of the graphing and metrics code of the **2025
raiLPminer pilot**, from
[`joernmht/raiLPminerExperimentation`](https://github.com/joernmht/raiLPminerExperimentation)
(MIT; the pilot's results are pinned to tag `raiLPminer-v1-2025`, commit `64b3b36`).
It is kept for provenance only: it is not part of the `lp2graph` package, not built,
linted or type-checked, and not imported anywhere.

The parser it contains rebuilds objects with `exec` and has none of the corrections
of the 2026 rerun; use the package (`src/lp2graph`) instead. See
[`docs/history.md`](../docs/history.md) and
[`docs/extraction-report.md`](../docs/extraction-report.md).
