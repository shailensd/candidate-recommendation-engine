import io
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from docx import Document

from api import settings
from api.main import create_app
from engine.questions import QuestionError
from tests.conftest import BAKER_RESUME, PYTHON_RESUME, STRONG_PASSWORD, FakeModel

JOB = "We need a Python developer with Django, PostgreSQL and Docker experience."


def rank(client, **overrides):
    data = {"job_description": JOB, "manual_texts": [PYTHON_RESUME, BAKER_RESUME]}
    data.update(overrides)
    files = data.pop("files", None)
    return client.post("/api/rank", data=data, files=files)


def docx_bytes(text):
    buffer = io.BytesIO()
    document = Document()
    for line in text.splitlines():
        document.add_paragraph(line)
    document.save(buffer)
    return buffer.getvalue()


# --- accounts and sessions ---

def test_health_needs_no_login(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_protected_routes_need_login(client):
    assert client.get("/api/auth/me").status_code == 401
    assert rank(client).status_code == 401
    body = {"job_description": "j", "resume_text": "r", "mode": "domain"}
    assert client.post("/api/questions", json=body).status_code == 401


def test_signup_signs_you_in(signed_in):
    me = signed_in.get("/api/auth/me").json()
    assert me["username"] == "tester" and "password" not in me


def test_session_cookie_is_http_only(client):
    r = client.post("/api/auth/signup", json={"username": "a1", "email": "a1@example.com", "password": STRONG_PASSWORD})
    assert "httponly" in r.headers["set-cookie"].lower()


def test_signup_rejects_weak_password_and_duplicates(client):
    weak = {"username": "u", "email": "u@example.com", "password": "weak"}
    assert client.post("/api/auth/signup", json=weak).status_code == 400
    ok = {"username": "u", "email": "u@example.com", "password": STRONG_PASSWORD}
    assert client.post("/api/auth/signup", json=ok).status_code == 201
    assert client.post("/api/auth/signup", json=ok).status_code == 400


def test_signup_cannot_choose_a_role(client):
    body = {"username": "sneaky", "email": "s@example.com", "password": STRONG_PASSWORD, "role": "admin"}
    assert client.post("/api/auth/signup", json=body).status_code == 201
    assert client.app.state.db.authenticate(username="sneaky", password=STRONG_PASSWORD).role == "user"


def test_login_logout(client):
    assert client.post("/api/auth/login", json={"username": "demo", "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "demo", "password": "Demo@123"}).status_code == 200
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_repeated_failed_logins_are_blocked(client):
    for _ in range(settings.LOGIN_ATTEMPTS[0]):
        assert client.post("/api/auth/login", json={"username": "demo", "password": "x"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "demo", "password": "Demo@123"}).status_code == 429


def test_forged_and_expired_sessions_are_refused(client):
    forged = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, "wrong-key", algorithm="HS256")
    expired = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) - timedelta(hours=1)}, settings.SECRET_KEY, algorithm="HS256")
    for token in (forged, expired, "garbage"):
        client.cookies.set(settings.COOKIE_NAME, token)
        assert client.get("/api/auth/me").status_code == 401


def test_cross_site_writes_are_refused(client):
    r = client.post("/api/auth/login", json={"username": "demo", "password": "Demo@123"},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = client.post("/api/auth/login", json={"username": "demo", "password": "Demo@123"},
                    headers={"Origin": "http://testserver"})
    assert r.status_code == 200


# --- ranking ---

def test_rank_orders_by_relevance_and_returns_resume_text(signed_in):
    body = rank(signed_in).json()
    names = [c["name"] for c in body["candidates"]]
    assert names[0] == "Ana Silva" and set(names) == {"Ana Silva", "Ben Cook"}
    first = body["candidates"][0]
    assert first["rank"] == 1 and first["level"] in {"excellent", "good", "fair", "poor"}
    assert "Django" in first["resume_text"]


def test_rank_reports_duplicates(signed_in):
    body = rank(signed_in, manual_texts=[PYTHON_RESUME, PYTHON_RESUME, BAKER_RESUME]).json()
    assert len(body["candidates"]) == 2 and len(body["duplicates"]) == 1


def test_rank_accepts_docx(signed_in):
    files = [("files", ("ana.docx", docx_bytes(PYTHON_RESUME), "application/octet-stream"))]
    r = rank(signed_in, manual_texts=[BAKER_RESUME], files=files)
    assert r.status_code == 200
    assert {c["name"] for c in r.json()["candidates"]} == {"Ana Silva", "Ben Cook"}


@pytest.mark.parametrize("name,content,fragment", [
    ("resume.exe", b"MZ....", "only PDF and DOCX"),
    ("fake.pdf", b"this is not a pdf", "real PDF"),
    ("fake.docx", b"this is not a zip", "real DOCX"),
])
def test_rank_rejects_bad_files(signed_in, name, content, fragment):
    r = rank(signed_in, manual_texts=[], files=[("files", (name, content, "application/octet-stream"))])
    assert r.status_code == 400 and fragment in r.json()["detail"]


def test_rank_rejects_oversize_files(signed_in, monkeypatch):
    monkeypatch.setattr(settings, "MAX_FILE_BYTES", 100)
    r = rank(signed_in, manual_texts=[], files=[("files", ("a.pdf", b"%PDF" + b"x" * 200, "application/pdf"))])
    assert r.status_code == 400 and "MB" in r.json()["detail"]


def test_rank_rejects_missing_input_and_too_many(signed_in, monkeypatch):
    assert rank(signed_in, job_description="   ").status_code == 400
    assert rank(signed_in, manual_texts=["  "]).status_code == 400
    monkeypatch.setattr(settings, "MAX_MANUAL_RESUMES", 1)
    assert rank(signed_in).status_code == 400


def test_rank_is_rate_limited(tmp_path, monkeypatch):
    from database import DatabaseManager
    monkeypatch.setattr(settings, "RANK_CALLS", (1, 3600))
    from fastapi.testclient import TestClient
    app = create_app(model=FakeModel(), db=DatabaseManager(f"sqlite:///{tmp_path / 'r.db'}"))
    with TestClient(app) as c:
        c.post("/api/auth/login", json={"username": "demo", "password": "Demo@123"})
        assert rank(c).status_code == 200
        assert rank(c).status_code == 429


# --- interview questions ---

QUESTION = {"question": "Q", "why_ask": "W", "good_answer": "G", "red_flags": "R"}


def test_questions_returns_generated_list(signed_in, monkeypatch):
    seen = {}

    def fake(job, resume, mode):
        seen.update(job=job, resume=resume, mode=mode)
        return [QUESTION]

    monkeypatch.setattr("api.main.generate_questions", fake)
    body = {"job_description": JOB, "resume_text": PYTHON_RESUME, "mode": "non_domain"}
    r = signed_in.post("/api/questions", json=body)
    assert r.status_code == 200 and r.json() == [QUESTION]
    assert seen == {"job": JOB, "resume": PYTHON_RESUME, "mode": "non_domain"}


def test_questions_validates_input(signed_in):
    base = {"job_description": JOB, "resume_text": PYTHON_RESUME, "mode": "domain"}
    assert signed_in.post("/api/questions", json={**base, "mode": "expert"}).status_code == 422
    assert signed_in.post("/api/questions", json={**base, "resume_text": ""}).status_code == 422
    assert signed_in.post("/api/questions", json={**base, "resume_text": "x" * (settings.MAX_TEXT_CHARS + 1)}).status_code == 422


def test_questions_reports_gemini_problems(signed_in, monkeypatch):
    def failing(*_):
        raise QuestionError("Set GEMINI_API_KEY in your .env file to generate questions.")

    monkeypatch.setattr("api.main.generate_questions", failing)
    body = {"job_description": JOB, "resume_text": PYTHON_RESUME, "mode": "domain"}
    r = signed_in.post("/api/questions", json=body)
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]


def test_questions_are_rate_limited(tmp_path, monkeypatch):
    from database import DatabaseManager
    from fastapi.testclient import TestClient
    monkeypatch.setattr(settings, "QUESTION_CALLS", (2, 3600))
    monkeypatch.setattr("api.main.generate_questions", lambda *_: [QUESTION])
    app = create_app(model=FakeModel(), db=DatabaseManager(f"sqlite:///{tmp_path / 'q.db'}"))
    body = {"job_description": JOB, "resume_text": PYTHON_RESUME, "mode": "domain"}
    with TestClient(app) as c:
        c.post("/api/auth/login", json={"username": "demo", "password": "Demo@123"})
        assert [c.post("/api/questions", json=body).status_code for _ in range(3)] == [200, 200, 429]
