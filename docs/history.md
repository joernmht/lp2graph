# History: three things called LP2Graph

## 2025: the pilot

The raiLPminer pilot (2025) introduced LP2Graph: a language model, driven through
PydanticAI, parsed each generated answer into the classes `Model`, `Variable`,
`ObjectiveFunction` and `Constraint`, and structural metrics on the resulting
variable-equation graph decided acceptance (completeness times coherence) and
selected a diverse subset (minimal size, diameter, constraint-variable ratio). The
code is in [raiLPminerExperimentation](https://github.com/joernmht/raiLPminerExperimentation),
tag `raiLPminer-v1-2025` (commit `64b3b36`, branch `legacy/raiLPminer-2025`), which
the pilot manuscript cites. `legacy/extracted_flat/` in this repository is a
verbatim first-pass copy of its graphing and metrics code (MIT), kept for
provenance; it is not part of the package (see `docs/extraction-report.md`).

An audit of the pilot's records in 2026 found what the rerun had to change:

- the parser rebuilt its objects from their Python representation with `exec`;
- the record had no way to say that a text states no model, and the parser built
  complete graphs for 233 prose answers;
- the record required exactly one objective, so a missing objective could not be
  observed;
- nothing recorded variable domains or nonlinear equations, so an LP or a model with
  an absolute value in its objective could be accepted as a MILP;
- the operator check ran after parsing, as a correction of the completeness score;
- the manuscript's completeness equation differed from what the code computed.

## 2026: the rerun ("LP2Graph v2"), this library

The rerun of the study (raiLPminerStudy, 2026) keeps the pilot's design and field
names and fixes the points above: `ContainsFormulation`, a list of objectives,
`Domain` and `Linear`; validation with pydantic and no `exec`; the notation gate
before the parser; the completeness rule the code computed, stated as such; the
coherent core and the seven checks decided after the runs and recorded in the
study's analysis plan; a parser validated on 54 cases of known structure. This
library is that step, extracted from the study's `genstudy` package without changing
what it computes ([approach.md](approach.md)).

## 2026-05 to 2026-12: the package name held a different method

From version 0.1 (May 2026) to 0.6, the PyPI package `lp2graph` and this repository
held a *deterministic* successor: a canonical typed-graph model of LP, MIP and MILP
formulations with a LaTeX codec, solvers, interop and mining extensions, written for
Paper 1 and later named MP2Graph. It shared the idea of a variable-equation graph
but replaced the language model by a deterministic reader. In December 2026 it moved,
with its full history, to [mp2graph](https://github.com/joernmht/mp2graph), and this
repository became the home of Paper 0's approach (version 0.7.0, continuing the version
line). Releases 0.3.0 to 0.5.0 of `lp2graph` on PyPI (0.6.0 was tagged, never released) are that successor and stay installable; the history of
this repository up to the hand-over keeps them.
