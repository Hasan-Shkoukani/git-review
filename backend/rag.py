"""Chunking, cached batched embeddings, and numpy retrieval."""
import hashlib
import os
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor

import numpy as np

EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
CACHE_DB = os.getenv("EMBED_CACHE", os.path.join(os.path.dirname(__file__), ".cache", "embeddings.sqlite"))
MAX_CHARS, HARD_CHARS = 1500, 2200
BATCH, WORKERS = 128, 4
MAX_CHUNKS = 12000  # shortcut: head-truncates giant repos, upgrade to per-file prioritisation

# lines where a new function/class/etc. starts: preferred split points
BOUNDARY = re.compile(
    r"^\s{0,4}(@\w|def |class |async |function |export |public |private |protected |static |func |fn |pub |impl |"
    r"struct |enum |trait |interface |type |module |namespace |void |int |const \w+\s*=\s*(async\s*)?\()"
)


def chunk_file(path: str, text: str) -> list:
    """Split into line-aligned sections, cutting at definition starts or blank lines once big enough."""
    out, buf, size, start = [], [], 0, 1

    def flush(end):
        body = "\n".join(buf).strip("\n")
        if body.strip():
            out.append({"path": path, "start": start, "end": end, "text": f"# {path}:{start}-{end}\n{body}"})

    for no, line in enumerate(text.split("\n"), 1):
        if buf and ((size >= MAX_CHARS and (not line.strip() or BOUNDARY.match(line))) or size >= HARD_CHARS):
            flush(no - 1)
            buf, size, start = [], 0, no
        buf.append(line)
        size += len(line) + 1
    flush(start + len(buf) - 1)
    return out


def _cache():
    os.makedirs(os.path.dirname(CACHE_DB), exist_ok=True)
    con = sqlite3.connect(CACHE_DB, timeout=30)
    con.execute("CREATE TABLE IF NOT EXISTS emb (k TEXT PRIMARY KEY, v BLOB)")
    return con


def embed(client, texts: list) -> np.ndarray:
    """Unit-normalised float32 embeddings; cached by content hash so unchanged code is never re-embedded."""
    keys = [hashlib.sha256(f"{EMBED_MODEL}\0{t}".encode()).hexdigest() for t in texts]
    vecs, con = {}, _cache()
    try:
        for i in range(0, len(keys), 500):
            part = keys[i:i + 500]
            q = ",".join("?" * len(part))
            for k, v in con.execute(f"SELECT k, v FROM emb WHERE k IN ({q})", part):
                vecs[k] = np.frombuffer(v, dtype=np.float32)
        todo = [i for i, k in enumerate(keys) if k not in vecs]
        batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]

        def run(idx):
            r = client.embeddings.create(model=EMBED_MODEL, input=[texts[i][:6000] for i in idx])
            return [np.asarray(e.embedding, dtype=np.float32) for e in r.data]

        with ThreadPoolExecutor(WORKERS) as ex:
            for idx, res in zip(batches, ex.map(run, batches)):
                for i, v in zip(idx, res):
                    vecs[keys[i]] = v / (np.linalg.norm(v) or 1.0)
                    con.execute("INSERT OR REPLACE INTO emb VALUES (?,?)", (keys[i], vecs[keys[i]].tobytes()))
        con.commit()
    finally:
        con.close()
    return np.stack([vecs[k] for k in keys]) if keys else np.zeros((0, 1), np.float32)


class Index:
    def __init__(self, client, files: dict):
        self.client = client
        self.chunks = [c for p, t in files.items() for c in chunk_file(p, t)][:MAX_CHUNKS]
        self.matrix = embed(client, [c["text"] for c in self.chunks])

    def search(self, queries: list, total: int = 24, per_file: int = 3) -> list:
        """Round-robin over queries so every quality angle is represented; cap chunks per file for diversity."""
        if not self.chunks:
            return []
        scores = self.matrix @ embed(self.client, queries).T  # (chunks, queries)
        ranked = [np.argsort(-scores[:, j])[:total * 3] for j in range(len(queries))]
        picked, seen, per = [], set(), {}
        for rank in range(total * 3):
            for r in ranked:
                if rank >= len(r) or len(picked) >= total:
                    continue
                i = int(r[rank])
                p = self.chunks[i]["path"]
                if i in seen or per.get(p, 0) >= per_file:
                    continue
                seen.add(i)
                per[p] = per.get(p, 0) + 1
                picked.append(self.chunks[i])
        return picked
