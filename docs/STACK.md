# Software stack: lp2graph (0.7.x, LP2Graph of Paper 0)

Last reviewed: 2026-12-21 (quality pass, functional suitability).

## Language and runtime

- Python >= 3.11 (CI: 3.11, 3.12, 3.13 on ubuntu and macOS).
- Build backend: hatchling; `src/` layout; typed (`py.typed`).

## Dependencies

| Package | Kind | Used for |
|---|---|---|
| pydantic >= 2.6 | runtime (the only one) | the record classes and their JSON schema (`parser.py`) |
| standard library (`urllib`, `http.client`, `json`, `hashlib`, `re`) | runtime | the OpenAI-compatible client, the prompt hashes, the repairs |
| pytest, pytest-cov, ruff (>=0.15.12,<0.16), mypy, pre-commit | `dev` extra | gates |
| raiLPminerStudy (`genstudy`) | CI only, checked out | the replay `tools/check_against_study.py` |

No optional extras, no lazy imports: the method needs nothing but pydantic.

## Modules and entry points

| Module | Role |
|---|---|
| `notation.py` | the notation gate (3 of 5 operator groups) |
| `parser.py` | record classes, schema, prompts (version 2026.10.5), request body, `parse_reply` repairs |
| `client.py` | `Completer` protocol, `OpenAICompatibleClient`, `EndpointError` |
| `metrics.py` | graph metrics, coherent core |
| `checks.py` | the seven checks (`stage`), `level`, `classify` (2025), `graph_text`, `graph_reply` |
| `instrument.py` | 54 parser validation cases with known structure |
| `cli.py` | console script `lp2graph gate | parse | check | schema | fingerprint` (exit codes: ADR-0002) |

`legacy/` is provenance only (never imported, excluded from ruff and mypy).

## Commands

```bash
PYTHONPATH=src python3 -m pytest -q
PYTHONPATH=src python3 -m ruff check src tests tools
PYTHONPATH=src python3 -m ruff format --check src tests tools
PYTHONPATH=src python3 -m mypy            # strict, src/lp2graph
PYTHONPATH=src:$HOME/raiLPminerStudy python3 tools/check_against_study.py \
    ~/raiLPminerStudy/studies/paper0_2026/study.toml   # must say 0 mismatches
```

CI (`.github/workflows/ci.yml`): `lint` (ruff check, format check, mypy) independent of
`test` (6-cell matrix + CLI smoke) and `study-replay`. Release: `release.yml`, trusted
publishing on `v*.*.*` tags, needs Joern's approval.

## Watch list

- pydantic: the JSON schema it emits is part of the parser prompt and is pinned by its
  hash (`tests/test_checks_and_cli.py`); a pydantic release that changes
  `model_json_schema()` output breaks the pin, not the method. The floor 2.6 is not
  tested in CI (STYLE.md section 4, "a dependency floor is a claim").
