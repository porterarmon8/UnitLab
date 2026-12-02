
from __future__ import annotations
from typing import Literal, Union
from pydantic import BaseModel


class Quantity(BaseModel):
    kind: Literal["quantity"] = "quantity"
    value: float
    unit: str


class Variable(BaseModel):
    kind: Literal["variable"] = "variable"
    name: str


class BinaryOperation(BaseModel):
    kind: Literal["binary"] = "binary"
    operator: Literal["+", "-", "*", "/"]
    left: Expression
    right: Expression


Expression = Union[Quantity, Variable, BinaryOperation]

BinaryOperation.model_rebuild()


class Assignment(BaseModel):
    kind: Literal["assignment"] = "assignment"
    name: str
    expression: Expression


class Conversion(BaseModel):
    kind: Literal["conversion"] = "conversion"
    expression: Expression
    target_unit: str


class Program(BaseModel):
    statements: list[Union[Assignment, Conversion]]
