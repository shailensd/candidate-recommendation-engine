from __future__ import annotations

import re

from passlib.context import CryptContext

# Use PBKDF2-SHA256 to avoid bcrypt backend issues (esp. on newer Python builds).
# Still a standard, secure password hashing scheme.
_pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")


def hash_password(password: str) -> str:
    return _pwd_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _pwd_context.verify(password, password_hash)


def is_valid_email(email: str) -> bool:
    # Simple, practical validation.
    return re.match(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$", email or "") is not None


def password_strength_error(password: str) -> str | None:
    """
    Returns an error string if weak, else None.
    """
    if password is None:
        return "Password is required."
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not any(c.islower() for c in password):
        return "Password must contain a lowercase letter."
    if not any(c.isupper() for c in password):
        return "Password must contain an uppercase letter."
    if not any(c.isdigit() for c in password):
        return "Password must contain a number."
    return None

