# Contributing to lp2graph

lp2graph implements a fixed, published method: LP2Graph as the raiLPminer study uses
it. Contributions that keep it usable are welcome (bug fixes, a client that fits
another endpoint, documentation, packaging). A change to what it computes (a prompt,
the record, a repair, a metric, a check) is a new version of the method and needs a
reason that the study's records support.

## Setup

```bash
git clone https://github.com/joernmht/lp2graph
cd lp2graph
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
```

## Day-to-day commands

```bash
ruff check src tests tools     # lint
ruff format src tests tools    # format
mypy src/lp2graph              # strict type-check
pytest                         # tests
# the reference: replay the study's records (needs a raiLPminerStudy checkout)
PYTHONPATH=src:../raiLPminerStudy python tools/check_against_study.py \
    ../raiLPminerStudy/studies/paper0_2026/study.toml
```

CI runs all of them on Linux and macOS for Python 3.11 to 3.13.

## Rules

- The record classes carry no docstrings: pydantic would put them into the JSON
  schema, and the schema is part of the prompt.
- Deterministic everywhere except the parser request itself; sort before emitting.
- One logical change per PR, with a test. Update the docs when behavior changes.
- Semantic versioning; a change to what the method computes is at least a MINOR bump
  with a CHANGELOG entry that says which records it changes.

## License

By submitting code, you agree that your contribution is licensed under Apache 2.0
(matching the project license). No CLA required.
