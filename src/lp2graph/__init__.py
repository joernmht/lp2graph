"""lp2graph: LP2Graph as the raiLPminer study (Paper 0) uses it.

A language model fills a fixed record of a generated optimization model (variables,
objective functions, constraints, and which variables each equation contains); the
record is a bipartite variable-equation graph, and deterministic checks decide from
it whether the answer states a usable MILP. A notation gate keeps prose away from
the parser.

    >>> from lp2graph import GrapherSpec, OpenAICompatibleClient, graph_text
    >>> client = OpenAICompatibleClient("https://example.org/v1", api_key)  # doctest: +SKIP
    >>> rec = graph_text(answer, GrapherSpec("google/gemma-4-26B-A4B-it"), client)  # doctest: +SKIP
    >>> rec.stage, rec.level  # doctest: +SKIP
    ('usable', 'as_written')

This library was the home of a different, later method up to version 0.6: the
deterministic typed-graph representation of Paper 1, now ``mp2graph``
(https://github.com/joernmht/mp2graph).
"""

from __future__ import annotations

from lp2graph.checks import (
    CLASSES,
    STAGES,
    GraphRecord,
    Level,
    assess,
    classify,
    graph_reply,
    graph_text,
    level,
    stage,
)
from lp2graph.client import Completer, EndpointError, OpenAICompatibleClient
from lp2graph.metrics import (
    CoreMetrics,
    GraphMetrics,
    build_graph,
    core_metrics,
    core_model,
    graph_metrics,
)
from lp2graph.notation import OPERATOR_GROUPS, NotationResult, notation
from lp2graph.parser import (
    GRAPHER_PROMPT_VERSION,
    MODEL_SCHEMA,
    Constraint,
    Equation,
    GrapherSpec,
    GraphingResult,
    Model,
    ObjectiveFunction,
    Variable,
    graph_answer,
    grapher_body,
    grapher_fingerprint,
    parse_reply,
)

__version__ = "0.7.0"

__all__ = [
    "CLASSES",
    "GRAPHER_PROMPT_VERSION",
    "MODEL_SCHEMA",
    "OPERATOR_GROUPS",
    "STAGES",
    "Completer",
    "Constraint",
    "CoreMetrics",
    "EndpointError",
    "Equation",
    "GraphMetrics",
    "GraphRecord",
    "GrapherSpec",
    "GraphingResult",
    "Level",
    "Model",
    "NotationResult",
    "ObjectiveFunction",
    "OpenAICompatibleClient",
    "Variable",
    "__version__",
    "assess",
    "build_graph",
    "classify",
    "core_metrics",
    "core_model",
    "graph_answer",
    "graph_metrics",
    "graph_reply",
    "graph_text",
    "grapher_body",
    "grapher_fingerprint",
    "level",
    "notation",
    "parse_reply",
    "stage",
]
