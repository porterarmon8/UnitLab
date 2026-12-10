
from ast_models import (
    Quantity,
    Variable,
    BinaryOperation,
    Assignment,
    Conversion,
)
from units import get_unit


class SemanticAnalyzer:

    def __init__(self):
        self.symbol_table = {}

    def check_expression(self, node):

        if isinstance(node, Quantity):
            return get_unit(node.unit)[1]

        if isinstance(node, Variable):
            if node.name not in self.symbol_table:
                raise ValueError(
                    f"UNDEFINED_VARIABLE: {node.name}"
                )

            return self.symbol_table[node.name]

        if isinstance(node, BinaryOperation):

            left = self.check_expression(node.left)
            right = self.check_expression(node.right)

            if node.operator in ("+", "-"):
                if left != right:
                    raise ValueError(
                        "DIMENSION_MISMATCH: "
                        f"Cannot apply {node.operator} "
                        f"to {left} and {right}"
                    )

                return left

            if node.operator == "*":
                return tuple(
                    a + b for a, b in zip(left, right)
                )

            if node.operator == "/":
                return tuple(
                    a - b for a, b in zip(left, right)
                )

        raise ValueError("INVALID_EXPRESSION")

    def analyze(self, program, expected_unit=None):

        self.symbol_table.clear()

        conversions = []
        for statement in program.statements:

            if isinstance(statement, Assignment):
                dimension = self.check_expression(
                    statement.expression
                )

                self.symbol_table[statement.name] = dimension

            elif isinstance(statement, Conversion):
                actual = self.check_expression(
                    statement.expression
                )

                expected = get_unit(
                    statement.target_unit
                )[1]

                conversions.append(expected)
                if actual != expected:
                    raise ValueError(
                        "INVALID_CONVERSION: "
                        f"Expected {expected}, got {actual}"
                    )

        if expected_unit is not None:
            expected = get_unit(expected_unit)[1]
            if conversions != [expected]:
                raise ValueError(
                    f"OUTPUT_DIMENSION: Expected one conversion of dimension {expected}, "
                    f"got {conversions}"
                )

        return self.symbol_table
