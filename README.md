# lp2graph

[![ci](https://github.com/joernmht/lp2graph/actions/workflows/ci.yml/badge.svg)](https://github.com/joernmht/lp2graph/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/lp2graph.svg)](https://pypi.org/project/lp2graph/)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

**LP2Graph as the raiLPminer study uses it.** A language model reads a generated
answer and fills a fixed record of the optimization model it states: the decision
variables, the objective functions, the constraints, and which variables each
equation contains. The record is a bipartite variable-equation graph. Deterministic
checks on that graph decide whether the answer states a usable MILP, before any
solver or expert sees it. A notation gate keeps prose away from the parser.

This is the method of *raiLPminer: Steering of LLM-based rail optimization mining
machines* (Maurischat and Bešinović, "Paper 0"). The study's harness,
run records and analysis are in
[raiLPminerStudy](https://github.com/joernmht/raiLPminerStudy); this library is the
graphing step on its own, so that it can be used on any answer.

```bash
pip install lp2graph
```

```python
from lp2graph import GrapherSpec, OpenAICompatibleClient, graph_text

client = OpenAICompatibleClient("https://your-endpoint/v1", api_key)
parser = GrapherSpec("google/gemma-4-26B-A4B-it", mode="template")  # the study's parser
rec = graph_text(answer, parser, client)

rec.stage            # first check the answer fails, or "usable"
rec.level            # "as_written", "with_warning" or "not_usable"
rec.metrics          # size, edges, completeness, coherence, linearity, integrality, diameter
rec.core             # the coherent core: the objective's connected component
rec.acceptance_2025  # the 2025 pilot's acceptance class
```

Offline, with a parser reply you already have: `graph_reply(answer, reply)`. On the
command line: `lp2graph gate answer.txt`, `lp2graph check answer.txt reply.json`,
`lp2graph parse answer.txt --base-url ... --model ...`, `lp2graph schema`,
`lp2graph fingerprint`. Exit codes: 0 passed or usable, 1 not, 3 nothing was checked
(unreadable file, unset key, endpoint failure); see `lp2graph --help`.

## What it does

1. **Notation gate.** An answer passes when it contains at least three of five
   operator groups that written MILPs use (`<=`, `>=`, summation, universal
   quantification, "subject to"). An answer that fails it is "no formulation" and is
   never sent to the parser.
2. **Parser.** One request to a language model at temperature 0 with a fixed prompt
   and the record as a JSON schema or template. The reply is validated with pydantic;
   a few deterministic repairs (a code fence, an unescaped LaTeX backslash, a label
   copied as a number) are logged and change no node or edge.
3. **Graph and checks.** Seven checks in a fixed order: not empty; gate passed and
   formulation reported; valid record; exactly one objective; a coherent core with a
   variable and a constraint; every equation of the core linear; at least one binary
   or integer variable. A usable MILP whose core cut a constraint is *usable with a
   warning*: a detached block usually means the answer misses a link.

[docs/approach.md](docs/approach.md) defines every field, metric and check, and how
the parser was validated. [docs/history.md](docs/history.md) explains how this
version relates to the 2025 pilot and to the earlier contents of this repository.

## Reproducibility

The prompts, the schema and the repairs are those of the study (prompt version
2026.10.5); `lp2graph fingerprint` prints their hashes, and a test pins them.
[`tools/check_against_study.py`](tools/check_against_study.py) replays every stored
record of the study through this library: on the 1,200 graphed answers of
`studies/paper0_2026` it builds the same 1,200 requests and computes the same
records, metrics, coherent cores, stages and 2025 classes (839 usable MILPs, 81 of
them with a warning).

## Not this library: MP2Graph

Up to version 0.6, the `lp2graph` package was a different method: a deterministic
typed-graph representation of LP, MIP and MILP formulations with a LaTeX codec and
mining extensions, built for *Optimization Mining and Genealogy with MP2Graph*
(Paper 1). It moved, with its history, to
[**mp2graph**](https://github.com/joernmht/mp2graph) (`pip install mp2graph`).
Code that imports `lp2graph.core`, `lp2graph.codec` or `lp2graph.mining` needs
`mp2graph`, or `lp2graph<0.7`.

## AI disclaimer

This repository was developed with substantial assistance from AI coding tools
(primarily Anthropic's Claude). Code, documentation and results have been
reviewed by the author, who takes full responsibility for the content.

## License

Apache 2.0, see [LICENSE](LICENSE) and [NOTICE](NOTICE). `legacy/` holds the
first-pass copy of the 2025 pilot code (MIT), kept for provenance and not part of
the package.
