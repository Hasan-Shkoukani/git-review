import json
import os
import re
from collections import Counter

from dotenv import load_dotenv
from openai import OpenAI

import ingest
import rag

load_dotenv()

MODEL = os.getenv("CHAT_MODEL", "gpt-4.1-mini")
QUERIES = [
    "architecture, entry points and how modules fit together",
    "error handling, input validation, security and unsafe patterns",
    "performance: loops, I/O, database or network calls, caching, algorithmic complexity",
    "readability and maintainability: long or complex functions, duplication, naming, coupling",
]
SCHEMA = '{"overall_score": 0-100, "readability": 0-100, "maintainability": 0-100, "performance": 0-100, "description": "string"}'
_client = None


def client():
    global _client
    if _client is None:
        if not os.getenv("OPENAI_API"):
            raise RuntimeError("OPENAI_API is not set")
        _client = OpenAI(api_key=os.getenv("OPENAI_API"))
    return _client


def _overview(files: dict) -> str:
    langs = Counter(os.path.splitext(p)[1] or p for p in files).most_common(8)
    paths = sorted(files)[:150]
    more = f"\n... and {len(files) - 150} more" if len(files) > 150 else ""
    return f"{len(files)} files; types: {dict(langs)}\n" + "\n".join(paths) + more


def _parse(text: str) -> dict:
    try:
        data = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise RuntimeError("Model returned no JSON")
        data = json.loads(m.group(0))
    out = {k: max(0, min(100, int(float(data[k])))) for k in ("overall_score", "readability", "maintainability", "performance")}
    out["description"] = str(data.get("description", ""))
    return out


def analyze(files: dict) -> dict:
    if not files:
        raise ValueError("No functional source files found.")
    ctx = rag.Index(client(), files).search(QUERIES)
    sections = "\n\n".join(c["text"] for c in ctx)
    r = client().responses.create(
        model=MODEL,
        instructions="You are a senior code reviewer. Score the codebase from the sampled sections. "
                     "Cite specific files and concrete issues in the description. Reply with JSON only: " + SCHEMA,
        input=f"Repository overview:\n{_overview(files)}\n\nMost relevant code sections:\n{sections}",
        text={"format": {"type": "json_object"}},
    )
    return _parse(r.output_text)


def fetch_repo_and_analyze(url):
    return analyze(ingest.from_github(url, os.getenv("GITHUB_TOKEN")))


def analyze_uploaded_file(name, raw: bytes):
    return analyze(ingest.from_upload(name, raw))
