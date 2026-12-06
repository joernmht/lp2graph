"""A sum restricted relative to another index: ``\\sum_{q \\in S, q \\le s}``.

A running sum (the total up to the element of the row) is no sum over a whole
family. The canonical model states the restriction on the term
(``operator_where``); the codec, the solver back-end, the ground view and the
row reader all read it the same way.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from lp2graph import from_canonical_latex, to_canonical_latex
from lp2graph.core.model import SumRestriction, Term
from lp2graph.core.scope import AggregationError, restrictions_hold
from lp2graph.export.latex import to_latex
from lp2graph.mining.ingest import ingest_latex
from lp2graph.nl.describe import describe
from lp2graph.views import ground, hybrid, schema

_HEADER = r"""%@ meta id=running family=milp schema=0.1.0
%@ name :: running sum probe
%@ index S ordered=1 cyclic=0 :: stations
%@ index T ordered=0 cyclic=0 :: trains
%@ param cap shape=S kind=vector domain=- :: caps
%@ param M shape=- kind=big_m domain=- :: big M
%@ var D shape=S domain=non_negative role=primary drole=- lo=- hi=- :: dwell
%@ var Y shape=S,T domain=binary role=primary drole=- lo=- hi=- :: order
%@ obj sense=max name=total combination=sum :: total
%@ con run kind=linear domain=- indicator=- :: running sum
"""

_OBJ = r"  \max\quad & \sum_{s \in \mathcal{S}} D_{s} \tag{total} \\"
_RUN = (
    r"  & \sum_{q \in \mathcal{S}, q \leq s} D_{q} \le \mathit{cap}_{s} "
    r"\qquad \forall s \in \mathcal{S} \tag{run} \\"
)


def _doc(*rows: str, header: str = _HEADER) -> str:
    return header + "\\begin{align}\n" + "\n".join(rows) + "\n\\end{align}\n"


def _term(**kw: object) -> Term:
    base: dict[str, object] = {
        "ref": "D",
        "bindings": [{"index": "S", "expr": "q"}],
        "role": "lhs",
        "operator": "sum",
        "operator_over": ("S",),
    }
    return Term(**{**base, **kw})  # type: ignore[arg-type]


# --------------------------------------------------------------------------- model


def test_a_restriction_belongs_to_a_sum_and_to_a_dummy_the_term_uses() -> None:
    t = _term(operator_where=[{"index": "q", "restriction": "le_other", "other": "s"}])
    assert t.operator_where == (SumRestriction(index="q", restriction="le_other", other="s"),)
    with pytest.raises(ValidationError, match="restricts the loops of a sum"):
        _term(operator="none", operator_over=(), operator_where=t.operator_where)
    with pytest.raises(ValidationError, match="no binding"):
        _term(operator_where=[{"index": "k", "restriction": "le_other", "other": "s"}])
    with pytest.raises(ValidationError, match="with itself"):
        SumRestriction(index="q", restriction="lt_other", other="q")


def test_the_json_schema_knows_the_field() -> None:
    schema_file = Path(__file__).resolve().parents[1] / "schema" / "canonical.schema.json"
    validator = jsonschema.Draft202012Validator(json.loads(schema_file.read_text(encoding="utf-8")))
    f = from_canonical_latex(_doc(_OBJ, _RUN))
    validator.validate(json.loads(f.model_dump_json()))
    bad = json.loads(f.model_dump_json())
    bad["constraints"][0]["lhs"][0]["operator_where"][0]["restriction"] = "ordered_pair"
    assert list(validator.iter_errors(bad))


def test_restrictions_hold_compares_positions_and_refuses_an_unbound_index() -> None:
    t = _term(operator_where=[{"index": "q", "restriction": "lt_other", "other": "s"}])
    assert restrictions_hold(t, {"q": 0, "s": 1})
    assert not restrictions_hold(t, {"q": 1, "s": 1})
    with pytest.raises(AggregationError, match="neither the row nor the sum binds"):
        restrictions_hold(t, {"q": 1})
    assert restrictions_hold(_term(), {})


# --------------------------------------------------------------------------- codec


def test_the_codec_round_trips_a_restricted_sum() -> None:
    f = from_canonical_latex(_doc(_OBJ, _RUN))
    (term,) = f.constraints[0].lhs
    assert term.operator_over == ("S",)
    assert [(r.index, r.restriction, r.other) for r in term.operator_where] == [
        ("q", "le_other", "s")
    ]
    text = to_canonical_latex(f)
    assert r"\sum_{q \in \mathcal{S}, q \leq s} D_{q}" in text
    assert from_canonical_latex(text) == f
    assert to_canonical_latex(from_canonical_latex(text)) == text


@pytest.mark.parametrize(
    ("spelled", "relation"),
    [
        (r"q < s", "lt_other"),
        (r"q \le s", "le_other"),
        (r"q > s", "gt_other"),
        (r"q \geq s", "ge_other"),
        (r"q \neq s", "ne_other"),
    ],
)
def test_every_relation_is_read(spelled: str, relation: str) -> None:
    row = _RUN.replace(r"q \leq s", spelled)
    (term,) = from_canonical_latex(_doc(_OBJ, row)).constraints[0].lhs
    assert term.operator_where[0].restriction == relation


def test_a_restriction_on_an_index_nothing_binds_is_refused_by_name() -> None:
    with pytest.raises(ValueError, match="bound neither"):
        from_canonical_latex(_doc(_OBJ, _RUN.replace(r"q \leq s", r"q \leq k")))
    with pytest.raises(ValueError, match="does not sum over"):
        from_canonical_latex(_doc(_OBJ, _RUN.replace(r"q \leq s", r"k \leq s")))


# --------------------------------------------------------------------------- solving


def test_the_solver_grounds_the_running_sum() -> None:
    pytest.importorskip("pulp")
    from lp2graph.solve.grounder import solve
    from lp2graph.solve.instance import Instance

    instance = Instance(cardinalities={"S": 3, "T": 1}, parameters={"cap": [1, 2, 2.5], "M": 9})
    running = solve(from_canonical_latex(_doc(_OBJ, _RUN)), instance)
    assert running.status == "optimal"
    assert running.objective == pytest.approx(2.5)  # the last running sum is the total
    whole = solve(from_canonical_latex(_doc(_OBJ, _RUN.replace(r", q \leq s", ""))), instance)
    assert whole.objective == pytest.approx(1.0)  # every row bounds the whole sum


def test_the_ground_view_wires_only_the_summands() -> None:
    f = from_canonical_latex(_doc(_OBJ, _RUN))
    g = ground(f, cardinalities={"S": 3, "T": 1})
    per_row: dict[str, int] = {}
    for e in g.edges:
        if e.type == "ground_var_in_constraint" and "run" in e.src:
            per_row[e.src] = per_row.get(e.src, 0) + 1
    assert sorted(per_row.values()) == [1, 2, 3]  # rows s = 1, 2, 3 sum 1, 2, 3 dwell times


def test_the_views_and_the_descriptions_carry_the_restriction() -> None:
    f = from_canonical_latex(_doc(_OBJ, _RUN))
    for view in (schema(f), hybrid(f)):
        (op,) = [n for n in view.nodes if n.cls == "operator" and "run" in n.id]
        assert op.data["operator_where"] == [
            {"index": "q", "restriction": "le_other", "other": "s"}
        ]
    plain = from_canonical_latex(_doc(_OBJ, _RUN.replace(r", q \leq s", "")))
    (op,) = [n for n in schema(plain).nodes if n.cls == "operator" and "run" in n.id]
    assert "operator_where" not in op.data  # an unrestricted sum looks as it always did
    assert "q up to s" in describe(f)
    assert r"q \leq s" in to_latex(f)


# --------------------------------------------------------------------------- reader

_LETTERS = (
    "%@ letter s over=S :: index letter\n"
    "%@ letter q over=S :: index letter\n"
    "%@ letter t over=T :: index letter\n"
)


def _read(row: str) -> list[tuple[str, str, str]]:
    doc = _doc(_OBJ, "  & " + row + r" \tag{run} \\", header=_HEADER + _LETTERS)
    result = ingest_latex(doc, source="running.tex")
    assert result.ok, result.failures
    (constraint,) = result.formulation.constraints
    return [
        (r.index, r.restriction, r.other)
        for term in (*constraint.lhs, *constraint.rhs)
        for r in term.operator_where
    ]


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        (
            r"\sum_{q = 1}^{s} D_{q} \leq \mathit{cap}_{s} \forall s \in \mathcal{S}",
            [("q", "le_other", "s")],
        ),
        (
            r"\sum_{q = 1}^{s - 1} D_{q} \leq \mathit{cap}_{s} \forall s \in \mathcal{S}",
            [("q", "lt_other", "s")],
        ),
        (
            r"\sum_{q = s}^{S} D_{q} \leq \mathit{cap}_{s} \forall s \in \mathcal{S}",
            [("q", "ge_other", "s")],
        ),
        (
            r"\sum_{q = s + 1}^{S} D_{q} \leq \mathit{cap}_{s} \forall s \in \mathcal{S}",
            [("q", "gt_other", "s")],
        ),
        (
            r"\sum_{q \in \mathcal{S} : q \le s} D_{q} \leq \mathit{cap}_{s} "
            r"\forall s \in \mathcal{S}",
            [("q", "le_other", "s")],
        ),
        # a range over the whole family is a sum over the family, as before
        (r"\sum_{q = 1}^{S} D_{q} \leq M", []),
    ],
)
def test_the_reader_states_a_running_sum_as_a_restricted_sum(
    row: str, expected: list[tuple[str, str, str]]
) -> None:
    assert _read(row) == expected


def test_two_running_sums_of_one_variable_stay_two_terms() -> None:
    # Taken over the whole family both sums would be the same term, and the
    # widening guard refused the row. Restricted, they are what the row says.
    row = (
        r"\sum_{q = 1}^{s} D_{q} - \sum_{q = 1}^{s - 1} D_{q} \leq \mathit{cap}_{s} "
        r"\forall s \in \mathcal{S}"
    )
    assert _read(row) == [("q", "le_other", "s"), ("q", "lt_other", "s")]


def test_an_end_over_another_family_is_no_restriction() -> None:
    # t runs over the trains; positions of stations and trains do not compare
    row = r"\sum_{q = 1}^{t} D_{q} \leq M \forall t \in \mathcal{T}"
    assert _read(row) == []


def test_the_row_decides_once_all_its_letters_are_read() -> None:
    # No letter record: q takes its family from D, s from the quantifier that
    # follows the sum. The restriction is settled when the row is complete.
    doc = _doc(
        _OBJ,
        r"  & \sum_{q = 1}^{s} D_{q} \leq \mathit{cap}_{s} \forall s \in \mathcal{S} \tag{run} \\",
    )
    result = ingest_latex(doc, source="running.tex")
    assert result.ok, result.failures
    (term,) = result.formulation.constraints[0].lhs
    assert [(r.index, r.restriction, r.other) for r in term.operator_where] == [
        ("q", "le_other", "s")
    ]


def test_a_range_up_to_a_number_nobody_binds_stays_a_sum_over_the_family() -> None:
    # n is no index of the row (an objective has none): the range is the family
    doc = _doc(r"  \max\quad & \sum_{q = 1}^{n} D_{q} \tag{total} \\")
    result = ingest_latex(doc, source="running.tex")
    assert result.ok, result.failures
    (term,) = result.formulation.objective.terms
    assert term.operator_over == ("S",) and term.operator_where == ()
