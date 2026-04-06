from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

from jose import JWTError, jwt

from app.core.config import get_settings


def _read_pem(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def create_access_token(subject: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    settings = get_settings()
    expire = datetime.now(UTC) + (expires_delta or timedelta(minutes=15))
    payload = {
        **subject,
        "exp": expire,
        "iat": datetime.now(UTC),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": str(uuid4()),
    }
    private_key = _read_pem(settings.jwt_private_key_path)
    return jwt.encode(payload, private_key, algorithm="RS256")


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    public_key = _read_pem(settings.jwt_public_key_path)
    return jwt.decode(
        token,
        public_key,
        algorithms=["RS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
    )


def verify_token_payload(token: str) -> dict[str, Any]:
    try:
        return decode_access_token(token)
    except JWTError as e:
        from app.core.exceptions import AuthError

        raise AuthError("Invalid or expired token") from e


def generate_refresh_token() -> str:
    return str(uuid4()) + str(uuid4()).replace("-", "")
