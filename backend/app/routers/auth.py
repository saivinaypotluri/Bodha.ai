from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.dependencies import get_db, get_refresh_cookie
from app.core.exceptions import AuthError
from app.services import auth_service
from app.utils.envelope import ok

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/google/login")
async def google_login(redirect: str = Query("/app")):
    url = await auth_service.build_google_login_url(redirect)
    return RedirectResponse(url)


@router.get("/google/callback")
async def google_callback(
    request: Request,
    response: Response,
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    try:
        access, refresh_cookie, meta = await auth_service.handle_google_callback(db, code, state)
    except AuthError as e:
        return RedirectResponse(f"{settings.frontend_url.rstrip('/')}/login?error={quote(e.message)}")
    from urllib.parse import quote as q

    user_enc = q(__import__("json").dumps(meta["user"]))
    loc = (
        f"{settings.frontend_url.rstrip('/')}/auth/callback"
        f"?access_token={q(access)}&redirect={q(meta['redirect'])}&user={user_enc}"
    )
    resp = RedirectResponse(loc, status_code=302)
    secure = settings.environment == "production"
    resp.set_cookie(
        key="refresh_token",
        value=refresh_cookie,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=7 * 86400,
        path="/",
    )
    return resp


@router.post("/refresh")
async def refresh_session(
    db: AsyncSession = Depends(get_db),
    refresh: str | None = Depends(get_refresh_cookie),
):
    if not refresh:
        raise AuthError("Missing refresh token")
    access, new_cookie = await auth_service.refresh_tokens(db, refresh)
    settings = get_settings()
    secure = settings.environment == "production"
    from fastapi.responses import JSONResponse

    r = JSONResponse(content=ok({"access_token": access}))
    r.set_cookie(
        key="refresh_token",
        value=new_cookie,
        httponly=True,
        secure=secure,
        samesite="lax",
        max_age=7 * 86400,
        path="/",
    )
    return r


@router.post("/logout")
async def logout(refresh: str | None = Depends(get_refresh_cookie)):
    from fastapi.responses import JSONResponse

    r = JSONResponse(content=ok({"logged_out": True}))
    r.delete_cookie("refresh_token", path="/")
    return r
