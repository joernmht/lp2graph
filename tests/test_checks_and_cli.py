"""The seven checks, the levels, the end-to-end step with a fake endpoint, the client, the CLI."""

from __future__ import annotations

import io
import json
import urllib.request
from collections.abc import Mapping
from typing import Any

import pytest

import lp2graph
from lp2graph import cli
from lp2graph.client import EndpointError, OpenAICompatibleClient

#: The study's parser prompts and schema (raiLPminerStudy, prompt version 2026.10.5).
#: A change here changes what the parser is asked, so records stop being comparable.
STUDY_FINGERPRINT = {
    "GRAPHER_SYSTEM": "52108da784b8f04e558788de5dd4647e48f0bb653b76c732eccc33315264abbb",
    "GRAPHER_TASK": "72ca43e471c47fb03b7959b1cc9eb57546f77aca2a3d92cc993a5908df9744cd",
    "MODEL_SCHEMA": "caeb5f137fa99338cc2418f7b311071e801cff573e40e648516b86069704fe8c",
    "PROMPT_MODE_FINAL": "b2c8a2a681cd014af2883c1fc35e00b19744fbbfac607fcbb7f16c2cb0075940",
    "PROMPT_MODE_FORM": "59c626d351ef5dbee556c45c9f77247d11c5ccde3186020eeecbee49e44493e5",
    "TEMPLATE_FINAL": "b30e2d06145db7cca49b980395070eab1b4bdc0e508bb1465e0f9b159270d427",
    "TEMPLATE_FORM": "fcaca93a60104f6d4ae8d66be542f006c1053ab60e99ff55804f89476fd35616",
    "version": "2026.10.5",
}

ANSWER = r"""Minimize \sum_{i} c_i x_i subject to
x_i + y_i \le 1 \forall i,  y_i \ge 0, x_i binary."""


def _var(n: int, domain: str = "continuous") -> dict[str, Any]:
    return {"Number": n, "Abbreviation": f"v{n}", "Name": "", "Description": "", "Domain": domain}


def _eq(n: int, refs: list[int], linear: bool = True) -> dict[str, Any]:
    return {
        "Name": "",
        "Number": n,
        "equation": "",
        "description": "",
        "VariablesIncluded": refs,
        "Linear": linear,
    }


def _reply(**over: Any) -> str:
    rec: dict[str, Any] = {
        "ContainsFormulation": True,
        "variablesInModel": [_var(1, "binary"), _var(2)],
        "objective_functions": [_eq(0, [1])],
        "constraints": [_eq(1, [1, 2])],
    }
    rec.update(over)
    return json.dumps(rec)


class FakeCompleter:
    def __init__(self, reply: str) -> None:
        self.reply = reply
        self.bodies: list[Mapping[str, Any]] = []

    def complete(self, body: Mapping[str, Any]) -> str:
        self.bodies.append(body)
        return self.reply


def test_fingerprint_is_the_studys() -> None:
    assert lp2graph.grapher_fingerprint() == STUDY_FINGERPRINT


def test_usable_as_written() -> None:
    rec = lp2graph.graph_reply(ANSWER, _reply())
    assert (rec.stage, rec.level, rec.usable) == ("usable", "as_written", True)


def test_detached_constraint_is_a_warning() -> None:
    reply = _reply(
        variablesInModel=[_var(1, "binary"), _var(2), _var(3)],
        constraints=[_eq(1, [1, 2]), _eq(2, [3])],
    )
    rec = lp2graph.graph_reply(ANSWER, reply)
    assert (rec.stage, rec.level) == ("usable", "with_warning")
    assert rec.core is not None and rec.core.cut_constraints == 1


@pytest.mark.parametrize(
    ("over", "expected"),
    [
        ({"ContainsFormulation": False}, "no_formulation"),
        ({"objective_functions": []}, "objective_count"),
        ({"constraints": []}, "no_core"),
        ({"constraints": [_eq(1, [1, 2], linear=False)]}, "nonlinear"),
        ({"variablesInModel": [_var(1), _var(2)]}, "no_integer"),
    ],
)
def test_each_check_in_order(over: dict[str, Any], expected: str) -> None:
    rec = lp2graph.graph_reply(ANSWER, _reply(**over))
    assert rec.stage == expected
    assert rec.level == "not_usable"


def test_empty_prose_and_unparsed() -> None:
    assert lp2graph.graph_reply("  ", _reply()).stage == "empty_answer"
    assert lp2graph.graph_reply("We would minimise delay.", _reply()).stage == "no_formulation"
    rec = lp2graph.graph_reply(ANSWER, "not json")
    assert rec.stage == "unparsed" and rec.error is not None


def test_graph_text_sends_one_request_only_past_the_gate() -> None:
    fake = FakeCompleter(_reply())
    spec = lp2graph.GrapherSpec("org/parser")
    rec = lp2graph.graph_text(ANSWER, spec, fake)
    assert rec.stage == "usable" and len(fake.bodies) == 1
    assert fake.bodies[0] == lp2graph.grapher_body(spec, ANSWER)
    assert rec.request == fake.bodies[0] and rec.grapher == "org/parser"
    prose = lp2graph.graph_text("Trains should wait less.", spec, fake)
    assert prose.stage == "no_formulation" and len(fake.bodies) == 1


def test_record_is_json_ready_and_deterministic() -> None:
    a = json.dumps(lp2graph.graph_reply(ANSWER, _reply()).to_dict(), sort_keys=True)
    b = json.dumps(lp2graph.graph_reply(ANSWER, _reply()).to_dict(), sort_keys=True)
    assert a == b


def test_assess_matches_graph_reply() -> None:
    model = lp2graph.parse_reply(_reply())
    assert lp2graph.assess(ANSWER, model) == ("usable", "as_written")
    assert lp2graph.assess(ANSWER, None) == ("unparsed", "not_usable")


class _Resp(io.BytesIO):
    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()


def test_client_posts_body_and_returns_content(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_urlopen(req: urllib.request.Request, timeout: float) -> _Resp:
        seen["url"] = req.full_url
        seen["auth"] = req.get_header("Authorization")
        seen["body"] = json.loads(req.data)  # type: ignore[arg-type]
        payload = {"choices": [{"message": {"content": "hello"}}]}
        return _Resp(json.dumps(payload).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    client = OpenAICompatibleClient("https://example.invalid/v1/", "k")
    assert client.complete({"model": "m"}) == "hello"
    assert seen == {
        "url": "https://example.invalid/v1/chat/completions",
        "auth": "Bearer k",
        "body": {"model": "m"},
    }


def test_client_malformed_body(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout: _Resp(b'{"x": 1}'))
    with pytest.raises(EndpointError):
        OpenAICompatibleClient("https://example.invalid", "k").complete({})


def test_cli_gate_check_schema_fingerprint(
    tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    answer = tmp_path / "a.txt"
    answer.write_text(ANSWER, encoding="utf-8")
    reply = tmp_path / "r.json"
    reply.write_text(_reply(), encoding="utf-8")
    assert cli.main(["gate", str(answer)]) == 0
    assert json.loads(capsys.readouterr().out)["passed"] is True
    assert cli.main(["check", str(answer), str(reply)]) == 0
    assert json.loads(capsys.readouterr().out)["stage"] == "usable"
    assert cli.main(["schema"]) == 0
    assert json.loads(capsys.readouterr().out) == lp2graph.MODEL_SCHEMA
    assert cli.main(["fingerprint"]) == 0
    assert json.loads(capsys.readouterr().out) == STUDY_FINGERPRINT


def test_acceptance_2025() -> None:
    assert lp2graph.graph_reply(ANSWER, _reply()).acceptance_2025 == "incomplete"
    both_used = _reply(objective_functions=[_eq(0, [1, 2])])
    assert lp2graph.graph_reply(ANSWER, both_used).acceptance_2025 == "accepted"
    assert lp2graph.graph_reply("prose only", _reply()).acceptance_2025 == "no_formulation"
    assert lp2graph.graph_reply(ANSWER, "{").acceptance_2025 == "unparsed"
