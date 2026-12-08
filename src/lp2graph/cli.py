"""Command line: ``lp2graph gate | parse | check | schema | fingerprint``.

``parse`` sends one request to an OpenAI-compatible endpoint (key from an environment
variable); every other command is offline and deterministic.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from lp2graph.checks import graph_reply, graph_text
from lp2graph.client import OpenAICompatibleClient
from lp2graph.notation import notation
from lp2graph.parser import MODEL_SCHEMA, GrapherSpec, grapher_fingerprint


def _read(path: str) -> str:
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")


def _dump(obj: object) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lp2graph", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gate", help="Notation gate of an answer (offline).")
    g.add_argument("answer", help="Text file with the answer, or - for stdin.")

    p = sub.add_parser("parse", help="Gate, parse (one request) and check an answer.")
    p.add_argument("answer")
    p.add_argument("--base-url", required=True, help="OpenAI-compatible endpoint, e.g. .../v1")
    p.add_argument("--model", required=True, help="Served id of the parser model.")
    p.add_argument("--api-key-env", default="OPENAI_API_KEY")
    p.add_argument("--mode", default="schema", choices=("schema", "prompt", "template"))
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--max-tokens", type=int, default=8000)

    c = sub.add_parser("check", help="Check an answer from a stored parser reply (offline).")
    c.add_argument("answer")
    c.add_argument("reply", help="File with the parser's reply text.")

    sub.add_parser("schema", help="Print the record's JSON schema.")
    sub.add_parser("fingerprint", help="Print the hashes of the parser prompts and schema.")

    args = ap.parse_args(argv)
    if args.cmd == "gate":
        res = notation(_read(args.answer))
        _dump({"groups": list(res.groups), "coverage": res.coverage, "passed": res.passed})
        return 0 if res.passed else 1
    if args.cmd == "parse":
        key = os.environ.get(args.api_key_env)
        if not key:
            ap.error(f"environment variable {args.api_key_env} is not set")
        spec = GrapherSpec(args.model, seed=args.seed, max_tokens=args.max_tokens, mode=args.mode)
        rec = graph_text(_read(args.answer), spec, OpenAICompatibleClient(args.base_url, key))
        _dump(rec.to_dict())
        return 0
    if args.cmd == "check":
        _dump(graph_reply(_read(args.answer), _read(args.reply)).to_dict())
        return 0
    if args.cmd == "schema":
        _dump(MODEL_SCHEMA)
        return 0
    _dump(grapher_fingerprint())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
