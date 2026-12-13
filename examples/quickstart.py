#!/usr/bin/env python3
"""Demonstrate the explicit model providers or offline examples."""

from grok import Agent


def main() -> None:
    agent = Agent()
    print(f"Provider: {agent.provider_name}")
    if agent.provider_name == "offline":
        print("Auto mode uses fixed offline examples, not live AI output.\n")

    tasks = [
        "Give me a sharp one-page brief on personal AI agents",
        "Write a short LinkedIn post about treating AI as a co-worker",
        "Create a realistic 7-day plan to launch a useful open-source AI tool",
    ]
    for task in tasks:
        print(f"\n### {task}\n")
        result = agent.run(task, verbose=False)
        if not result.success:
            raise SystemExit(result.output)
        print(result.output)


    print("\n=== Example 4: Tools ===")
    agent.run("list tools")
    agent.run("tool:local_time")

if __name__ == "__main__":
    main()
