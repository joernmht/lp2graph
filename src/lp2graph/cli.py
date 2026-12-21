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

from lp2graph import __version__
from lp2graph.checks import graph_reply, graph_text
from lp2graph.client import EndpointError, OpenAICompatibleClient
from lp2graph.notation import notation
from lp2graph.parser import MODEL_SCHEMA, GrapherSpec, grapher_fingerprint

__all__ = ["build_parser", "main"]

_EPILOG = """\
exit codes (docs/adr/0002-cli-exit-codes.md):
  0  gate passed / the answer is a usable MILP / schema or fingerprint printed
  1  gate failed / the answer is not usable (the record is still printed)
  2  usage error
  3  nothing was checked: an input file is unreadable, the API key variable is
     unset, or the endpoint failed (EndpointError); safe to re-run

environment:
  parse reads the API key from the variable named by --api-key-env
  (default OPENAI_API_KEY); no other command reads the environment.
"""


def _read(path: str) -> str:
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")


def _dump(obj: object) -> None:
    sys.stdout.write(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="lp2graph",
        description=__doc__,
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--version", action="version", version=f"lp2graph {__version__}")
    ap.add_argument("--debug", action="store_true", help="Show the traceback of an error.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("gate", help="Notation gate of an answer (offline).")
    g.add_argument("answer", help="Text file with the answer, or - for stdin.")

    p = sub.add_parser("parse", help="Gate, parse (one request) and check an answer.")
    p.add_argument("answer", help="Text file with the answer, or - for stdin.")
    p.add_argument("--base-url", required=True, help="OpenAI-compatible endpoint, e.g. .../v1")
    p.add_argument("--model", required=True, help="Served id of the parser model.")
    p.add_argument("--api-key-env", default="OPENAI_API_KEY")
    p.add_argument("--mode", default="schema", choices=("schema", "prompt", "template"))
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--max-tokens", type=int, default=8000)

    c = sub.add_parser("check", help="Check an answer from a stored parser reply (offline).")
    c.add_argument("answer", help="Text file with the answer, or - for stdin.")
    c.add_argument("reply", help="File with the parser's reply text.")

    sub.add_parser("schema", help="Print the record's JSON schema.")
    sub.add_parser("fingerprint", help="Print the hashes of the parser prompts and schema.")
    return ap


def _run(args: argparse.Namespace) -> int:
    if args.cmd == "gate":
        res = notation(_read(args.answer))
        _dump({"groups": list(res.groups), "coverage": res.coverage, "passed": res.passed})
        return 0 if res.passed else 1
    if args.cmd == "parse":
        key = os.environ.get(args.api_key_env)
        if not key:
            sys.stderr.write(
                f"lp2graph parse: error: environment variable {args.api_key_env} is not set\n"
            )
            return 3
        answer = _read(args.answer)
        spec = GrapherSpec(args.model, seed=args.seed, max_tokens=args.max_tokens, mode=args.mode)
        rec = graph_text(answer, spec, OpenAICompatibleClient(args.base_url, key))
        _dump(rec.to_dict())
        return 0 if rec.usable else 1
    if args.cmd == "check":
        rec = graph_reply(_read(args.answer), _read(args.reply))
        _dump(rec.to_dict())
        return 0 if rec.usable else 1
    if args.cmd == "schema":
        _dump(MODEL_SCHEMA)
        return 0
    _dump(grapher_fingerprint())
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        return _run(args)
    except (OSError, UnicodeDecodeError, EndpointError) as exc:
        if args.debug:
            raise
        what = (
            f"{exc.strerror}: {exc.filename}" if isinstance(exc, OSError) and exc.filename else exc
        )
        sys.stderr.write(f"lp2graph {args.cmd}: error: {what}\n")
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
