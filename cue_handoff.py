#!/usr/bin/env python3
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GROK = ROOT / ".venv" / "bin" / "grok"
OUTPUT = ROOT / "cue-handoff.md"
MODEL = "qwen2.5:latest"


def main() -> int:
    task = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else input("Task for local Ollama: ").strip()
    if not task:
        print("No task entered; nothing was run.", file=sys.stderr)
        return 2
    if not GROK.is_file():
        print(f"GROK executable not found: {GROK}\nActivate/install the project .venv first.", file=sys.stderr)
        return 2

    env = os.environ.copy()
    for key in ("XAI_API_KEY", "XAI_BASE_URL", "XAI_MODEL"):
        env.pop(key, None)
    env["OLLAMA_BASE_URL"] = "http://127.0.0.1:11434"

    command = [
        str(GROK), task,
        "--provider", "ollama",
        "--model", MODEL,
        "--quiet",
    ]
    result = subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=True)
    if result.returncode != 0:
        message = result.stderr.strip() or result.stdout.strip() or f"grok exited with status {result.returncode}"
        print(message, file=sys.stderr)
        return result.returncode

    draft = result.stdout.strip()
    if not draft:
        print("GROK returned an empty draft; nothing was saved.", file=sys.stderr)
        return 1

    OUTPUT.write_text(
        f"# Local Ollama draft for Cue\n\n**Task**\n\n{task}\n\n**Draft**\n\n{draft}\n",
        encoding="utf-8",
    )
    print(draft)
    print(f"\nSaved locally: {OUTPUT}")

    pbcopy = shutil.which("pbcopy")
    if pbcopy:
        copied = subprocess.run([pbcopy], input=draft, text=True, capture_output=True)
        if copied.returncode == 0:
            print("Draft copied to clipboard. Review it, then paste into Cue manually.")
        else:
            print("Clipboard copy failed; use the saved file instead.", file=sys.stderr)
    else:
        print("Clipboard utility not found; open the saved file and paste manually.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
