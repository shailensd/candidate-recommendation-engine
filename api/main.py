"""FastAPI backend: login, ranking and interview questions."""
import io
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import urlparse

import jwt
from fastapi import Cookie, Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse

from api import settings
from api.limits import RateLimiter
from api.schemas import (
    CandidateOut,
    DuplicateOut,
    LoginRequest,
    QuestionOut,
    QuestionsRequest,
    RankResponse,
    SignupRequest,
    UserOut,
)
from database import DatabaseManager
from engine.questions import QuestionError, generate_questions
from engine.recommender import process_candidates

logger = logging.getLogger(__name__)

FILE_SIGNATURES = {"pdf": b"%PDF", "docx": b"PK"}
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


class Upload(io.BytesIO):
    """An uploaded file in the shape the parser expects (a readable object with .name)."""

    def __init__(self, name: str, data: bytes):
        super().__init__(data)
        self.name = name


def create_app(model=None, db: DatabaseManager | None = None) -> FastAPI:
    """Build the app. Tests pass a fake `model` and a throwaway `db`."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.model = model or _load_model()
        app.state.db = db or DatabaseManager()
        yield

    app = FastAPI(title="Candidate Recommendation Engine", lifespan=lifespan)
    login_limit = RateLimiter(settings.LOGIN_ATTEMPTS)
    question_limit = RateLimiter(settings.QUESTION_CALLS)
    rank_limit = RateLimiter(settings.RANK_CALLS)

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        # Browsers send Origin on cross-site writes; refuse any that is not this site.
        origin = request.headers.get("origin")
        if request.method in UNSAFE_METHODS and origin and urlparse(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request refused."}, status_code=403)
        return await call_next(request)

    def set_session(response: Response, user_id: int) -> None:
        expires = datetime.now(timezone.utc) + timedelta(hours=settings.SESSION_HOURS)
        token = jwt.encode({"sub": str(user_id), "exp": expires}, settings.SECRET_KEY, algorithm="HS256")
        response.set_cookie(
            settings.COOKIE_NAME,
            token,
            max_age=settings.SESSION_HOURS * 3600,
            httponly=True,
            secure=settings.COOKIE_SECURE,
            samesite=settings.COOKIE_SAMESITE,
        )

    def current_user(request: Request, session: Annotated[str | None, Cookie(alias=settings.COOKIE_NAME)] = None):
        unauthorized = HTTPException(401, "Please sign in.")
        if not session:
            raise unauthorized
        try:
            user_id = int(jwt.decode(session, settings.SECRET_KEY, algorithms=["HS256"])["sub"])
        except (jwt.PyJWTError, KeyError, ValueError):
            raise unauthorized
        user = request.app.state.db.get_user(user_id)
        if user is None:
            raise unauthorized
        return user

    def user_out(user) -> UserOut:
        return UserOut(id=user.id, username=user.username, email=user.email, full_name=user.full_name)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.post("/api/auth/signup", response_model=UserOut, status_code=201)
    def signup(body: SignupRequest, request: Request, response: Response):
        database = request.app.state.db
        ok, message = database.create_user(
            username=body.username, email=body.email, password=body.password,
            full_name=body.full_name, role="user",  # the role is never taken from the client
        )
        if not ok:
            raise HTTPException(400, message)
        user = database.authenticate(username=body.username, password=body.password)
        set_session(response, user.id)
        return user_out(user)

    @app.post("/api/auth/login", response_model=UserOut)
    def login(body: LoginRequest, request: Request, response: Response):
        key = f"{request.client.host if request.client else '?'}:{body.username.strip().lower()}"
        login_limit.check(key)
        user = request.app.state.db.authenticate(username=body.username, password=body.password)
        if user is None:
            login_limit.record(key)
            raise HTTPException(401, "Invalid username or password.")
        login_limit.reset(key)
        set_session(response, user.id)
        return user_out(user)

    @app.post("/api/auth/logout", status_code=204)
    def logout(response: Response):
        response.delete_cookie(settings.COOKIE_NAME, samesite=settings.COOKIE_SAMESITE, secure=settings.COOKIE_SECURE)

    @app.get("/api/auth/me", response_model=UserOut)
    def me(user=Depends(current_user)):
        return user_out(user)

    @app.post("/api/rank", response_model=RankResponse)
    def rank(
        request: Request,
        job_description: Annotated[str, Form(max_length=settings.MAX_JOB_CHARS)],
        files: Annotated[list[UploadFile], File()] = [],
        manual_texts: Annotated[list[str], Form()] = [],
        user=Depends(current_user),
    ):
        rank_limit.hit(f"user:{user.id}")
        manual_texts = [t for t in manual_texts if t.strip()]
        if not job_description.strip():
            raise HTTPException(400, "Please enter a job description.")
        if not files and not manual_texts:
            raise HTTPException(400, "Please provide at least one resume.")
        if len(files) > settings.MAX_FILES or len(manual_texts) > settings.MAX_MANUAL_RESUMES:
            raise HTTPException(400, f"Too many resumes (up to {settings.MAX_FILES} files and {settings.MAX_MANUAL_RESUMES} pasted).")
        if any(len(t) > settings.MAX_TEXT_CHARS for t in manual_texts):
            raise HTTPException(400, "A pasted resume is too long.")

        uploads = []
        for f in files:
            name = f.filename or "resume"
            extension = name.rsplit(".", 1)[-1].lower()
            if extension not in FILE_SIGNATURES:
                raise HTTPException(400, f"{name}: only PDF and DOCX files are accepted.")
            data = f.file.read(settings.MAX_FILE_BYTES + 1)
            if len(data) > settings.MAX_FILE_BYTES:
                raise HTTPException(400, f"{name}: files can be up to {settings.MAX_FILE_BYTES // (1024 * 1024)} MB.")
            if not data.startswith(FILE_SIGNATURES[extension]):
                raise HTTPException(400, f"{name}: this does not look like a real {extension.upper()} file.")
            uploads.append(Upload(name, data))

        df, duplicates = process_candidates(request.app.state.model, job_description, uploads, manual_texts)
        if df.empty:
            raise HTTPException(422, "No readable text was found in the resumes.")
        candidates = [
            CandidateOut(
                rank=int(r["Rank"]), candidate_id=r["Candidate ID"], name=r["Name"], email=r["Email"],
                phone=r["Phone"], similarity_score=float(r["Similarity Score"]), status=r["Status"],
                level=r["Status Class"].removeprefix("status-"), source=r["Source"], resume_text=r["Resume Text"],
            )
            for _, r in df.iterrows()
        ]
        return RankResponse(
            candidates=candidates,
            duplicates=[DuplicateOut(**{k: str(d[k]) for k in DuplicateOut.model_fields}) for d in duplicates],
        )

    @app.post("/api/questions", response_model=list[QuestionOut])
    def questions(body: QuestionsRequest, user=Depends(current_user)):
        question_limit.hit(f"user:{user.id}")
        try:
            return generate_questions(body.job_description, body.resume_text, body.mode)
        except QuestionError as e:
            raise HTTPException(503, str(e))

    return app


def _load_model():
    from ml_utils.embedding_model import load_embedding_model
    return load_embedding_model()


def get_app() -> FastAPI:
    return create_app()
