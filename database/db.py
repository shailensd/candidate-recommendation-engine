from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from database.auth import hash_password, is_valid_email, password_strength_error, verify_password
from database.models import Base, User


@dataclass(frozen=True)
class AuthUser:
    id: int
    username: str
    email: str
    full_name: str
    role: str


class DatabaseManager:
    """
    Simple SQLite-backed user DB for Streamlit auth.
    """

    def __init__(self, db_url: str | None = None) -> None:
        if db_url is None:
            db_url = os.getenv("DATABASE_URL")  # e.g. a hosted Postgres in production
        if db_url is None:
            # Keep the DB inside the project directory by default.
            db_path = Path(os.getenv("CANDIDATE_REC_DB", "candidate_recommendation.db")).resolve()
            db_url = f"sqlite:///{db_path}"

        # `check_same_thread=False` because web servers use threads (SQLite only).
        connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
        self._engine = create_engine(db_url, connect_args=connect_args, pool_pre_ping=True)
        Base.metadata.create_all(self._engine)

        self._ensure_default_users()

    def _session(self) -> Session:
        return Session(self._engine)

    def _ensure_default_users(self) -> None:
        """
        Create the demo account if it doesn't exist. Its password is public,
        so it must stay an ordinary user.
        """
        with self._session() as s:
            existing = set(s.scalars(select(User.username)).all())

            if "demo" not in existing:
                s.add(
                    User(
                        username="demo",
                        email="demo@example.com",
                        full_name="Demo User",
                        password_hash=hash_password("Demo@123"),
                        role="user",
                        is_active=True,
                    )
                )

            s.commit()

    def create_user(
        self,
        *,
        username: str,
        email: str,
        password: str,
        full_name: str = "",
        role: str = "user",
    ) -> tuple[bool, str]:
        username = (username or "").strip()
        email = (email or "").strip().lower()
        full_name = (full_name or "").strip()

        if not username:
            return False, "Username is required."
        if not is_valid_email(email):
            return False, "Please enter a valid email."

        pw_err = password_strength_error(password)
        if pw_err:
            return False, pw_err

        with self._session() as s:
            if s.scalar(select(User).where(User.username == username)) is not None:
                return False, "Username already exists."
            if s.scalar(select(User).where(User.email == email)) is not None:
                return False, "Email is already registered."

            s.add(
                User(
                    username=username,
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
            )
            s.commit()

        return True, "Account created successfully."

    def get_user(self, user_id: int) -> AuthUser | None:
        """Look up an active user by id, or None."""
        with self._session() as s:
            user = s.get(User, user_id)
            if user is None or not user.is_active:
                return None
            return AuthUser(
                id=user.id,
                username=user.username,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
            )

    def authenticate(self, *, username: str, password: str) -> AuthUser | None:
        username = (username or "").strip()
        if not username or not password:
            return None

        with self._session() as s:
            user = s.scalar(select(User).where(User.username == username))
            if user is None or not user.is_active:
                return None
            if not verify_password(password, user.password_hash):
                return None

            user.last_login_at = datetime.utcnow()
            s.commit()

            return AuthUser(
                id=user.id,
                username=user.username,
                email=user.email,
                full_name=user.full_name,
                role=user.role,
            )

