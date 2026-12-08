# ADR-0001: lp2graph is the operationalization of Paper 0's LP2Graph

**Status:** accepted (2026-12-08, Joern)

## Context

Until version 0.6 this repository held MP2Graph, the deterministic method of Paper 1,
under the name lp2graph. Paper 0 (the raiLPminer study) never used that library: the
2025 pilot had its own PydanticAI parser, and the 2026 rerun has its own parser step
in raiLPminerStudy (`genstudy/graphing.py`), whose rules forbid the lp2graph library.
The name LP2Graph, however, comes from Paper 0. Joern, 2026-12-08: "We want lp2graph
to be the operationalisation of paper 0. Document that properly. Remove the mp2graph
parts in LP2Graph. We'll put the lp2graph step code from paper 0 into that library
and make it usable."

## Decision

- MP2Graph moves to github.com/joernmht/mp2graph with the full history (PyPI
  `mp2graph`). Nothing of it stays in this repository's tree; the history keeps it.
- This repository holds LP2Graph as the 2026 rerun defines it: the record, the
  notation gate, the parser request and its repairs, the metrics, the coherent core,
  the seven checks and their levels, the 2025 acceptance rule and the parser
  validation cases, as a library with no dependency but pydantic.
- The code is taken from raiLPminerStudy unchanged in what it computes. The record
  classes, prompts and schema are kept verbatim (pinned by their hashes), and a
  replay of every stored study record must agree (`tools/check_against_study.py`).
- The study's harness (pacing, budgets, workflows, run store, analysis) stays in
  raiLPminerStudy. The library's client is minimal and replaceable.
- The version line continues (Joern, 2026-12-08): the first release of this library is
  0.7.0. It breaks every import of 0.6 and earlier, which 0.x allows; the CHANGELOG
  says so first. mp2graph continues the same line from 0.7.0 for the moved library.

## Consequences

- Dependents of `lp2graph` 0.x (raiLParchitectCode, decisions4railwayOps, the lab)
  must move to `mp2graph` or pin `lp2graph<0.7` before lp2graph 0.7.0 is released.
- raiLPminerStudy may later depend on this library instead of carrying its own copy;
  the replay is the test that such a switch changes nothing.
