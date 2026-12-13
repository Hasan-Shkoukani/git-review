"""Offline checks: python test_rag.py (fake embedder, no API key needed)."""
import io, zipfile
import numpy as np
import ingest, rag

class FakeClient:
    class embeddings:
        @staticmethod
        def create(model, input):
            def vec(t):
                v = np.zeros(64)
                for w in t.lower().split():
                    v[hash(w) % 64] += 1
                return type("E", (), {"embedding": v.tolist()})
            return type("R", (), {"data": [vec(t) for t in input]})

def test_ingest_filters():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("repo-abc/src/app.py", "def a():\n    return 1\n")
        z.writestr("repo-abc/README.md", "# hi")
        z.writestr("repo-abc/node_modules/x/index.js", "x=1")
        z.writestr("repo-abc/tests/test_a.py", "def test(): pass")
        z.writestr("repo-abc/logo.png", b"\x89PNG\0\0")
        z.writestr("repo-abc/app.min.js", "a=1")
        z.writestr("repo-abc/Dockerfile", "FROM python\nRUN pip install x\n")
    assert sorted(ingest.from_zip(buf.getvalue())) == ["Dockerfile", "src/app.py"]

def test_chunking_covers_everything_and_splits_large_files():
    text = "\n".join(f"def f{i}():\n    return {i}\n" for i in range(400))
    chunks = rag.chunk_file("big.py", text)
    assert len(chunks) > 5 and all(len(c["text"]) < rag.HARD_CHARS + 2100 for c in chunks)
    assert chunks[0]["start"] == 1 and chunks[-1]["end"] >= 1199
    assert any("def f399" in c["text"] for c in chunks)

def test_retrieval_diversity(tmp_path=None):
    import tempfile, os
    rag.CACHE_DB = os.path.join(tempfile.mkdtemp(), "c.sqlite")
    files = {f"m{i}.py": "\n".join(f"def sql_query_{i}_{j}(): pass\n" for j in range(300)) for i in range(5)}
    files["auth.py"] = "def login(password):\n    return check_password(password)\n"
    idx = rag.Index(FakeClient, files)
    hits = idx.search(["def login(password):"], total=10, per_file=3)
    assert hits[0]["path"] == "auth.py"
    from collections import Counter
    assert max(Counter(h["path"] for h in hits).values()) <= 3

if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
