"""GROK command-line interface."""

from __future__ import annotations

import sys

import typer
from rich.console import Console
from rich.panel import Panel

from grok import __version__
from grok.core.agent import Agent

app = typer.Typer(
    name="grok",
    help="GROK — a Python agent CLI with local Ollama or optional live xAI generation.",
    add_completion=False,
    rich_markup_mode="rich",
)
console = Console()


def _show_version(value: bool) -> bool:
    if value:
        console.print(f"[bold]GROK[/] v{__version__}")
        raise typer.Exit()
    return value


@app.command()
def main(
    task: str | None = typer.Argument(None, help="Natural-language task for the agent"),
    provider: str = typer.Option(
        "auto",
        "--provider",
        help="Provider: auto, ollama (local), xai (live paid API), or offline demo.",
        case_sensitive=False,
    ),
    model: str | None = typer.Option(
        None,
        "--model",
        help="Model name: Ollama model for ollama; xAI model for xai.",
    ),
    quiet: bool = typer.Option(
        False,
        "--quiet",
        "-q",
        help="Print only the result to stdout; warnings go to stderr.",
    ),
    version: bool = typer.Option(
        False,
        "--version",
        callback=_show_version,
        is_eager=True,
        help="Show the version and exit.",
    ),
) -> None:
    """Run a task directly: ``grok \"your task\"``."""
    del version
    if not task:
        console.print(
            Panel(
                "[bold cyan]GROK[/] — Personal AI Agent Toolkit\n\n"
                "Usage: [bold]grok \"your task here\"[/]\n\n"
                "Examples:\n"
                "  grok \"Research personal AI agent trends\"\n"
                "  grok \"Write a short welcome email\"\n"
                "  grok \"Make a 7-day launch plan\"\n\n"
                "Choose --provider ollama for a real local model (no xAI API key).\n"
                "Auto/offline uses canned demo templates; it never calls xAI.\n"
                "Use --provider xai only when you intend to make a live API call.",
                title="Welcome",
                border_style="cyan",
            )
        )
        return

    normalized_provider = provider.lower()
    if normalized_provider not in {"auto", "ollama", "xai", "offline"}:
        raise typer.BadParameter("choose one of: auto, ollama, xai, offline", param_hint="--provider")

    agent = Agent(provider=normalized_provider, model=model)
    if agent.provider_name == "offline":
        print(
            "Offline demo mode — this is a fixed sample, not a model response. "
            "Use --provider ollama for a real local model, or --provider xai "
            "for live xAI generation (requires an xAI API key).",
            file=sys.stderr,
        )

    result = agent.run(task, verbose=not quiet)
    if not result.success:
        if quiet:
            print(result.output, file=sys.stderr)
        raise typer.Exit(code=1)
    if quiet:
        print(result.output)


if __name__ == "__main__":
    app()
