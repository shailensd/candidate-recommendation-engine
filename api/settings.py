"""Configuration, read from environment variables."""
import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()  # before reading the settings below

logger = logging.getLogger(__name__)

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    SECRET_KEY = secrets.token_urlsafe(32)
    logger.warning("SECRET_KEY is not set: using a random one, so logins end on restart.")

COOKIE_NAME = "session"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
# Use "none" (with COOKIE_SECURE=true) when the app runs inside another site's iframe.
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()
SESSION_HOURS = 8

MAX_FILES = 30
MAX_MANUAL_RESUMES = 30
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_TEXT_CHARS = 60_000
MAX_JOB_CHARS = 20_000

LOGIN_ATTEMPTS = (10, 15 * 60)   # 10 failed tries per 15 minutes, per client and username
QUESTION_CALLS = (30, 60 * 60)   # 30 Gemini calls per hour, per user
RANK_CALLS = (30, 60 * 60)       # 30 ranking runs per hour, per user
