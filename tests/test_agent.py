from __future__ import annotations

import os
import unittest
from unittest.mock import Mock, patch

import httpx
from typer.testing import CliRunner

from grok.cli.main import app
from grok.core.agent import Agent
from grok.core.providers import OllamaProvider, ProviderError, XAIProvider


class AgentTests(unittest.TestCase):
    def test_auto_uses_offline_demo_without_key(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            result = Agent().run("Make a plan", verbose=False)
        self.assertTrue(result.success)
        self.assertEqual(result.metadata["provider"], "offline")
        self.assertIn("Offline demo", result.output)

    def test_auto_stays_offline_even_when_xai_key_exists(self) -> None:
        with patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True):
            agent = Agent()
        self.assertEqual(agent.provider_name, "offline")

    def test_xai_requires_explicit_provider_selection(self) -> None:
        with patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True):
            agent = Agent(provider="xai")
        self.assertEqual(agent.provider_name, "xai")
        self.assertEqual(agent.model, "grok-4.7")

    def test_xai_failure_does_not_fall_back_to_template(self) -> None:
        with patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True):
            agent = Agent(provider="xai")
        with patch.object(agent._provider, "generate", side_effect=ProviderError("unavailable")):
            result = agent.run("Write something", verbose=False)
        self.assertFalse(result.success)
        self.assertEqual(result.output, "unavailable")
        self.assertEqual(result.metadata["provider"], "xai")

    def test_ollama_provider_uses_local_model_without_xai_key(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            agent = Agent(provider="ollama")
        self.assertEqual(agent.provider_name, "ollama")
        self.assertEqual(agent.model, "llama3.2")
        self.assertIsInstance(agent._provider, OllamaProvider)

    def test_ollama_failure_does_not_fall_back_to_demo(self) -> None:
        agent = Agent(provider="ollama")
        with patch.object(agent._provider, "generate", side_effect=ProviderError("Ollama is stopped")):
            result = agent.run("Write something", verbose=False)
        self.assertFalse(result.success)
        self.assertEqual(result.output, "Ollama is stopped")
        self.assertEqual(result.metadata["provider"], "ollama")
        self.assertEqual(result.metadata["model"], "llama3.2")

    def test_invalid_provider_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Agent(provider="unknown")


class OllamaProviderTests(unittest.TestCase):
    def test_sends_chat_request_to_local_ollama_and_extracts_text(self) -> None:
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "message": {"role": "assistant", "content": "Hello from local Ollama."},
            "done": True,
        }
        provider = OllamaProvider(model="llama3.2")

        with patch("grok.core.providers.httpx.post", return_value=response) as post:
            answer = provider.generate("Say hello")

        self.assertEqual(answer, "Hello from local Ollama.")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "http://localhost:11434/api/chat")
        self.assertEqual(kwargs["json"]["model"], "llama3.2")
        self.assertFalse(kwargs["json"]["stream"])
        self.assertEqual(kwargs["json"]["messages"][-1], {"role": "user", "content": "Say hello"})

    def test_connection_error_explains_local_server_requirement(self) -> None:
        request = httpx.Request("POST", "http://localhost:11434/api/chat")
        provider = OllamaProvider()
        with patch(
            "grok.core.providers.httpx.post",
            side_effect=httpx.ConnectError("connection refused", request=request),
        ):
            with self.assertRaisesRegex(ProviderError, "Ollama app/server is running"):
                provider.generate("Hi")


class XAIProviderTests(unittest.TestCase):
    def test_missing_key_fails_before_network_request(self) -> None:
        provider = XAIProvider(api_key="")
        with patch("grok.core.providers.httpx.post") as post:
            with self.assertRaisesRegex(ProviderError, "XAI_API_KEY"):
                provider.generate("Hi")
        post.assert_not_called()

    def test_sends_responses_api_request_and_extracts_text(self) -> None:
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "id": "resp_example",
            "status": "completed",
            "output": [
                {
                    "type": "message",
                    "role": "assistant",
                    "content": [{"type": "output_text", "text": "Hello from Grok."}],
                }
            ],
        }
        provider = XAIProvider(api_key="test-key", model="grok-test")

        with patch("grok.core.providers.httpx.post", return_value=response) as post:
            answer = provider.generate("Say hello")

        self.assertEqual(answer, "Hello from Grok.")
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://api.x.ai/v1/responses")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertEqual(kwargs["json"]["model"], "grok-test")
        self.assertFalse(kwargs["json"]["store"])
        self.assertEqual(kwargs["json"]["input"][-1], {"role": "user", "content": "Say hello"})

    def test_http_error_is_reported(self) -> None:
        response = Mock()
        response.status_code = 402
        response.json.return_value = {"error": {"message": "payment required"}}
        error = httpx.HTTPStatusError(
            "payment required", request=Mock(), response=response
        )
        provider = XAIProvider(api_key="test-key")
        with patch("grok.core.providers.httpx.post", side_effect=error):
            with self.assertRaisesRegex(ProviderError, "needs credits"):
                provider.generate("Hello")

    def test_top_level_output_text_is_supported(self) -> None:
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"output_text": "  direct text  "}
        with patch("grok.core.providers.httpx.post", return_value=response):
            answer = XAIProvider(api_key="test-key").generate("Hi")
        self.assertEqual(answer, "direct text")


class CLITests(unittest.TestCase):
    def setUp(self) -> None:
        self.runner = CliRunner()

    def test_explicit_offline_mode_stays_offline_even_with_api_key(self) -> None:
        with patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True):
            result = self.runner.invoke(
                app,
                ["Make a simple launch plan", "--provider", "offline", "--quiet"],
            )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Offline demo", result.stdout)
        self.assertIn("fixed example, not a live Grok response", result.stdout)

    def test_local_ollama_cli_uses_mocked_server_without_xai_key(self) -> None:
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "message": {"role": "assistant", "content": "Hello from local Ollama."},
            "done": True,
        }
        with patch.dict(os.environ, {}, clear=True):
            with patch("grok.core.providers.httpx.post", return_value=response) as post:
                result = self.runner.invoke(
                    app, ["Say hello", "--provider", "ollama", "--quiet"]
                )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Hello from local Ollama.", result.stdout)
        self.assertEqual(post.call_args.args[0], "http://localhost:11434/api/chat")

    def test_missing_key_quiet_error_is_sent_to_stderr(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            result = self.runner.invoke(
                app, ["Hello", "--provider", "xai", "--quiet"]
            )
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("xAI API key", result.stderr)

    def test_provider_failure_quiet_error_is_sent_to_stderr(self) -> None:
        request = httpx.Request("POST", "https://api.x.ai/v1/responses")
        with patch.dict(os.environ, {"XAI_API_KEY": "test-key"}, clear=True):
            with patch(
                "grok.core.providers.httpx.post",
                side_effect=httpx.ConnectError("test connection failure", request=request),
            ):
                result = self.runner.invoke(
                    app, ["Hello", "--provider", "xai", "--quiet"]
                )
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("Could not connect", result.stderr)


if __name__ == "__main__":
    unittest.main()
