from typing import Literal

from pydantic import BaseModel, Field

from api import settings


class SignupRequest(BaseModel):
    username: str = Field(max_length=64)
    email: str = Field(max_length=255)
    password: str = Field(max_length=128)
    full_name: str = Field(default="", max_length=255)


class LoginRequest(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str


class QuestionsRequest(BaseModel):
    job_description: str = Field(min_length=1, max_length=settings.MAX_JOB_CHARS)
    resume_text: str = Field(min_length=1, max_length=settings.MAX_TEXT_CHARS)
    mode: Literal["non_domain", "domain"]


class QuestionOut(BaseModel):
    question: str
    why_ask: str
    good_answer: str
    red_flags: str


class CandidateOut(BaseModel):
    rank: int
    candidate_id: str
    name: str
    email: str
    phone: str
    similarity_score: float
    status: str
    level: Literal["excellent", "good", "fair", "poor"]
    source: str
    resume_text: str


class DuplicateOut(BaseModel):
    type: str
    candidate_id: str
    name: str
    email: str
    reason: str


class RankResponse(BaseModel):
    candidates: list[CandidateOut]
    duplicates: list[DuplicateOut]
