import os
import secrets
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

_MIN_SECRET_LEN = 32


def _secret(name, min_len=_MIN_SECRET_LEN):
    """Return a strong secret from the environment.

    - Production (FLASK_ENV=production / RENDER / VERCEL): the variable MUST be
      set and at least `min_len` characters — no fallback, app refuses to boot.
    - Development/testing: falls back to a random per-process secret so tokens
      are never signed with a publicly known key (JWTs simply invalidate on
      restart, which is acceptable for dev).
    """
    value = os.environ.get(name)
    production = (
        os.environ.get("FLASK_ENV") == "production"
        or os.environ.get("RENDER") == "1"
        or os.environ.get("VERCEL") == "1"
    )
    if value:
        if len(value) < min_len:
            raise RuntimeError(
                f"{name} is too weak: must be at least {min_len} characters")
        return value
    if production:
        raise RuntimeError(f"{name} must be set via environment variable")
    return secrets.token_hex(32)


def _database_url():
    """DATABASE_URL with scheme normalization.

    Some providers (e.g. Render-style connection strings) emit the
    ``postgres://`` scheme, which SQLAlchemy does not accept — normalize
    to ``postgresql://``. SQLite URLs pass through untouched.
    """
    url = os.environ.get('DATABASE_URL', 'sqlite:////tmp/agro_db.sqlite')
    if url.startswith('postgres://'):
        url = 'postgresql://' + url[len('postgres://'):]
    return url


class Config:
    SECRET_KEY = _secret("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = _database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_recycle': 300,
        'pool_timeout': 30
    }
    JWT_SECRET_KEY = _secret("JWT_SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)
    UPLOAD_FOLDER = 'uploads'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
