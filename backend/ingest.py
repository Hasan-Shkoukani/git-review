"""Turn an upload or a GitHub repo into {path: text}, keeping only functional source."""
import io
import os
import re
import zipfile

import requests

MAX_ARCHIVE = 150 * 1024 * 1024
MAX_FILE = 500_000
MAX_LINE = 2000  # longer lines mean minified/generated code

SKIP_DIRS = {
    ".git", "node_modules", "vendor", "third_party", "dist", "build", "out", "target",
    "__pycache__", ".venv", "venv", "env", ".next", ".idea", ".vscode", "coverage",
    "docs", "doc", "test", "tests", "__tests__", "spec", "specs", "e2e", "fixtures",
    "__mocks__", "examples", "samples", "assets", "static", "public", "migrations", "bower_components",
}
# not functional: docs, media, fonts, archives, binaries, data, lockfiles, maps
SKIP_EXT = {
    ".md", ".markdown", ".rst", ".txt", ".adoc", ".csv", ".tsv", ".log", ".lock", ".map", ".svg",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".bmp", ".pdf", ".mp3", ".mp4", ".mov", ".wav",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".zip", ".tar", ".gz", ".tgz", ".7z", ".jar", ".war",
    ".exe", ".dll", ".so", ".dylib", ".a", ".o", ".class", ".pyc", ".bin", ".onnx", ".pt", ".pkl",
    ".parquet", ".sqlite", ".db", ".ipynb", ".snap", ".pb", ".h5",
}
SKIP_NAME = re.compile(
    r"(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|Cargo\.lock|go\.sum|composer\.lock|Gemfile\.lock"
    r"|\.min\.(js|css)|\.(test|spec)\.\w+|_test\.(go|py|rs|c|cc|cpp)|^test_.*\.py|\.d\.ts|LICENSE.*|CHANGELOG.*"
    r"|\.gitignore|\.gitattributes|\.env(\..*)?)$",
    re.I,
)


def _text(path: str, data: bytes):
    """Decoded text if the file is functional source, else None."""
    parts = path.replace("\\", "/").split("/")
    if any(p.lower() in SKIP_DIRS for p in parts[:-1]):
        return None
    name = parts[-1]
    if SKIP_NAME.search(name) or os.path.splitext(name)[1].lower() in SKIP_EXT:
        return None
    if len(data) > MAX_FILE or b"\0" in data[:8192]:
        return None
    text = data.decode("utf-8", "replace")
    if not text.strip() or max(map(len, text.split("\n"))) > MAX_LINE:
        return None
    return text


def from_zip(raw: bytes) -> dict:
    files = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = [i for i in z.infolist() if not i.is_dir() and i.file_size <= MAX_FILE]
        top = {i.filename.split("/", 1)[0] for i in infos}
        strip = len(top) == 1 and all("/" in i.filename for i in infos)  # GitHub wraps in repo-sha/
        for i in infos:
            path = i.filename.split("/", 1)[1] if strip else i.filename
            text = _text(path, z.read(i))
            if text:
                files[path] = text
    return files


def from_upload(name: str, raw: bytes) -> dict:
    if raw[:4] == b"PK\x03\x04" and name.lower().endswith(".zip"):
        return from_zip(raw)
    text = _text(os.path.basename(name) or "upload", raw)
    if text is None:
        raise ValueError("File is empty, binary, minified, or not a functional source file.")
    return {name or "upload": text}


def from_github(url: str, token: str = None) -> dict:
    m = re.match(r"^https?://(?:www\.)?github\.com/([^/]+)/([^/?#]+)(?:/tree/([^?#]+))?", url.strip())
    if not m:
        raise ValueError("Invalid GitHub URL")
    owner, repo, ref = m.groups()
    repo = repo.removesuffix(".git")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    # one archive request instead of one request per file
    r = requests.get(f"https://api.github.com/repos/{owner}/{repo}/zipball/{ref or ''}",
                     headers=headers, stream=True, timeout=60)
    if r.status_code in (401, 403, 404):
        raise ValueError("Repository not found, private, or rate limited (set GITHUB_TOKEN).")
    r.raise_for_status()
    buf = io.BytesIO()
    for part in r.iter_content(1 << 20):
        buf.write(part)
        if buf.tell() > MAX_ARCHIVE:
            raise ValueError("Repository archive is too large (limit 150 MB).")
    files = from_zip(buf.getvalue())
    if not files:
        raise ValueError("No functional source files found in the repository.")
    return files
