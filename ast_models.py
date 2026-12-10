
from __future__ import annotations
from typing import Annotated, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat


class ASTNode(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Quantity(ASTNode):
    kind: Literal["quantity"] = "quantity"
    value: FiniteFloat
    unit: str


class Variable(ASTNode):
    kind: Literal["variable"] = "variable"
    name: str


class BinaryOperation(ASTNode):
    kind: Literal["binary"] = "binary"
    operator: Literal["+", "-", "*", "/"]
    left: Expression
    right: Expression


Expression = Annotated[Union[Quantity, Variable, BinaryOperation], Field(discriminator="kind")]

BinaryOperation.model_rebuild()


class Assignment(ASTNode):
    kind: Literal["assignment"] = "assignment"
    name: str
    expression: Expression


class Conversion(ASTNode):
    kind: Literal["conversion"] = "conversion"
    expression: Expression
    target_unit: str


class Program(ASTNode):
    statements: list[Annotated[Union[Assignment, Conversion], Field(discriminator="kind")]] = Field(min_length=1)
