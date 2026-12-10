
from pathlib import Path
from lark import Lark, Transformer
from lark.exceptions import VisitError
from pydantic import ValidationError

from ast_models import (
    Quantity,
    Variable,
    BinaryOperation,
    Assignment,
    Conversion,
    Program,
)


grammar_path = Path(__file__).with_name("grammar.lark")

parser = Lark(
    grammar_path.read_text(),
    parser="lalr"
)


class ASTTransformer(Transformer):

    def start(self, items):
        return Program(statements=items)

    def quantity(self, items):
        return Quantity(
            value=float(items[0]),
            unit=str(items[1])
        )

    def variable(self, items):
        return Variable(name=str(items[0]))

    def assign(self, items):
        return Assignment(
            name=str(items[0]),
            expression=items[1]
        )

    def convert(self, items):
        return Conversion(
            expression=items[0],
            target_unit=str(items[1])
        )

    def add(self, items):
        return self.binary("+", items)

    def subtract(self, items):
        return self.binary("-", items)

    def multiply(self, items):
        return self.binary("*", items)

    def divide(self, items):
        return self.binary("/", items)

    def binary(self, operator, items):
        return BinaryOperation(
            operator=operator,
            left=items[0],
            right=items[1]
        )


def parse_program(source):
    tree = parser.parse(source)
    try:
        ast = ASTTransformer().transform(tree)
    except VisitError as error:
        if isinstance(error.orig_exc, ValidationError):
            raise error.orig_exc from error
        raise

    return tree, ast
