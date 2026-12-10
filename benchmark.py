"""Evaluate Gemini direct arithmetic and UnitLab conditions A, B, and C."""
import argparse
import csv
import json
import logging
import math
from dataclasses import asdict
from pathlib import Path

from generation import generate, verify
from units import get_unit
from vertex import Response, Vertex


def cases():
    with Path(__file__).with_name("cases.tsv").open() as source:
        return list(csv.DictReader(source, delimiter="\t"))


def correct_number(value, unit, case):
    factor, dimension = get_unit(unit)
    expected_factor, expected_dimension = get_unit(case["unit"])
    return dimension == expected_dimension and math.isclose(
        value * factor / expected_factor, float(case["expected"]), rel_tol=1e-5, abs_tol=1e-8
    )


def offline(dataset):
    rows = []
    for case in dataset:
        response = Response(case["reference_dsl"], None, None, None, None, None)
        result = verify(response, False, case["unit"])
        correct = (
            result.parsed and result.diagnostic is not None if not case["expected"] else
            result.diagnostic is None and correct_number(*result.result[0], case)
        )
        rows.append({"id": case["id"], "passed": correct,
                     "diagnostic": asdict(result.diagnostic) if result.diagnostic else None})
    return rows


def direct_answer(client, case):
    prompt = (
        "Solve this science problem directly, without writing a program. "
        'Return only JSON with numeric "value" and string "unit", or '
        '{"reject": true} if the problem is invalid or underdetermined. '
        f'Requested unit: {case["unit"]}. Problem: {json.dumps(case["prompt"])}'
    )
    response = client.generate(prompt)
    try:
        answer = json.loads(response.text)
        if answer == {"reject": True}:
            correct = not case["expected"]
        else:
            value = answer["value"]
            correct = bool(case["expected"]) and type(value) in (int, float) and correct_number(
                value, answer["unit"], case
            )
    except (KeyError, TypeError, ValueError, OverflowError):
        correct = False
    return {"correct": correct, "attempts": [{"response": asdict(response)}]}


def verified_answer(client, case, condition):
    attempts = generate(client, case["prompt"], case["unit"], condition)
    final = attempts[-1]
    correct = (
        final.diagnostic is not None if not case["expected"] else
        final.diagnostic is None and correct_number(*final.result[0], case)
    )
    return {"correct": correct, "attempts": [asdict(attempt) for attempt in attempts]}


def summarize(rows, condition):
    verified = condition != "direct"
    invalid = [row for row in rows if not row["valid"]]
    valid = [row for row in rows if row["valid"]]
    initial = [row["attempts"][0] for row in rows]
    parsed = sum(attempt.get("parsed", False) for attempt in initial)
    caught = sum(
        (row["attempts"][0].get("diagnostic") or {}).get("phase") == "semantic" for row in invalid
    )
    repaired = [row for row in rows if len(row["attempts"]) > 1]
    responses = [attempt["response"] for row in rows for attempt in row["attempts"]]
    tokens = {}
    for field in ("prompt_tokens", "output_tokens", "thinking_tokens", "total_tokens"):
        known = [response[field] for response in responses if response[field] is not None]
        tokens[field] = {"total": sum(known) if known else None, "known_responses": len(known)}
    return {
        "condition": condition, "cases": len(rows), "correct": sum(row["correct"] for row in rows),
        "valid_cases": len(valid), "valid_correct": sum(row["correct"] for row in valid),
        "adversarial_cases": len(invalid), "adversarial_correct": sum(row["correct"] for row in invalid),
        "initial_syntax_pass": parsed if verified else None,
        "initial_adversarial_semantic_catches": caught if verified else None,
        "initial_adversarial_semantic_denominator": sum(
            row["attempts"][0]["parsed"] for row in invalid
        ) if verified else None,
        "repair_started": len(repaired) if condition == "C" else None,
        "repair_convergence": {
            str(retry): sum(
                len(row["attempts"]) == retry + 1 and row["attempts"][-1]["diagnostic"] is None
                for row in repaired
            ) for retry in (1, 2, 3)
        } if condition == "C" else None,
        "responses": len(responses), "cache_hits": sum(response["cached"] for response in responses),
        "tokens": tokens,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--offline", action="store_true", help="Run hand-written reference programs only")
    cli.add_argument("--out", type=Path, default=Path("evaluation"))
    cli.add_argument("--limit", type=int, help="Limit to the first N cases for a smoke run")
    args = cli.parse_args()
    dataset = cases()
    if args.limit is not None:
        if not 1 <= args.limit <= len(dataset):
            cli.error(f"--limit must be between 1 and {len(dataset)}")
        dataset = dataset[:args.limit]
    if args.offline:
        rows = offline(dataset)
        print(json.dumps({"reference_pass": sum(row["passed"] for row in rows), "cases": len(rows),
                          "rows": rows}, indent=2))
        return int(not all(row["passed"] for row in rows))

    logging.basicConfig(level=logging.INFO)
    client = Vertex()
    args.out.mkdir(parents=True, exist_ok=True)
    detailed = args.out / "runs.jsonl"
    summary = args.out / "summary.json"
    summary.unlink(missing_ok=True)
    table = args.out / "metrics.csv"
    table.unlink(missing_ok=True)
    results = {condition: [] for condition in ("direct", "A", "B", "C")}
    with detailed.open("w") as target:
        for case in dataset:
            for condition, rows in results.items():
                result = direct_answer(client, case) if condition == "direct" else verified_answer(
                    client, case, condition
                )
                row = {"id": case["id"], "condition": condition, "valid": bool(case["expected"]), **result}
                rows.append(row)
                target.write(json.dumps(row) + "\n")
                target.flush()
    scores = [summarize(rows, condition) for condition, rows in results.items()]
    summary.write_text(json.dumps({"model": client.model, "location": client.location,
                                   "metrics": scores}, indent=2) + "\n")
    with table.open("w", newline="") as target:
        flat = []
        for score in scores:
            row = {key: value for key, value in score.items() if key not in {"tokens", "repair_convergence"}}
            for retry in ("1", "2", "3"):
                row[f"converged_retry_{retry}"] = (score["repair_convergence"] or {}).get(retry)
            for field, count in score["tokens"].items():
                row[field] = count["total"]
                row[f"{field}_known_responses"] = count["known_responses"]
            flat.append(row)
        writer = csv.DictWriter(target, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    print(summary.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
