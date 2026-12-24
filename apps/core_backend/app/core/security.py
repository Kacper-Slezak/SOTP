from datetime import UTC, datetime, timedelta

import bcrypt
from app.core.config import Config
from jose import jwt

if not Config.SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY is not set. Generate one with `openssl rand -hex 32`."
    )

SECRET_KEY = Config.SECRET_KEY
ALGORITHM = Config.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = Config.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = Config.REFRESH_TOKEN_EXPIRE_DAYS


def hash_password(password: str) -> str:
    """Hash the password using bcrypt algorithm."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed_password: str) -> bool:
    """Verify the password against the hashed password."""
    return bcrypt.checkpw(password.encode(), hashed_password.encode())


def create_access_token(data: dict) -> str:
    exp = datetime.now(UTC) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = data.copy()
    payload.update({"exp": exp, "type": "access"})

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode a JWT token and return the payload."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired") from None
    except jwt.JWTError:
        raise ValueError("Invalid token") from None


def create_refresh_token(data: dict) -> str:
    """Create a JWT refresh token with a longer expiration time."""
    exp = datetime.now(UTC) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    payload = data.copy()
    payload.update({"exp": exp, "type": "refresh"})

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
