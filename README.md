# UnitLab

UnitLab is the CS415 Units-Aware Science and Math Notebook. Gemini proposes a program from a word problem. UnitLab checks the program's physical dimensions before the interpreter evaluates it.

## Local setup

Requires Python 3.11 or later. Development and verification used Python 3.12.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python benchmark.py --offline
python main.py
```

Inside the REPL, try these inputs to see the parse tree, canonical AST, symbol table, and verified result or diagnostic.

```text
speed = 120 km / 90 min; convert speed to m/s
convert 50 N * 6 m to J
convert 10 m + 5 s to m
convert / 5 s to m/s
```

Use semicolons to separate statements. Arithmetic supports parentheses and standard operator precedence. Every literal has a unit. Use `one` for a dimensionless scalar. See [grammar.lark](grammar.lark) for the formal grammar, [units.py](units.py) for the unit registry, and [cases.tsv](cases.tsv) for 40 runnable reference programs.

## Vertex AI setup

Use a course-authorized, billing-enabled Google Cloud project with the Vertex AI API (`aiplatform.googleapis.com`) enabled. Your Google identity needs permission to call Vertex AI, such as the Vertex AI User role (`roles/aiplatform.user`). Install the Google Cloud CLI, then authenticate locally. Never put credential files in the repository.

```sh
export GOOGLE_CLOUD_PROJECT=YOUR_PROJECT_ID
export GOOGLE_CLOUD_LOCATION=global
gcloud auth application-default login
gcloud auth application-default set-quota-project "$GOOGLE_CLOUD_PROJECT"
```

The default uses Gemini 3.8 Flash (`gemini-3.8-flash`, global, Vertex v1), listed as generally available with structured output support. Set `UNITLAB_MODEL` and `GOOGLE_CLOUD_LOCATION` to override the defaults if the course project requires another supported Flash endpoint. [Google Cloud model card](https://docs.cloud.google.com/gemini/platform/models/gemini/3-8-flash), [ADC setup](https://cloud.google.com/docs/authentication/provide-credentials-adc).

```sh
python generation.py "How fast is a cyclist who travels 200 m in 10 s?" --unit m/s --condition C
python benchmark.py --limit 1 --out evaluation/smoke
python benchmark.py --out evaluation/full
```

## Verification and experimental conditions

| Condition | Gemini output | Verification |
| --- | --- | --- |
| Direct | Answer value and unit, or explicit rejection | Scored against the benchmark without UnitLab |
| A | Raw UnitLab program | Lark → canonical Pydantic AST → dimensional analysis → interpreter |
| B | JSON generated with Vertex `response_schema` | Canonical Pydantic AST → dimensional analysis → interpreter |
| C | Same first JSON response as B | Same verifier, then up to three retries using structured feedback |

The interpreter works in SI base scales. Static analysis propagates `(length, time, mass)` exponent vectors. Addition and subtraction require matching vectors. Multiplication adds exponents and division subtracts them. Every conversion must match its expression's dimension. Generated programs must have exactly one conversion matching the externally supplied output dimension. The interpreter blocks division by zero and nonfinite intermediates. Condition C can retry those failures as well as syntax and dimensional failures.

The Vertex response schema restricts binary nesting to two levels to bound provider schema complexity. Gemini can name intermediate expressions to represent deeper computations. Local Pydantic validation checks discriminators, types, and extra fields. Dimensional validity cannot establish that the chosen formula or numeric inputs match the word problem. A wrong formula producing the right dimension can pass verification, and repair has no access to the benchmark answer key.

The client uses temperature 0 and caches model responses and usage metadata in `.unitlab-cache/`. The key covers prompt, model, schema hash, generation settings, and endpoint. Conditions B and C share the same cache key for the first response. Logs report prompt, output, thinking, total token counts and cache status. Usage totals include cached responses to represent each experimental condition's workload. Cache hits make no new request and should not be treated as additional billed usage. Use a fresh cache for an independent rerun.

## Evaluation

[cases.tsv](cases.tsv) contains 24 solvable textbook-style cases and 16 adversarial cases. Numeric accuracy requires a dimension-compatible unit and agreement after conversion at relative tolerance `1e-5` or absolute tolerance `1e-8`. On adversarial problems the direct baseline earns credit for explicit rejection, while A–C earn credit when the final candidate is blocked. Syntax, dimensional, and runtime failures remain distinguishable in the raw results. Infrastructure failures interrupt the run and never count as task outcomes.

- **Initial syntax pass** counts parse success for A and canonical JSON validation for B/C.
- **Initial semantic catch rate** divides semantic blocks on adversarial inputs by parsed adversarial candidates. An empty denominator is undefined.
- **End-to-end accuracy** reports overall, valid-only, and adversarial-only results.
- **Repair convergence** counts first verifier acceptance at each retry among cases that entered repair. Convergence can include a dimensionally valid wrong answer, so compare with task accuracy.
- **Token metrics** include separate prompt, candidate, thinking, and total counts with metadata coverage.

A completed cloud run writes `runs.jsonl`, `summary.json`, and `metrics.csv` in its output directory. An interrupted run retains completed rows and can reuse cached responses on restart. The offline check exercises the 40 fixed reference programs. Cloud results are pending a credentialed run. See [AI_CONTRIBUTIONS.md](AI_CONTRIBUTIONS.md) for the December 1 and December 9 contribution split and the AI-tool disclosure.
