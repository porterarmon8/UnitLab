import json

import google.auth
import httpx
from google.oauth2.credentials import Credentials
from google import genai

from benchmark import cases, offline
from generation import AST_SCHEMA, generate, verify
from vertex import Response, Vertex


class ScriptedClient:
    def __init__(self, *texts):
        self.texts = iter(texts)
        self.requests = []

    def generate(self, prompt, schema):
        self.requests.append((prompt, schema))
        return response(next(self.texts))


def response(text):
    return Response(text, None, None, None, None, None)


def speed_ast():
    return json.dumps({"statements": [{
        "kind": "conversion", "target_unit": "m/s", "expression": {
            "kind": "binary", "operator": "/", "left": {"kind": "quantity", "value": 20, "unit": "m"},
            "right": {"kind": "quantity", "value": 2, "unit": "s"}
        },
    }]})


def test_same_canonical_ast_for_text_and_json():
    text = verify(response("convert 20 m / 2 s to m/s"), False, "m/s")
    structured = verify(response(speed_ast()), True, "m/s")
    assert text.result == structured.result == [(10.0, "m/s")]


def test_expected_dimension_rejects_internally_consistent_wrong_output():
    checked = verify(response("convert 10 m/s^2 to m/s^2"), False, "m/s")
    assert checked.parsed
    assert checked.diagnostic.error_code == "OUTPUT_DIMENSION"
    assert not checked.result


def test_repair_uses_identical_first_request_and_sends_diagnostic():
    single = ScriptedClient("{}")
    repair = ScriptedClient("{}", speed_ast())
    assert generate(single, "Speed?", "m/s", "B")[0].diagnostic.error_code == "AST_SCHEMA_ERROR"
    attempts = generate(repair, "Speed?", "m/s", "C")
    assert single.requests[0] == repair.requests[0]
    assert '"error_code": "AST_SCHEMA_ERROR"' in repair.requests[1][0]
    assert attempts[-1].result == [(10.0, "m/s")]


def test_repair_stops_at_three_retries():
    client = ScriptedClient(*(["{}"] * 4))
    attempts = generate(client, "Speed?", "m/s", "C")
    assert len(attempts) == 4
    assert all(attempt.diagnostic is not None for attempt in attempts)


def test_reference_benchmark():
    dataset = cases()
    assert len(dataset) == 40
    assert sum(bool(case["expected"]) for case in dataset) == 24
    assert all(row["passed"] for row in offline(dataset))


def test_vertex_sdk_request_and_cache(monkeypatch, tmp_path):
    calls = []

    def handle(request):
        calls.append(request)
        body = json.loads(request.content)
        config = body["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert config["responseSchema"]["properties"]["statements"]["items"]["any_of"]
        assert config["temperature"] == 0.0
        return httpx.Response(200, json={
            "modelVersion": "fixture",
            "candidates": [{"content": {"role": "model", "parts": [{"text": speed_ast()}]}}],
            "usageMetadata": {"promptTokenCount": 41, "candidatesTokenCount": 18, "totalTokenCount": 59},
        })

    real_client = genai.Client

    def test_client(**kwargs):
        kwargs["http_options"].httpx_client = httpx.Client(transport=httpx.MockTransport(handle))
        return real_client(**kwargs)

    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "test-project")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "global")
    monkeypatch.setattr(google.auth, "default", lambda **kwargs: (Credentials("fixture-token"), None))
    monkeypatch.setattr(genai, "Client", test_client)
    vertex = Vertex(tmp_path)
    first = vertex.generate("speed", AST_SCHEMA)
    second = vertex.generate("speed", AST_SCHEMA)
    assert first.prompt_tokens == second.prompt_tokens == 41
    assert first.output_tokens == 18
    assert second.cached and not first.cached
    assert len(calls) == 1
    assert "/v1/projects/test-project/locations/global/publishers/google/models/" in str(calls[0].url)
