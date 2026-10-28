from urllib.parse import quote

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from annx.auth import service, sso
from annx.identity import AnnxPrincipal, get_annx_principal
from app.core.deps import get_db
from app.core.errors import AuthenticationError, ConflictError

router = APIRouter(tags=["sign-in"])


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class SessionOut(BaseModel):
    token: str
    expires_at: str
    idle_minutes: int
    method: str


class EmailIn(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class ResetIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=1, max_length=256)


class ChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class AuthConfig(BaseModel):
    password: bool
    sso: bool
    sso_provider_name: str
    idle_minutes: int
    developer_keys: bool  # the synthetic demo keys, development only


@router.get("/auth/config", response_model=AuthConfig)
def config(request: Request) -> AuthConfig:
    s = request.app.state.settings
    return AuthConfig(password=True, sso=sso.configured(s), sso_provider_name=s.sso_provider_name,
                      idle_minutes=s.session_idle_minutes, developer_keys=s.env in ("dev", "test"))


@router.post("/auth/login", response_model=SessionOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)) -> SessionOut:
    session = service.login(db, request.app.state.settings, body.email, body.password)
    db.commit()
    return SessionOut(**session.__dict__)


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)) -> Response:
    """Ends the current session (a development key is simply forgotten by the browser)."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer" and token.startswith(service.SESSION_PREFIX):
        service.end_session(db, token.strip())
        db.commit()
    return Response(status_code=204)


@router.post("/auth/password/forgot", status_code=202)
def forgot(body: EmailIn, request: Request, db: Session = Depends(get_db)) -> dict:
    service.request_reset(db, request.app.state.settings, body.email)
    db.commit()
    return {"message": "If that email can sign in with a password, a reset link is on its way. It is valid 24 hours."}


@router.post("/auth/password/reset", status_code=204)
def reset(body: ResetIn, db: Session = Depends(get_db)) -> Response:
    service.reset_password(db, body.token, body.new_password)
    db.commit()
    return Response(status_code=204)


@router.post("/auth/password/change", status_code=204)
def change(body: ChangeIn, p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> Response:
    service.change_password(db, p.user_id, body.current_password, body.new_password)
    db.commit()
    return Response(status_code=204)


@router.get("/auth/sso/start")
def sso_start(request: Request, db: Session = Depends(get_db)) -> Response:
    """Sends the browser to the corporate identity provider."""
    settings = request.app.state.settings
    try:
        url = sso.start(db, settings, request.app.state.http)
    except ConflictError as exc:
        return _back_to_login(settings, str(exc))
    db.commit()
    return RedirectResponse(url, status_code=302)


@router.get("/auth/sso/callback")
def sso_callback(request: Request, code: str = "", state: str = "", error: str = "", error_description: str = "",
                 db: Session = Depends(get_db)) -> Response:
    settings = request.app.state.settings
    if error:
        return _back_to_login(settings, error_description or "The identity provider cancelled the sign-in.")
    try:
        session = sso.finish(db, settings, request.app.state.http, code, state)
    except (AuthenticationError, ConflictError) as exc:
        db.commit()
        return _back_to_login(settings, str(exc))
    db.commit()
    # the token travels in the fragment, which browsers never send to servers or put in logs
    return RedirectResponse(f"{settings.web_url.rstrip('/')}/sso/complete#token={session.token}"
                            f"&expires_at={quote(session.expires_at)}", status_code=302)


def _back_to_login(settings, message: str) -> RedirectResponse:  # noqa: ANN001
    return RedirectResponse(f"{settings.web_url.rstrip('/')}/login?sso_error={quote(message)}", status_code=302)
