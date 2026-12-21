"""Edge cases where the library broke its own contract (quality pass 2026-12-21).

* ``parse_reply`` documents ``ValueError`` for every bad reply; a reply nested deeper
  than the recursion limit (a decoder looping on ``[``) raised ``RecursionError`` and
  crashed ``graph_reply``/``graph_answer`` instead of recording ``unparsed``.
* ``OpenAICompatibleClient`` documents ``EndpointError``; a body cut short or a reset
  connection while reading leaked ``IncompleteRead``/``ConnectionResetError``.
* The CLI exited 0 for an answer that is not a usable MILP and showed a traceback for
  a missing file or a failed endpoint (ADR-0002).
"""

from __future__ import annotations

import http.client
import json
import urllib.request
from pathlib import Path
from typing import Any

import pytest

import lp2graph
from lp2graph import cli
from lp2graph.client import EndpointError, OpenAICompatibleClient

ANSWER = r"""Minimize \sum_{i} c_i x_i subject to
\sum_{i} a_i x_i \ge b, x_i \le 1 \forall i, x_i binary."""


@pytest.mark.parametrize("reply", ["[" * 100_000, '{"a":' * 100_000])
def test_deeply_nested_reply_is_unparsed_not_a_crash(reply: str) -> None:
    with pytest.raises(ValueError, match="nested too deeply"):
        lp2graph.parse_reply(reply)
    rec = lp2graph.graph_reply(ANSWER, reply)
    assert rec.stage == "unparsed" and rec.error == "reply is not JSON: nested too deeply"


class _Broken:
    def __init__(self, exc: BaseException) -> None:
        self.exc = exc

    def __enter__(self) -> _Broken:
        return self

    def __exit__(self, *a: object) -> None:
        return None

    def read(self) -> bytes:
        raise self.exc


@pytest.mark.parametrize(
    "exc", [http.client.IncompleteRead(b"{"), ConnectionResetError("reset by peer")]
)
def test_client_failures_while_reading_are_endpoint_errors(
    monkeypatch: pytest.MonkeyPatch, exc: BaseException
) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: _Broken(exc))
    with pytest.raises(EndpointError):
        OpenAICompatibleClient("https://example.invalid/v1", "k").complete({})


def _files(tmp_path: Path, reply: str) -> tuple[str, str]:
    a, r = tmp_path / "a.txt", tmp_path / "r.json"
    a.write_text(ANSWER, encoding="utf-8")
    r.write_text(reply, encoding="utf-8")
    return str(a), str(r)


def test_cli_check_exits_1_when_not_usable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    a, r = _files(tmp_path, "{")
    assert cli.main(["check", a, r]) == 1
    assert json.loads(capsys.readouterr().out)["stage"] == "unparsed"


def test_cli_missing_file_is_one_line_exit_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["gate", str(tmp_path / "nope.txt")]) == 3
    err = capsys.readouterr().err
    assert err.startswith("lp2graph gate: error:") and "Traceback" not in err
    with pytest.raises(FileNotFoundError):
        cli.main(["--debug", "gate", str(tmp_path / "nope.txt")])


def test_cli_parse_without_key_or_endpoint_exits_3(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    a, _ = _files(tmp_path, "")
    base = ["parse", a, "--base-url", "https://example.invalid/v1", "--model", "m"]
    monkeypatch.delenv("LP2G_TEST_KEY", raising=False)
    assert cli.main([*base, "--api-key-env", "LP2G_TEST_KEY"]) == 3
    assert "LP2G_TEST_KEY is not set" in capsys.readouterr().err

    def fail(*a: Any, **k: Any) -> Any:
        raise ConnectionRefusedError("refused")

    monkeypatch.setenv("LP2G_TEST_KEY", "k")
    monkeypatch.setattr(urllib.request, "urlopen", fail)
    assert cli.main([*base, "--api-key-env", "LP2G_TEST_KEY"]) == 3
    assert capsys.readouterr().err.startswith("lp2graph parse: error:")


def test_cli_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"lp2graph {lp2graph.__version__}"
