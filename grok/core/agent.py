"""Core Agent runner — the heart of GROK."""

from __future__ import annotations

import os
from typing import Any

from pydantic import BaseModel, Field
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from .providers import OllamaProvider, ProviderError, XAIProvider
from .tools import get_tool

console = Console()


class AgentResult(BaseModel):
    """Structured result from every agent run."""

    task: str
    output: str
    success: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class Agent:
    """Run a task with Ollama, xAI, or clearly labeled offline demo templates."""

    def __init__(
        self,
        name: str = "GROK",
        *,
        provider: str = "auto",
        model: str | None = None,
    ) -> None:
        self.name = name
        if provider not in {"auto", "ollama", "xai", "offline"}:
            raise ValueError("provider must be 'auto', 'ollama', 'xai', or 'offline'")

        if provider == "auto":
            provider = "offline"
        self.provider_name = provider
        if provider == "xai":
            self.model = model or os.getenv("XAI_MODEL") or XAIProvider.DEFAULT_MODEL
            self._provider = XAIProvider(model=self.model)
        elif provider == "ollama":
            self.model = model or os.getenv("OLLAMA_MODEL") or OllamaProvider.DEFAULT_MODEL
            self._provider = OllamaProvider(model=self.model)
        else:
            self.model = model
            self._provider = None

    def run(self, task: str, *, verbose: bool = True) -> AgentResult:
        """Execute a task and return its output and provider metadata."""
        if verbose:
            console.print(
                Panel(
                    f"[bold cyan]{self.name}[/] received task",
                    title="Agent",
                    border_style="cyan",
                )
            )
            console.print(f"[dim]{task}[/]\n")

        metadata: dict[str, Any] = {
            "agent": self.name,
            "provider": self.provider_name,
        }
        if self.provider_name in {"xai", "ollama"}:
            metadata["model"] = self.model

        try:
            if self._provider is not None:
                output = self._provider.generate(task)
            else:
                output = self._dispatch(task)
        except ProviderError as exc:
            output = str(exc)
            result = AgentResult(
                task=task,
                output=output,
                success=False,
                metadata={**metadata, "error_type": type(exc).__name__},
            )
        else:
            result = AgentResult(
                task=task,
                output=output,
                success=True,
                metadata=metadata,
            )

        if verbose:
            style = "green" if result.success else "red"
            title = "Result" if result.success else "Request failed"
            console.print(Panel(Markdown(result.output), title=title, border_style=style))

        return result

    def _dispatch(self, task: str) -> str:
        """Provide the original, deterministic examples in offline demo mode."""
        text = task.lower()

        if any(k in text for k in ["research", "trends", "analyze", "summary", "brief", "report"]):
            return self._research(task)
        if any(k in text for k in ["write", "post", "thread", "email", "content", "linkedin", "tweet"]):
            return self._content(task)
        if any(k in text for k in ["plan", "roadmap", "strategy", "schedule", "launch"]):
            return self._plan(task)
        if any(k in text for k in ["tool", "echo"]):
            return self._tool_demo(task)
        return self._default(task)

    def _research(self, task: str) -> str:
        return f"""## Offline demo: Research Brief

**Query**  
{task}

### Core Thesis
Personal AI agents are shifting from novelty chat interfaces to persistent systems that own recurring outcomes. The winners in 2026 will be the ones that combine reliability, memory, and tight tool use rather than pure model size.

### Key Points
1. **Outcome ownership beats conversation** — users pay for finished work, not dialogue.
2. **Local-first + selective cloud** is the pragmatic architecture for most individuals and small teams.
3. **Thin orchestration + strong tools** is currently outperforming monolithic agent frameworks.
4. **Trust and auditability** are becoming purchase criteria, especially for business use.

### Implications
- Build for daily use, not demos.
- Instrument everything so users can see what the agent actually did.
- Start with one high-value recurring task and expand from there.

*This is a fixed example, not a live research result.*
"""

    def _content(self, task: str) -> str:
        return f"""## Offline demo: Content Draft

**Request**  
{task}

### Hook
Most people still treat AI like a smarter search box.  
The ones pulling ahead treat it like a junior employee who never clocks out.

### Body
The difference is not the model.  
It is whether you give the system ownership of a recurring outcome and then measure the result.

When an agent owns the outcome, you stop prompting and start managing.

### Close
What is the one task you still do manually every week that an agent should own instead?

*This is a fixed example, not a live Grok response.*
"""

    def _plan(self, task: str) -> str:
        return f"""## Offline demo: Execution Plan

**Goal**  
{task}

### Phase 1 — Clarity (Day 1)
- Define the single success metric
- Identify the smallest useful version that can be shipped
- List the three highest-leverage actions

### Phase 2 — Build (Days 2–5)
- Ship the smallest working version
- Get feedback from at least three real users
- Instrument basic usage signals

### Phase 3 — Tighten (Days 6–7)
- Fix the biggest friction points
- Document the happy path
- Decide whether to open-source, soft-launch, or both

### Success Criteria
You should be able to demonstrate clear value to a stranger in under two minutes by the end of the week.

*This is a fixed example, not a live Grok response.*
"""

    def _tool_demo(self, task: str) -> str:
        tool = get_tool("echo")
        if tool:
            result = tool.run(text=task)
            return f"Offline tool-layer demo. Echo returned:\n\n```\n{result}\n```"
        return "Tool layer is present but no matching tool was found."

    def _default(self, task: str) -> str:
        return f"""## Offline demo: Task Received

**{task}**

### Recommended Approach
1. Clarify the exact outcome you want
2. Break it into the smallest useful units of work
3. Execute the highest-leverage piece first
4. Measure the result and iterate

*This is a fixed example, not a live Grok response.*
"""
