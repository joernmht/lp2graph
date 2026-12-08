# CLAUDE.md: lp2graph

Guidance for Claude Code working in this repository.

## What this is

`lp2graph` is **LP2Graph as the raiLPminer study (Paper 0) uses it**: a language model
fills a fixed record of a generated optimization model; the record is a bipartite
variable-equation graph; a notation gate and seven deterministic checks decide
whether the answer states a usable MILP. Read `docs/approach.md` (the method) and
`docs/history.md` (pilot 2025, rerun 2026, and why versions 0.1 to 0.6 of this package
were a different library, now `mp2graph`).

```
notation.py   gate: 3 of 5 operator groups, before any request
parser.py     record classes + JSON schema, prompts, request body, reply repairs
client.py     Completer protocol + stdlib OpenAI-compatible client
metrics.py    graph metrics, coherent core
checks.py     seven checks (stage), levels, 2025 acceptance (classify), graph_text/graph_reply
instrument.py 54 parser validation cases with known structure
cli.py        lp2graph gate | parse | check | schema | fingerprint
```

## Hard rules

- **Do not change what the method computes** without a reason the study's records
  support. The source of truth is raiLPminerStudy (`~/raiLPminerStudy`, `genstudy/`);
  `tools/check_against_study.py` must report 0 mismatches over its stored records, and
  `tests/test_checks_and_cli.py` pins the prompt and schema hashes.
- The record classes (`Variable`, `Equation`, `ObjectiveFunction`, `Constraint`,
  `Model`) carry **no docstrings**: pydantic would put them into the JSON schema.
- This is not MP2Graph. Paper 1's deterministic library lives in `~/mp2graph`
  (github.com/joernmht/mp2graph); never add its code here.
- Releases (tags, PyPI) need Joern's go. `legacy/` is provenance only: never import it.

## Running tests / lint / types here

Not pip-installed in this environment; prefix with `PYTHONPATH=src`:

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m ruff check src tests tools && PYTHONPATH=src python3 -m ruff format --check src tests tools
PYTHONPATH=src python3 -m mypy
PYTHONPATH=src:$HOME/raiLPminerStudy python3 tools/check_against_study.py ~/raiLPminerStudy/studies/paper0_2026/study.toml
```

## Releasing

Trusted publishing (`release.yml`, environment `pypi` with Joern as required
reviewer, `v*.*.*` tags only). Bump `version` in `pyproject.toml` and `__version__`,
push, wait for green CI, tag `vX.Y.Z` (his go), the publish job waits for his
approval, then `gh release create`.

## Conventions

`from __future__ import annotations`; frozen dataclasses; explicit `__all__`; module
docstrings say why the module exists; adapted files credit raiLPminerStudy; text I/O
passes `encoding="utf-8"`; no em-dashes in prose, US spelling.
