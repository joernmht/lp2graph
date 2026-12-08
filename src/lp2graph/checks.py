"""From an answer to a usable MILP: the gate, the parser and seven checks in order.

Paper 0 (the raiLPminer study, 2026 rerun) runs seven deterministic checks on the
record of an answer, in a fixed order; a run leaves at the first check it fails:

1. the answer is not empty;
2. it passes the notation gate (:mod:`lp2graph.notation`) and the parser reports a
   formulation;
3. the parser returns a valid record (otherwise the failure counts against the
   instrument, not against the answer);
4. the record has exactly one objective function;
5. its coherent core (the connected component of the objective) holds at least one
   variable and one constraint;
6. every equation of the core is linear;
7. the core holds at least one binary or integer variable.

A usable MILP is *usable as written* when its core cut no constraint and *usable with
a warning* when it cut at least one: a detached constraint block usually means that
the answer misses a link (raiLPminerStudy, docs/adr/0005 and 0007).

:func:`stage` is the study's ``yield_stage`` (``genstudy/analyze.py``) on the same
fields; :func:`graph_text` runs the whole step for one answer and returns a
:class:`GraphRecord` with the fields the study stores per answer.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

from lp2graph.client import Completer
from lp2graph.metrics import CoreMetrics, GraphMetrics, core_metrics, graph_metrics
from lp2graph.notation import notation
from lp2graph.parser import GrapherSpec, Model, graph_answer, grapher_fingerprint, parse_reply

__all__ = [
    "CLASSES",
    "STAGES",
    "GraphRecord",
    "Level",
    "assess",
    "classify",
    "graph_reply",
    "graph_text",
    "level",
    "stage",
]

#: The checks in order; a run's stage is the first one it fails (``usable`` if none).
#: ``request_error`` and ``pending`` are states of a harness, kept so stages compare
#: one to one with the study's records.
STAGES = (
    "request_error",
    "empty_answer",
    "no_formulation",
    "unparsed",
    "objective_count",
    "no_core",
    "nonlinear",
    "no_integer",
    "usable",
    "pending",
)

Level = Literal["as_written", "with_warning", "not_usable"]

#: The acceptance classes of the 2025 pilot, fixed before the 2026 runs (pre-registered).
CLASSES = ("accepted", "incomplete", "incoherent", "both", "no_formulation", "unparsed")


def stage(
    answer: str,
    *,
    gate_passed: bool,
    metrics: GraphMetrics | None,
    core: CoreMetrics | None,
) -> str:
    """The first check of :data:`STAGES` that the answer fails, or ``usable``.

    ``metrics`` and ``core`` are ``None`` when the gate failed or the reply did not
    validate.
    """
    if not answer.strip():
        return "empty_answer"
    if not gate_passed:
        return "no_formulation"
    if metrics is None:
        return "unparsed"
    if not metrics.contains_formulation:
        return "no_formulation"
    if metrics.n_objectives != 1:
        return "objective_count"
    if core is None or not core.has_core:
        return "no_core"
    if not core.linear:
        return "nonlinear"
    if not core.integral:
        return "no_integer"
    return "usable"


def classify(*, gate_passed: bool, metrics: GraphMetrics | None) -> str:
    """The 2025 acceptance rule: complete (every variable in two equations) and coherent.

    ``accepted`` needs exactly one objective, a variable and a constraint, every
    variable in at least two equations and a connected graph; the other classes say
    which part failed. The study reports this rule next to the seven checks
    (raiLPminerStudy ``genstudy/analyze.py``, ``classify``).
    """
    if not gate_passed:
        return "no_formulation"
    if metrics is None:
        return "unparsed"
    if not metrics.contains_formulation:
        return "no_formulation"
    complete, coherent = metrics.complete_struct, metrics.coherent
    if complete and coherent:
        return "accepted"
    if not complete and not coherent:
        return "both"
    return "incomplete" if not complete else "incoherent"


def level(stage_: str, core: CoreMetrics | None) -> Level:
    """Usable as written, usable with a warning (the core cut a constraint), not usable."""
    if stage_ != "usable" or core is None:
        return "not_usable"
    return "with_warning" if core.cut_constraints > 0 else "as_written"


@dataclass(frozen=True)
class GraphRecord:
    """Everything the step records for one answer (the study's graph row, plus the verdict)."""

    notation_groups: tuple[str, ...]
    notation_coverage: float
    gate_passed: bool
    model: Model | None
    metrics: GraphMetrics | None
    core: CoreMetrics | None
    stage: str
    level: Level
    error: str | None
    repairs: tuple[str, ...]
    reply: str | None
    request: dict[str, Any] | None
    grapher: str | None
    grapher_prompts: dict[str, str]

    @property
    def usable(self) -> bool:
        return self.level != "not_usable"

    @property
    def acceptance_2025(self) -> str:
        """The pilot's acceptance class (:func:`classify`)."""
        return classify(gate_passed=self.gate_passed, metrics=self.metrics)

    def to_dict(self) -> dict[str, Any]:
        """A JSON-ready dict (sorted keys when dumped with ``sort_keys=True``)."""
        out = asdict(self)
        out["model"] = self.model.model_dump() if self.model else None
        out["notation_groups"] = list(self.notation_groups)
        out["repairs"] = list(self.repairs)
        return out


def assess(answer: str, model: Model | None) -> tuple[str, Level]:
    """Stage and level of an answer whose record is ``model`` (``None``: unparsed)."""
    rec = _record(answer, model, error=None, repairs=(), reply=None, request=None, grapher=None)
    return rec.stage, rec.level


def _record(
    answer: str,
    model: Model | None,
    *,
    error: str | None,
    repairs: tuple[str, ...],
    reply: str | None,
    request: dict[str, Any] | None,
    grapher: str | None,
) -> GraphRecord:
    gate = notation(answer)
    metrics = graph_metrics(model) if model is not None else None
    core = core_metrics(model) if model is not None else None
    s = stage(answer, gate_passed=gate.passed, metrics=metrics, core=core)
    return GraphRecord(
        notation_groups=gate.groups,
        notation_coverage=gate.coverage,
        gate_passed=gate.passed,
        model=model,
        metrics=metrics,
        core=core,
        stage=s,
        level=level(s, core),
        error=error,
        repairs=repairs,
        reply=reply,
        request=request,
        grapher=grapher,
        grapher_prompts=grapher_fingerprint(),
    )


def graph_text(answer: str, grapher: GrapherSpec, client: Completer) -> GraphRecord:
    """Gate, parse (one request, only when the gate passes) and check one answer."""
    if not answer.strip() or not notation(answer).passed:
        return _record(answer, None, error=None, repairs=(), reply=None, request=None, grapher=None)
    res = graph_answer(client, grapher, answer)
    return _record(
        answer,
        res.model,
        error=res.error,
        repairs=res.repairs,
        reply=res.content,
        request=res.request,
        grapher=grapher.served_id,
    )


def graph_reply(answer: str, reply: str) -> GraphRecord:
    """Check an answer from a parser reply obtained elsewhere (no request is sent).

    This is how the study re-reads its stored replies with the current repairs.
    """
    if not answer.strip() or not notation(answer).passed:
        return _record(answer, None, error=None, repairs=(), reply=None, request=None, grapher=None)
    repairs: list[str] = []
    try:
        model: Model | None = parse_reply(reply, repairs)
        error = None
    except ValueError as exc:
        model, error = None, str(exc)
    return _record(
        answer,
        model,
        error=error,
        repairs=tuple(repairs),
        reply=reply,
        request=None,
        grapher=None,
    )
