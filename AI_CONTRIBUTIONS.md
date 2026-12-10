# Project contributions and AI-tool usage

## Individual contributions

- **Beloved Joshua Simons** led the December 1 live-demo milestone. He handled the presentation and walked through the grammar, parser, and AST using programs that UnitLab accepted and rejected.
- **Armon Porter** led the December 9 final-delivery milestone and completed most of the project work. His responsibilities included the final implementation, Vertex AI integration, evaluation setup, and report.

## AI-tool usage

- **Primary AI tool — Gemini on Google Cloud Vertex AI.** UnitLab uses the Google Gen AI SDK to call Gemini for the direct arithmetic baseline, text DSL generation, structured JSON generation, and repair. The SDK request and cache were tested locally with a simulated HTTP response. The live evaluation requires credentials for an authorized Google Cloud project.
- **Development assistance — OpenAI Codex.** Codex helped extend the existing prototype with the Vertex AI integration and benchmark, add regression tests, and draft the README and report.
