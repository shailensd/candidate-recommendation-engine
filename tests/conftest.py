import re
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from api.main import create_app  # noqa: E402
from database import DatabaseManager  # noqa: E402


class FakeModel:
    """Stands in for the sentence-transformer: hashed word counts, no download."""
    max_seq_length = 256

    def tokenizer(self, text, **_):
        return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", text)]}

    def encode(self, texts, convert_to_tensor=False, **_):
        vectors = []
        for text in texts:
            v = np.full(64, 1e-6)
            for word in re.findall(r"[a-z0-9]+", text.lower()):
                v[zlib.crc32(word.encode()) % 64] += 1
            vectors.append(v)
        return np.array(vectors)


PYTHON_RESUME = "Ana Silva\nana.silva@example.com\nPython developer. Django, Flask, PostgreSQL, Docker, REST APIs, testing."
BAKER_RESUME = "Ben Cook\nben.cook@example.com\nBaker. Bread, pastry, cakes, sourdough, kitchen management."
STRONG_PASSWORD = "Str0ngPass"


@pytest.fixture
def client(tmp_path):
    app = create_app(model=FakeModel(), db=DatabaseManager(f"sqlite:///{tmp_path / 'test.db'}"))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def signed_in(client):
    r = client.post("/api/auth/signup", json={
        "username": "tester", "email": "tester@example.com", "password": STRONG_PASSWORD})
    assert r.status_code == 201, r.text
    return client
