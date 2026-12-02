
import pytest
from lark.exceptions import UnexpectedInput

from parser import parse_program
from interpreter import Interpreter


def test_velocity():
    _, ast = parse_program(
        "speed = 120 km / 90 min; convert speed to m/s"
    )

    assert Interpreter().execute(ast) == ["22.2222 m/s"]


def test_distance():
    _, ast = parse_program(
        "d = 10 m + 2 km; convert d to m"
    )

    assert Interpreter().execute(ast) == ["2010 m"]


def test_force():
    _, ast = parse_program(
        "f = 5 kg * 3 m/s^2; convert f to N"
    )

    assert Interpreter().execute(ast) == ["15 N"]


def test_dimension_error():
    _, ast = parse_program("x = 10 m + 5 s")

    with pytest.raises(ValueError, match="DIMENSION_MISMATCH"):
        Interpreter().execute(ast)


def test_syntax_error():
    with pytest.raises(UnexpectedInput):
        parse_program("speed = / 5 s")


def test_invalid_conversion():
    _, ast = parse_program("convert 10 m to kg")

    with pytest.raises(ValueError, match="INVALID_CONVERSION"):
        Interpreter().execute(ast)


def test_division_by_zero():
    _, ast = parse_program("x = 10 m / 0 s")

    with pytest.raises(ValueError, match="DIVISION_BY_ZERO"):
        Interpreter().execute(ast)
