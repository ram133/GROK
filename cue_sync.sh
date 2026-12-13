set -euo pipefail

PROMPT="$(pbpaste)"
if [ -z "$PROMPT" ]; then
  printf 'Clipboard is empty. Copy a message from Cue first.\n' >&2
  exit 1
fi

if ! command -v agy >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/agy" ]; then
  curl -fsSL https://antigravity.google/cli/install.sh | bash
fi
export PATH="$HOME/.local/bin:$PATH"
command -v agy >/dev/null 2>&1 || { printf 'Antigravity CLI was not found.\n' >&2; exit 1; }

python3 - <<'PY'
import json
import shutil
from pathlib import Path

p = Path.home() / ".gemini/antigravity-cli/settings.json"
p.parent.mkdir(parents=True, exist_ok=True)
if p.exists():
    settings = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(settings, dict):
        raise SystemExit(f"Settings are not a JSON object; left unchanged: {p}")
    backup = p.with_suffix(p.suffix + ".bak")
    if not backup.exists():
        shutil.copy2(p, backup)
else:
    settings = {}
settings["useG1Credits"] = False
tmp = p.with_suffix(p.suffix + ".tmp")
tmp.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
tmp.replace(p)
print("AI-credit overages are off.")
PY

cd "$HOME/GROK/.cue-bridge-workspace" 2>/dev/null || { mkdir -p "$HOME/GROK/.cue-bridge-workspace" && cd "$HOME/GROK/.cue-bridge-workspace"; }
env -u GEMINI_API_KEY -u GOOGLE_API_KEY -u GOOGLE_APPLICATION_CREDENTIALS -u GOOGLE_CLOUD_PROJECT -u GOOGLE_CLOUD_PROJECT_ID -u GOOGLE_CLOUD_LOCATION -u GOOGLE_CLOUD_QUOTA_PROJECT -u AGY_ADC_AUTH agy -p "Answer in English only. Never use another language. Draft a helpful reply to this Cue message: $PROMPT" --sandbox --print-timeout 10m | tee /dev/tty | pbcopy
