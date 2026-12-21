"""Replay every stored record of the raiLPminer study through lp2graph and compare.

Needs a checkout of raiLPminerStudy (github.com/joernmht/raiLPminerStudy). For every
answer that the study graphed, it checks that lp2graph

* builds the byte-identical parser request from the answer,
* reads the stored parser reply into the same record, repairs and error,
* computes the same graph metrics and coherent-core metrics, and
* assigns the same yield stage and 2025 acceptance class as the study's analysis.

Usage (from the lp2graph checkout):

    PYTHONPATH=src:../raiLPminerStudy python3 tools/check_against_study.py \
        ../raiLPminerStudy/studies/paper0_2026/study.toml

Exit status 0 when every record agrees. Nothing is sent to any endpoint.
"""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from pathlib import Path

from genstudy.analyze import classify, reparsed, yield_stage
from genstudy.config import load_study
from genstudy.graphing import parse_reply as study_parse_reply

import lp2graph


def _same_record(rec: lp2graph.GraphRecord, reply: str) -> list[str]:
    """The study's parser reads ``reply`` into the same record with the same repairs."""
    repairs: list[str] = []
    try:
        dumped = study_parse_reply(reply, repairs).model_dump()
    except ValueError:
        dumped = None
    out = []
    if (rec.model.model_dump() if rec.model else None) != dumped:
        out.append("record differs")
    if list(rec.repairs) != repairs:
        out.append(f"repairs differ: {list(rec.repairs)} / {repairs}")
    return out


def main(study_toml: str) -> int:
    spec = load_study(study_toml)
    g = spec.grapher
    grapher = lp2graph.GrapherSpec(
        g.served_id, g.temperature, g.seed, g.max_tokens, g.mode, g.whitespace_pattern
    )
    checked = mismatches = 0
    counts: dict[str, int] = {}
    for graphs in sorted((spec.root / "graphs").glob("*.jsonl")):
        runs = {}
        for line in (spec.root / "runs" / graphs.name).read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            runs[rec["run_id"]] = rec
        for line in graphs.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            run = runs[row["run_id"]]
            answer = run.get("final_answer") or ""
            problems: list[str] = []
            call = row.get("call")
            if call:
                body = lp2graph.grapher_body(grapher, answer)
                if body != call["request"]:
                    problems.append("request differs")
                rec = lp2graph.graph_reply(answer, call["response"]["content"])
                if rec.gate_passed:
                    problems += _same_record(rec, call["response"]["content"])
            else:
                rec = lp2graph.graph_reply(answer, "")
            study_row = reparsed(row)
            study_stage = yield_stage(run, study_row)
            if rec.gate_passed != row["gate_passed"]:
                problems.append("gate differs")
            if call and study_row is not None:
                mine = asdict(rec.metrics) if rec.metrics else None
                if mine != study_row.get("metrics"):
                    problems.append("metrics differ")
                core = asdict(rec.core) if rec.core else None
                if core != study_row.get("core"):
                    problems.append("core differs")
                if (rec.error or None) != (study_row.get("error") or None):
                    problems.append(f"error differs: {rec.error!r} / {study_row.get('error')!r}")
            if rec.acceptance_2025 != classify(study_row):
                problems.append("2025 acceptance class differs")
            if rec.stage != study_stage:
                problems.append(f"stage {rec.stage} / study {study_stage}")
            checked += 1
            counts[rec.stage] = counts.get(rec.stage, 0) + 1
            if problems:
                mismatches += 1
                print(f"{graphs.stem} {row['run_id']}: {'; '.join(problems)}")
    print(
        f"{checked} records checked, {mismatches} mismatches; stages: {json.dumps(counts, sort_keys=True)}"
    )
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else str(Path("study.toml"))))
