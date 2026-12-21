"""How the parser reaches a language model: any object with ``complete(body) -> str``.

The study ran its requests through a paced, retried, budgeted client of its own
(raiLPminerStudy ``genstudy/llm.py``), which belongs to the study's harness, not to
the method. The library needs only the reply text, so the parser takes a
:class:`Completer`. :class:`OpenAICompatibleClient` is a small one for any
OpenAI-compatible ``/chat/completions`` endpoint, written with the standard library
only; for pacing, retries or logging, wrap it or bring your own.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Mapping
from typing import Any, Protocol

__all__ = ["Completer", "EndpointError", "OpenAICompatibleClient"]


class Completer(Protocol):
    """Sends one chat-completions request body and returns the text of the first choice."""

    def complete(self, body: Mapping[str, Any]) -> str: ...


class EndpointError(RuntimeError):
    """The endpoint failed or answered with something that is not a completion.

    :class:`OpenAICompatibleClient` raises nothing else for a failed request, so a caller
    that records request errors (the study's ``request_error`` stage) needs one ``except``.
    """


class OpenAICompatibleClient:
    """POSTs the body to ``<base_url>/chat/completions`` and returns the first choice's text."""

    def __init__(self, base_url: str, api_key: str, *, timeout_s: float = 600.0) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self._api_key = api_key
        self.timeout_s = timeout_s

    def complete(self, body: Mapping[str, Any]) -> str:
        request = urllib.request.Request(
            self.url,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            raise EndpointError(f"HTTP {exc.code}: {detail}") from exc
        except (OSError, http.client.HTTPException, ValueError) as exc:
            # OSError covers URLError, TimeoutError and a connection reset while the body
            # is read; HTTPException an IncompleteRead. Every endpoint failure is one type.
            raise EndpointError(f"{type(exc).__name__}: {exc}") from exc
        try:
            return str(payload["choices"][0]["message"].get("content") or "")
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise EndpointError("malformed response body") from exc
