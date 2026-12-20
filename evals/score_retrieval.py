"""Score saved /chat citations against expected source IDs with Ragas."""

import argparse
import asyncio
import json
import os
from importlib.util import find_spec
from pathlib import Path
from statistics import fmean
from typing import NamedTuple


class Case(NamedTuple):
    question: str
    expected: set[str]
    retrieved: set[str]


def parse_case(row: dict) -> Case:
    """Treat multiple chunks of a file or GitHub item as one source."""
    if not isinstance(row, dict):
        raise ValueError("expected a JSON object")
    question = row.get("question")
    expected = row.get("expected_sources")
    sources = row.get("sources")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a nonempty string")
    if (
        not isinstance(expected, list)
        or not expected
        or not all(isinstance(item, str) and item.strip() for item in expected)
    ):
        raise ValueError("expected_sources must contain at least one nonempty source ID")
    if not isinstance(sources, list):
        raise ValueError("sources must be the array returned by /chat")

    retrieved = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("each source must be a citation object")
        source_id = source.get("file_path") or source.get("url")
        if not isinstance(source_id, str) or not source_id.strip():
            raise ValueError("each source needs a file_path or url")
        retrieved.add(source_id)
    return Case(question, set(expected), retrieved)


def read_cases(path: Path) -> list[Case]:
    """Validate the whole dataset before scoring any rows."""
    cases = []
    with path.open(encoding="utf-8-sig") as rows:
        for number, line in enumerate(rows, 1):
            if not line.strip():
                continue
            try:
                cases.append(parse_case(json.loads(line)))
            except ValueError as exc:
                raise ValueError(f"{path}, line {number}: {exc}") from exc
    if not cases:
        raise ValueError(f"{path} contains no cases")
    return cases


async def evaluate(cases: list[Case]) -> dict:
    """Run only ID-based metrics, with usage tracking and tracing disabled."""
    os.environ["RAGAS_DO_NOT_TRACK"] = "true"
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    from ragas import SingleTurnSample
    from ragas.metrics import IDBasedContextPrecision, IDBasedContextRecall

    precision = IDBasedContextPrecision()
    recall = IDBasedContextRecall()
    results = []
    for question, expected, retrieved in cases:
        sample = SingleTurnSample(
            reference_context_ids=sorted(expected), retrieved_context_ids=sorted(retrieved)
        )
        # Ragas returns NaN for precision on empty retrieval. Count it as a miss
        # so empty results stay in both averages and the report is valid JSON.
        results.append(
            {
                "question": question,
                "precision": await precision.single_turn_ascore(sample) if retrieved else 0.0,
                "recall": await recall.single_turn_ascore(sample),
                "missing": sorted(expected - retrieved),
                "unexpected": sorted(retrieved - expected),
            }
        )
    return {
        "mean_precision": fmean(row["precision"] for row in results),
        "mean_recall": fmean(row["recall"] for row in results),
        "cases": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="UTF-8 JSONL file of labeled /chat results")
    args = parser.parse_args()
    try:
        cases = read_cases(args.dataset)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if find_spec("ragas") is None:
        parser.error("Install Ragas with python -m pip install -r evals/requirements.txt")
    report = asyncio.run(evaluate(cases))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
