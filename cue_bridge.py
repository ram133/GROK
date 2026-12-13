import sys
import requests

def query_ollama(prompt, model="qwen2.5:latest"):
    full_prompt = f"Always reply in English. Never use another language. Directly fulfill this request without asking clarifying questions: {prompt}"
    try:
        response = requests.post(
            "http://127.0.0.1:11434/api/generate",
            json={"model": model, "prompt": full_prompt, "stream": False},
            timeout=120
        )
        return response.json().get("response", "").strip()
    except Exception as e:
        print(f"Ollama connection error: {e}", file=sys.stderr)
        return None

if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) > 1 else "Default task"
    result = query_ollama(task)
    if result:
        print(result)
