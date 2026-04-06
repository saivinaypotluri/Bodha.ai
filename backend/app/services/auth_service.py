import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from passlib.hash import bcrypt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthError
from app.core.security import create_access_token, generate_refresh_token
from app.models.db.refresh_token import RefreshToken
from app.models.db.user import User


async def build_google_login_url(redirect_after: str) -> str:
    settings = get_settings()
    state = secrets.token_urlsafe(16)
    from urllib.parse import quote

    full_state = f"{state}:{quote(redirect_after, safe='')}"
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": f"{settings.api_public_url.rstrip('/')}/api/v1/auth/google/callback",
        "response_type": "code",
        "scope": "openid email profile",
        "state": full_state,
        "access_type": "offline",
        "prompt": "consent",
    }
    q = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items())
    return f"https://accounts.google.com/o/oauth2/v2/auth?{q}"


async def handle_google_callback(
    session: AsyncSession, code: str, state: str
) -> tuple[str, str, dict[str, Any]]:
    settings = get_settings()
    token_url = "https://oauth2.googleapis.com/token"
    redirect_uri = f"{settings.api_public_url.rstrip('/')}/api/v1/auth/google/callback"
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(
            token_url,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        r.raise_for_status()
        body = r.json()
    id_tok = body.get("id_token")
    if not id_tok:
        raise AuthError("No id_token from Google")
    idinfo = google_id_token.verify_oauth2_token(
        id_tok, google_requests.Request(), settings.google_client_id
    )
    google_sub = str(idinfo["sub"])
    email = str(idinfo.get("email", ""))
    name = idinfo.get("name")
    picture = idinfo.get("picture")

    result = await session.execute(select(func.count()).select_from(User).where(User.deleted_at.is_(None)))
    user_count = int(result.scalar_one())
    role = "admin" if user_count == 0 else "user"

    existing = await session.execute(select(User).where(User.google_id == google_sub))
    user = existing.scalar_one_or_none()
    if user:
        user.email = email
        user.name = name
        user.avatar_url = picture
    else:
        user = User(
            google_id=google_sub,
            email=email,
            name=name,
            avatar_url=picture,
            role=role,
        )
        session.add(user)
    await session.flush()

    access = create_access_token({"sub": str(user.id), "role": user.role})
    rid = uuid.uuid4()
    raw_secret = secrets.token_urlsafe(48)
    family_id = uuid.uuid4()
    expires = datetime.now(UTC) + timedelta(days=7)
    rt = RefreshToken(
        id=rid,
        user_id=user.id,
        family_id=family_id,
        token_hash=bcrypt.hash(raw_secret),
        used=False,
        expires_at=expires,
    )
    session.add(rt)
    await session.commit()

    redirect_after = "/app"
    if ":" in state:
        parts = state.split(":", 1)
        if len(parts) == 2:
            from urllib.parse import unquote

            redirect_after = unquote(parts[1]) or "/app"

    user_payload = {
        "id": str(user.id),
        "email": user.email,
        "name": user.name,
        "role": user.role,
    }
    cookie_refresh = f"{rid}.{raw_secret}"
    return access, cookie_refresh, {"redirect": redirect_after, "user": user_payload}


async def invalidate_family(session: AsyncSession, family_id: uuid.UUID) -> None:
    from sqlalchemy import update

    await session.execute(
        update(RefreshToken).where(RefreshToken.family_id == family_id).values(used=True)
    )


async def refresh_tokens(session: AsyncSession, cookie_value: str) -> tuple[str, str]:
    parts = cookie_value.split(".", 1)
    if len(parts) != 2:
        raise AuthError("Invalid refresh cookie")
    try:
        rid = uuid.UUID(parts[0])
    except ValueError as e:
        raise AuthError("Invalid refresh cookie") from e
    secret = parts[1]
    row = await session.get(RefreshToken, rid)
    if not row:
        raise AuthError("Invalid refresh token")
    if row.used:
        await invalidate_family(session, row.family_id)
        await session.commit()
        raise AuthError("Refresh token reuse detected")
    if row.expires_at < datetime.now(UTC):
        raise AuthError("Refresh expired")
    try:
        valid = bcrypt.verify(secret, row.token_hash)
    except ValueError:
        valid = False
    if not valid:
        raise AuthError("Invalid refresh token")

    row.used = True
    new_id = uuid.uuid4()
    new_secret = secrets.token_urlsafe(48)
    new_row = RefreshToken(
        id=new_id,
        user_id=row.user_id,
        family_id=row.family_id,
        token_hash=bcrypt.hash(new_secret),
        used=False,
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    session.add(new_row)
    await session.flush()

    user = await session.get(User, row.user_id)
    if not user or user.deleted_at is not None:
        raise AuthError("User not found")
    access = create_access_token({"sub": str(user.id), "role": user.role})
    await session.commit()
    new_cookie = f"{new_id}.{new_secret}"
    return access, new_cookie
