# GROK Architecture

## Goals

- Keep the Python `Agent.run()` entry point stable.
- Offer a real local Ollama text-generation path that needs no xAI key or paid API.
- Keep xAI-backed generation available only as a distinct provider that requires user-configured credentials.
- Keep an offline mode that needs no key, network connection, or paid service, and label it as a canned demo.
- Keep provider errors visible rather than disguising them as successful offline output.

## Core components

### Agent and AgentResult

`Agent` selects `auto`, `ollama`, `xai`, or `offline` mode. `auto` preserves the existing behavior: it uses xAI only when `XAI_API_KEY` is present; otherwise it selects the fixed offline examples. Choose `ollama` explicitly to run a real model locally without an xAI key or xAI API call. Provider failures are returned as unsuccessful results and never fall back to another provider. `AgentResult.metadata` identifies the provider and model.

### xAI provider

`grok/core/providers.py` calls the official xAI Responses API using the existing `httpx` dependency. It uses `https://api.x.ai/v1/responses` by default, `XAI_API_KEY` for bearer authentication, and `grok-4.7` unless `XAI_MODEL` or `--model` overrides it. Requests set `store: false` and contain only the system instructions and current task. This is a single-turn text request: it does not enable web search, other server-side tools, or conversation history.

### Ollama provider

`grok/core/providers.py` calls Ollama's local `/api/chat` endpoint using the existing `httpx` dependency. By default the base URL is `http://localhost:11434`, and the default model is `llama3.2`; set `OLLAMA_MODEL` or use `--model` to choose another model already available in Ollama. No xAI key is read or sent. If `OLLAMA_BASE_URL` is changed to a remote server, requests go to that configured server instead.

### Offline mode

The original research/content/planning templates remain available as deterministic examples. They are explicitly labeled as offline examples and make no network requests. They are not real research or adaptive model responses.

### CLI

The root command accepts a task directly (`grok "your task"`) and supports `--provider`, `--model`, `--quiet`, and `--version`.

## Environment

- `XAI_API_KEY`: xAI API key. Live requests may incur usage charges and require account credits.
- `XAI_MODEL`: optional default model override.
- `XAI_BASE_URL`: optional API base URL override, primarily useful for compatible gateways and tests.
- `OLLAMA_MODEL`: optional default local model name (default: `llama3.2`).
- `OLLAMA_BASE_URL`: optional Ollama server URL (default: `http://localhost:11434`).

## Current limitations

- One request per invocation; no multi-turn session store.
- Ollama must be installed, running, and have the selected model pulled before local generation works.
- No tools beyond the local echo demonstration.
- No retry loop; failures are surfaced to avoid unexpected repeated or billable requests.
- No built-in `.env` file loading. Set environment variables in the shell or execution environment.
