# ADR-0002: The CLI's exit code says the verdict; the library raises two error types

**Status:** proposed (2026-12-21, quality pass; Joern to accept)

## Context

The 0.7.0 command line (`cli.py`) printed the record and exited 0 for every answer
`check` or `parse` looked at, usable or not, while `gate` exited 1 on a failed gate. A
script that chains `lp2graph check a.txt r.json && next-step` treated an unparsed or
nonlinear answer as a pass. A missing input file, an unset key variable (argparse
usage error, exit 2) or an unreachable endpoint ended in a traceback.

Under the CLI, the library promises two error types: `parse_reply` raises
`ValueError` for a reply it cannot read, and `OpenAICompatibleClient.complete` raises
`EndpointError` for a failed request. Both promises were broken: a deeply nested reply
raised `RecursionError`, and a body cut short (`IncompleteRead`) or a connection reset
while reading escaped as itself. A batch caller that catches `EndpointError` to record
the study's `request_error` stage, or relies on `graph_reply` never raising, crashed.

The shared convention for Joern's repos (`~/.claude/quality/STYLE.md` section 3, "Command-line
entry points share one contract") fixes exit codes 0/1/2/3 and "no traceback for a
user mistake"; the earlier lp2graph CLI (0.6, now mp2graph, its ADR-0020) followed it.

## Decision

- Exit codes: `0` gate passed / answer usable (as written or with a warning) / schema
  or fingerprint printed; `1` gate failed / answer not usable, **the record is still
  printed**; `2` argparse usage; `3` nothing was checked (unreadable input, unset key
  variable, `EndpointError`), safe to re-run.
- `main` has one error boundary for `OSError`, `UnicodeDecodeError` and `EndpointError`:
  one line `lp2graph <cmd>: error: ...` on stderr. `--debug` re-raises.
- `--version`; `build_parser()` separate from `main(argv) -> int`; the epilog documents
  the exit codes and the environment variable `parse` reads.
- Library: `parse_reply` turns `RecursionError` into `ValueError("reply is not JSON:
  nested too deeply")`; the client maps `OSError` and `http.client.HTTPException` to
  `EndpointError`.

## Consequences

- What the method computes is unchanged: the replay of the study's 1200 records reports
  0 mismatches, now including the parsed record and the repair log.
- A caller that read exit 0 from `check`/`parse` as "the command ran" must read the
  record instead; nothing in raiLPminerStudy calls the CLI.
- Tests: `tests/test_functional_edges.py`.
