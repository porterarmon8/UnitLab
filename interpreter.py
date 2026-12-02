
from ast_models import (
    Quantity,
    Variable,
    BinaryOperation,
    Assignment,
    Conversion,
)

from units import get_unit
from semantic_analyzer import SemanticAnalyzer


class Interpreter:

    def __init__(self):
        self.variables = {}

    def evaluate(self, node):

        if isinstance(node, Quantity):
            factor, dimension = get_unit(node.unit)
            return node.value * factor

        if isinstance(node, Variable):
            return self.variables[node.name]

        if isinstance(node, BinaryOperation):

            left = self.evaluate(node.left)
            right = self.evaluate(node.right)

            if node.operator == "+":
                return left + right

            if node.operator == "-":
                return left - right

            if node.operator == "*":
                return left * right

            if node.operator == "/":
                if right == 0:
                    raise ValueError("DIVISION_BY_ZERO")

                return left / right

        raise ValueError("INVALID_EXPRESSION")

    def execute(self, program):

        # Verify the entire program before execution.
        SemanticAnalyzer().analyze(program)

        self.variables.clear()
        results = []

        for statement in program.statements:

            if isinstance(statement, Assignment):
                value = self.evaluate(
                    statement.expression
                )

                self.variables[statement.name] = value

            elif isinstance(statement, Conversion):
                value = self.evaluate(
                    statement.expression
                )

                factor, dimension = get_unit(
                    statement.target_unit
                )

                results.append(
                    f"{value / factor:.6g} "
                    f"{statement.target_unit}"
                )

        return results
