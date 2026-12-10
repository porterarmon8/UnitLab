"""Gemini on Vertex AI with an atomic disk response cache."""
import hashlib
import json
import logging
import os
from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

DEFAULT_MODEL = "gemini-3.8-flash"
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Response:
    text: str
    prompt_tokens: int | None
    output_tokens: int | None
    thinking_tokens: int | None
    total_tokens: int | None
    model_version: str | None
    cached: bool = False


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


class Vertex:
    def __init__(self, cache=".unitlab-cache"):
        import google.auth
        from google.auth.exceptions import DefaultCredentialsError
        from google import genai
        from google.genai import types

        try:
            credentials, adc_project = google.auth.default(
                scopes=["https://www.googleapis.com/auth/cloud-platform"]
            )
        except DefaultCredentialsError as error:
            raise SystemExit("Vertex AI requires ADC. Run gcloud auth application-default login.") from error
        self.project = os.getenv("GOOGLE_CLOUD_PROJECT") or adc_project
        if not self.project:
            raise SystemExit("Set GOOGLE_CLOUD_PROJECT to your authorized project ID.")
        self.location = os.getenv("GOOGLE_CLOUD_LOCATION", "global")
        self.model = os.getenv("UNITLAB_MODEL", DEFAULT_MODEL)
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.client = genai.Client(
            vertexai=True, credentials=credentials, project=self.project,
            location=self.location, http_options=types.HttpOptions(api_version="v1", timeout=60_000),
        )

    def generate(self, prompt, schema=None):
        config = {"temperature": 0.0, "max_output_tokens": 4096}
        if schema is not None:
            config.update(response_mime_type="application/json", response_schema=deepcopy(schema))
        key = digest({
            "project": self.project, "location": self.location, "api": "v1",
            "prompt": prompt, "model": self.model, "schema_hash": digest(schema),
            "config": config,
        })
        path = self.cache / f"{key}.json"
        if path.exists():
            response = Response(**(json.loads(path.read_text()) | {"cached": True}))
        else:
            raw = self.client.models.generate_content(model=self.model, contents=prompt, config=config)
            usage = raw.usage_metadata
            response = Response(
                raw.text or "", getattr(usage, "prompt_token_count", None),
                getattr(usage, "candidates_token_count", None),
                getattr(usage, "thoughts_token_count", None),
                getattr(usage, "total_token_count", None), raw.model_version,
            )
            with NamedTemporaryFile(mode="w", dir=self.cache, delete=False) as temporary:
                json.dump(asdict(response), temporary)
            Path(temporary.name).replace(path)
        LOG.info("request=%s model=%s cached=%s prompt=%s output=%s thinking=%s total=%s",
                 key, self.model, response.cached, response.prompt_tokens, response.output_tokens,
                 response.thinking_tokens, response.total_tokens)
        return response
