"""Environment configuration. Secrets come only from environment variables (HF Space secrets or a local .env)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except Exception:
    pass


def env(name, default=""):
    return os.getenv(name, default).strip()


ANTHROPIC_API_KEY = lambda: env("ANTHROPIC_API_KEY")
CLAUDE_MODEL = lambda: env("CLAUDE_MODEL", "claude-sonnet-5-5")
APP_PASSWORD = lambda: env("APP_PASSWORD")
INSTAGRAM_COOKIES = lambda: os.getenv("INSTAGRAM_COOKIES", "")
ALLOWED_ORIGIN = lambda: env("ALLOWED_ORIGIN", "*")
WHISPER_MODEL = lambda: env("WHISPER_MODEL", "small")
PRICE_IN = lambda: float(env("PRICE_INPUT_PER_MTOK", "2") or 2)
PRICE_OUT = lambda: float(env("PRICE_OUTPUT_PER_MTOK", "10") or 10)
# TESTING ONLY: replaces the Claude call with a fixed fake answer. Shown as a red banner in the UI.
MOCK_CLAUDE = lambda: env("MOCK_CLAUDE", "0") == "1"

DATA_DIR = Path(env("DATA_DIR", str(Path(__file__).resolve().parent.parent / "data")))
TEMP_DIR = Path(env("TEMP_DIR", str(Path(__file__).resolve().parent.parent / "temp")))
DATA_DIR.mkdir(parents=True, exist_ok=True)
TEMP_DIR.mkdir(parents=True, exist_ok=True)


def temp_is_empty():
    return not any(TEMP_DIR.iterdir())
