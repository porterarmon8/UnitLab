"""Run both Gemini output formats through the same verification pipeline."""
import argparse
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

from lark.exceptions import UnexpectedInput
from pydantic import ValidationError

from ast_models import Program
from interpreter import Interpreter
from parser import parse_program
from units import UNITS, get_unit
from vertex import Response, Vertex

MAX_RETRIES = 3
GRAMMAR = Path(__file__).with_name("grammar.lark").read_text()


def object_schema(properties, *required):
    return {"type": "OBJECT", "properties": properties, "required": list(required)}


def enum_schema(*choices):
    return {"type": "STRING", "enum": list(choices)}


def expression_schema(depth):
    string = {"type": "STRING"}
    variants = [
        object_schema({"kind": enum_schema("quantity"), "value": {"type": "NUMBER"},
                       "unit": string}, "kind", "value", "unit"),
        object_schema({"kind": enum_schema("variable"), "name": string}, "kind", "name"),
    ]
    if depth:
        child = expression_schema(depth - 1)
        variants.append(object_schema({
            "kind": enum_schema("binary"), "operator": enum_schema("+", "-", "*", "/"),
            "left": child, "right": child,
        }, "kind", "operator", "left", "right"))
    return {"anyOf": variants}


# Vertex's response_schema uses an acyclic subset of JSON Schema. Use assignments
# for intermediate expressions to keep the wire schema small.
expression = expression_schema(2)
AST_SCHEMA = object_schema({"statements": {"type": "ARRAY", "minItems": 1, "items": {
    "anyOf": [
        object_schema({"kind": enum_schema("assignment"), "name": {"type": "STRING"},
                       "expression": expression}, "kind", "name", "expression"),
        object_schema({"kind": enum_schema("conversion"), "target_unit": {"type": "STRING"},
                       "expression": expression}, "kind", "target_unit", "expression"),
    ]
}}}, "statements")


@dataclass(frozen=True)
class Diagnostic:
    phase: str
    error_code: str
    message: str
    hint: str


@dataclass
class Attempt:
    response: Response
    parsed: bool = False
    diagnostic: Diagnostic | None = None
    result: list[tuple[float, str]] = field(default_factory=list)


HINTS = {
    "UNKNOWN_UNIT": "Use a supported unit. Preserve the given quantity by converting its scale if needed.",
    "UNDEFINED_VARIABLE": "Assign every variable before referencing it.",
    "DIMENSION_MISMATCH": "Both operands of addition or subtraction must measure the same dimension.",
    "INVALID_CONVERSION": "The expression and conversion unit must have equal dimension vectors.",
    "OUTPUT_DIMENSION": "Return exactly one conversion with the requested output dimension.",
    "DIVISION_BY_ZERO": "Check the original denominator. Do not invent inputs to make it nonzero.",
    "NONFINITE_RESULT": "Check magnitude and arithmetic. The result must be finite.",
}


def verify(response, structured, expected_unit):
    attempt = Attempt(response=response)
    try:
        program = Program.model_validate_json(response.text) if structured else parse_program(response.text)[1]
    except (UnexpectedInput, ValidationError, RecursionError) as error:
        attempt.diagnostic = Diagnostic(
            "syntax", "AST_SCHEMA_ERROR" if structured else "SYNTAX_ERROR", str(error)[:1600],
            "Return only a schema-compliant JSON AST." if structured else "Return only DSL matching the grammar.",
        )
        return attempt

    attempt.parsed = True
    try:
        attempt.result = Interpreter().execute_values(program, expected_unit)
    except ValueError as error:
        code = str(error).split(":", 1)[0]
        phase = "runtime" if code in {"DIVISION_BY_ZERO", "NONFINITE_RESULT"} else "semantic"
        attempt.diagnostic = Diagnostic(phase, code, str(error), HINTS.get(code, "Check the program."))
    return attempt


def generate(client, problem, expected_unit, condition):
    if condition not in {"A", "B", "C"}:
        raise ValueError("Condition must be A, B, or C.")
    get_unit(expected_unit)
    structured = condition != "A"
    format_instruction = (
        "Return a canonical JSON AST. Split deep expressions into named assignments."
        if structured else f"Return raw DSL only, without Markdown. Grammar:\n{GRAMMAR}"
    )
    base = (
        "Translate the science problem into a UnitLab program, preserving its inputs, operations and units. "
        "Do not fabricate a valid equation for a contradictory request. "
        "Use assignments for intermediate values and one final conversion. "
        f"Supported units: {', '.join(UNITS)}. Required output unit: {expected_unit}.\n"
        f"{format_instruction}\nProblem: {json.dumps(problem)}"
    )
    prompt = base
    attempts = []
    for _ in range(1 + (MAX_RETRIES if condition == "C" else 0)):
        response = client.generate(prompt, AST_SCHEMA if structured else None)
        attempt = verify(response, structured, expected_unit)
        attempts.append(attempt)
        if attempt.diagnostic is None:
            break
        feedback = {"previous_response": response.text, "diagnostic": asdict(attempt.diagnostic)}
        prompt = f"{base}\nCorrect the previous candidate using this feedback: {json.dumps(feedback)}"
    return attempts


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("problem")
    cli.add_argument("--unit", required=True, choices=UNITS)
    cli.add_argument("--condition", choices=["A", "B", "C"], default="C")
    args = cli.parse_args()
    logging.basicConfig(level=logging.INFO)
    attempts = generate(Vertex(), args.problem, args.unit, args.condition)
    print(json.dumps([asdict(attempt) for attempt in attempts], indent=2))
    return int(attempts[-1].diagnostic is not None)


if __name__ == "__main__":
    raise SystemExit(main())
