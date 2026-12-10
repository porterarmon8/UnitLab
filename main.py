
import json
from lark.exceptions import UnexpectedInput
from pydantic import ValidationError

from parser import parse_program
from semantic_analyzer import SemanticAnalyzer
from interpreter import Interpreter


def run_program(source):

    try:
        tree, ast = parse_program(source)

        print("\n=== PARSE TREE ===")
        print(tree.pretty())

        print("=== ABSTRACT SYNTAX TREE ===")
        print(ast.model_dump_json(indent=2))

    except (UnexpectedInput, ValidationError) as error:

        print(json.dumps({
            "phase": "syntax",
            "error_code": "SYNTAX_ERROR",
            "message": str(error),
            "hint": "Check the language grammar."
        }, indent=2))

        return

    try:
        analyzer = SemanticAnalyzer()
        symbols = analyzer.analyze(ast)

        print("\n=== SYMBOL TABLE ===")
        print(symbols)

        print("\nSemantic verification: PASSED")

    except ValueError as error:

        print(json.dumps({
            "phase": "semantic",
            "error_code": str(error).split(":")[0],
            "message": str(error),
            "hint": "Check variables and physical units."
        }, indent=2))

        print("Execution blocked.")
        return

    try:
        results = Interpreter().execute(ast)

        print("\n=== VERIFIED RESULTS ===")

        for result in results:
            print(result)

    except ValueError as error:
        print(f"Runtime error: {error}")


def main():

    print("UnitLab Science and Math Notebook")
    print("Separate statements with semicolons.")
    print("Type exit to close the program.")

    while True:

        try:
            source = input("\nUnitLab> ")
        except EOFError:
            break

        if source.lower() == "exit":
            break

        run_program(source)


if __name__ == "__main__":
    main()
