# The LP2Graph approach of Paper 0

This page documents LP2Graph as the raiLPminer study (Paper 0, 2026 rerun) defines and
uses it, and where each part lives in the library. The study's own record of every
decision is in [raiLPminerStudy](https://github.com/joernmht/raiLPminerStudy)
(`docs/adr/0001` to `0010`); the manuscript describes the step in its section on the
generation study.

## 1. The graph

A formulation is a bipartite graph `G = (N, E)`. Its nodes are the objective
functions, the constraints and the decision variables; an edge joins a variable to
every equation (objective or constraint) that contains it. An indexed family such as
`x_{ij}` is one node, and a constraint written once for all members of a set is one
node. Equations connect only to variables, never to each other. The graph holds no
sets and no parameters: the checks below need none.

## 2. The record (`lp2graph.parser`)

The parser fills a record whose classes and field names are those of the 2025 pilot,
plus the three fields the 2025 audit showed were missing:

| Class | Fields |
|---|---|
| `Model` | `ContainsFormulation` (new: the text states no model), `variablesInModel`, `objective_functions` (a list: 0, 1 or more; new), `constraints` |
| `Variable` | `Number`, `Abbreviation`, `Name`, `Description`, `Domain` (new: binary, integer, continuous or unknown) |
| `ObjectiveFunction`, `Constraint` (both an `Equation`) | `Name`, `Number`, `equation` (as text), `description`, `VariablesIncluded` (variable numbers), `Linear` (new) |

Text fields are capped (120 characters for symbols and names, 240 otherwise), so that
schema-constrained greedy decoding cannot loop while it copies an equation; no metric
reads a text field. `MODEL_SCHEMA` is the record's JSON schema with every `$ref`
inlined (some guided decoders reject `$defs`).

## 3. The notation gate (`lp2graph.notation`)

Five operator groups that written MILPs use: `le` (`<=`, `\le`, `\leq`, `\leqslant`,
`≤`, `⩽`), `ge` (likewise), `sum` (`\sum`, `sum_`, `∑`), `forall` (`\forall`, "for
all/each/every/any", `∀`) and `st` ("s.t.", "subject to", "such that"). The coverage
is the share of groups present; an answer passes when the coverage is above 0.5,
that is, three of five. The 2025 pilot applied the same groups after parsing, as a
correction of the completeness score; the rerun applies the gate before parsing, so
the parser never sees prose and cannot invent structure for it.

## 4. The parser (`lp2graph.parser`, `lp2graph.client`)

One chat-completions request per answer: a system prompt ("Report only what the text
states as mathematics ... Do not complete, repair, improve or invent anything."), a
task that explains each field, and the answer. `GrapherSpec` fixes the parser:

- `served_id`, `temperature` (0.0), `seed` (7), `max_tokens` (8000);
- `mode`: `schema` (the server constrains the decoding to `MODEL_SCHEMA`, optionally
  with a whitespace pattern), `prompt` (the schema travels in the prompt, before the
  text) or `template` (a JSON template with placeholders, which cannot be echoed back
  as a valid record).

The study's parser is `google/gemma-4-26B-A4B-it` in `template` mode, from a model
family that drafts none of the study's models. `grapher_body` builds the request;
`grapher_fingerprint` hashes every prompt text and the schema (prompt version
`2026.10.5`). Any object with `complete(body) -> str` can send it;
`OpenAICompatibleClient` is a minimal one for OpenAI-compatible endpoints.

`parse_reply` validates the reply and applies deterministic repairs, each one logged:
a code fence is removed; text after the first JSON object is ignored; a formula
written without its `equation` key gets the key back; lone LaTeX backslashes are
escaped (only when the reply fails on exactly that); an equation label copied as a
number keeps its digits (`18a`, `"5'"`); a schema echoed before the filled record is
skipped; keys are mapped onto the field names ignoring case and punctuation, unknown
keys dropped; over-long text fields are cut to their cap. A reply that only echoes
the schema, or that does not validate, is an error of the parser (the answer is
*unparsed*), never a property of the answer.

## 5. Metrics (`lp2graph.metrics`)

On the graph of a record (`graph_metrics`):

- **Completeness** (`complete_struct`): exactly one objective, at least one variable
  and one constraint, and every variable in at least two equations. This is what the
  2025 code computed; the 2025 manuscript's Equation (3) stated a different condition.
- **Coherence**: the graph is non-empty and connected.
- **Linearity**: every equation is linear. **Integrality**: at least one variable is
  binary or integer (an LP is not a MILP).
- **Complexity**: minimal size `max(nV,1) * max(nC,1)`, the constraint-variable ratio
  `nC/nV`, and the diameter (longest shortest path), defined for coherent graphs only.
- `dangling_references`: equation references to variable numbers the record does not
  declare (dropped from the graph and counted).

**The coherent core** (`core_model`, `core_metrics`): the connected component of the
objective. A block that shares no variable with the objective cannot change its
optimal value, only make the model infeasible, so the core is what the answer
optimizes. The core metrics record what was cut away (`cut_variables`,
`cut_constraints`).

## 6. From answer to usable MILP (`lp2graph.checks`)

Seven checks in a fixed order; an answer's `stage` is the first it fails:

| # | Check | Stage when it fails |
|---|---|---|
| 1 | the answer is not empty | `empty_answer` |
| 2 | it passes the gate and the parser reports a formulation | `no_formulation` |
| 3 | the parser returns a valid record | `unparsed` |
| 4 | exactly one objective function | `objective_count` |
| 5 | the core holds a variable and a constraint | `no_core` |
| 6 | every equation of the core is linear | `nonlinear` |
| 7 | the core holds a binary or integer variable | `no_integer` |

An answer that passes all seven is a usable MILP (`usable`). Its `level` is
`as_written` when the core cut no constraint and `with_warning` when it cut at least
one: a detached constraint block, such as a headway rule without the order variables
of the trains, usually means the answer misses a link. A warning is feedback for the
modeler or for a generating model, not a verdict. A variable whose domain is unknown
does not count as integer. An earlier rule also required every variable to occur in
two equations; four of six published formulations fail it for reasons of notation,
so it is not a check. It survives as the 2025 acceptance rule: `classify` and
`GraphRecord.acceptance_2025` give the pilot's classes (`accepted` = complete and
coherent; `incomplete`, `incoherent`, `both`, `no_formulation`, `unparsed`).

`graph_text` runs gate, parser and checks for one answer; `graph_reply` does the same
from a reply obtained elsewhere (this is how the study re-reads stored replies after
a repair changes); `assess` gives stage and level for a record you already have.

## 7. Validating a parser (`lp2graph.instrument`)

A parser is a measuring instrument and is validated like one, on 54 deterministic
test cases with known structure: six small railway MILPs (ordering trains on a
blocked single-track segment with big-M headways, delay propagation with
cancellations, platform assignment, rolling stock circulation, rerouting with route
capacities, timetable adjustment minimizing the largest deviation), each rendered as
a generated answer would be and

- kept as is (`identity`) or mutated in five ways with a known effect: objective
  removed, a variable used once, a detached constraint block, an absolute value in
  the objective, a constraint stated in words only;
- turned into a prose description and a refusal (both must yield no formulation);
- embedded in a long answer with a notation table, explanations and a code listing.

`instrument.cases()` yields each case with its text and the expected metrics;
`instrument.score(expected, predicted)` compares a parser's record with them. The
study chose its parser model and mode on these cases and, separately, against a hand
annotation of the six published formulations of its input papers.

## 8. Reproducibility

The library computes exactly what the study computes. A test pins the prompt and
schema hashes; `tools/check_against_study.py` replays every stored study record (see
the README) and must report 0 mismatches. A change to a prompt, the schema, a repair,
a metric or a check is a new method version: bump `GRAPHER_PROMPT_VERSION` for the
prompt and schema, and record the change in the CHANGELOG.
