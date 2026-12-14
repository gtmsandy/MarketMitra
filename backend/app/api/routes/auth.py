"""Public registration and login routes for opaque cookie sessions."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse

from app.api.dependencies import IdentitySession
from app.core.config import (
    get_application_environment,
    get_auth_rate_limit,
    get_cors_origins,
)
from app.identity.access import AdminIdentity, CurrentIdentity, SESSION_COOKIE_NAME
from app.identity.service import (
    RegistrationUnavailable,
    SessionGrant,
    authenticate_identity,
    csrf_matches,
    logout_all_sessions,
    logout_session,
    register_identity,
    resolve_session,
    update_profile,
)
from app.identity.security import derive_csrf_token
from app.models.identity import (
    AuthSessionResponse,
    ErrorResponse,
    IdentityUserResponse,
    LoginRequest,
    RegisterRequest,
    UpdateProfileRequest,
)
from app.security import auth_rate_limiter

router = APIRouter(prefix="/auth", tags=["auth"])
_COOKIE_MAX_AGE_SECONDS = 12 * 60 * 60
_CSRF_COOKIE_NAME = "marketmitra_csrf"


def _user_response(grant: SessionGrant) -> IdentityUserResponse:
    return IdentityUserResponse(
        id=grant.user.id,
        email=grant.user.email,
        display_name=grant.user.display_name,
        role=grant.user.role,
        created_at=grant.user.created_at,
    )


def _response(grant: SessionGrant, csrf_token: str | None = None) -> AuthSessionResponse:
    return AuthSessionResponse(
        user=_user_response(grant),
        csrf_token=csrf_token if csrf_token is not None else grant.csrf_token,
        expires_at=grant.session.absolute_expires_at,
    )


def _set_session_cookie(response: Response, grant: SessionGrant) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=grant.session_token,
        max_age=_COOKIE_MAX_AGE_SECONDS,
        httponly=True,
        secure=get_application_environment() == "production",
        samesite="lax",
        path="/api/v1",
    )


def _set_csrf_cookie(response: Response, csrf_token: str) -> None:
    response.set_cookie(
        key=_CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=_COOKIE_MAX_AGE_SECONDS,
        httponly=False,
        secure=get_application_environment() == "production",
        samesite="lax",
        path="/api/v1",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=get_application_environment() == "production",
        samesite="lax",
        path="/api/v1",
    )
    response.delete_cookie(
        key=_CSRF_COOKIE_NAME,
        secure=get_application_environment() == "production",
        samesite="lax",
        path="/api/v1",
    )


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    payload = ErrorResponse(error={"code": code, "message": message})
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def _rate_limit(request: Request) -> JSONResponse | None:
    limit, window, max_clients = get_auth_rate_limit()
    client = request.client.host if request.client else "unknown"
    key = f"{client}:{request.url.path}"
    retry_after = auth_rate_limiter.check(key, limit, window, max_clients)
    if retry_after is None:
        return None
    response = _error(
        status.HTTP_429_TOO_MANY_REQUESTS,
        "RATE_LIMITED",
        "Too many authentication attempts",
    )
    response.headers["Retry-After"] = str(retry_after)
    return response


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": ErrorResponse}},
)
def register(
    request: Request,
    payload: RegisterRequest,
    response: Response,
    session: IdentitySession,
) -> AuthSessionResponse | JSONResponse:
    limited = _rate_limit(request)
    if limited is not None:
        return limited
    try:
        grant = register_identity(
            session,
            email=payload.email,
            display_name=payload.display_name,
            password=payload.password,
        )
        session.commit()
    except RegistrationUnavailable:
        session.rollback()
        return _error(
            status.HTTP_409_CONFLICT,
            "REGISTRATION_UNAVAILABLE",
            "Registration could not be completed",
        )

    _set_session_cookie(response, grant)
    _set_csrf_cookie(response, grant.csrf_token)
    return _response(grant)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    responses={401: {"model": ErrorResponse}},
)
def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    session: IdentitySession,
) -> AuthSessionResponse | JSONResponse:
    limited = _rate_limit(request)
    if limited is not None:
        return limited
    grant = authenticate_identity(
        session, email=payload.email, password=payload.password
    )
    session.commit()
    if grant is None:
        return _error(
            status.HTTP_401_UNAUTHORIZED,
            "AUTHENTICATION_FAILED",
            "Email or password is incorrect",
        )

    _set_session_cookie(response, grant)
    _set_csrf_cookie(response, grant.csrf_token)
    return _response(grant)


@router.get(
    "/session",
    response_model=AuthSessionResponse,
    responses={401: {"model": ErrorResponse}},
)
def current_session(
    request: Request, response: Response, session: IdentitySession
) -> AuthSessionResponse | JSONResponse:
    grant = resolve_session(
        session,
        request.cookies.get(SESSION_COOKIE_NAME),
        rotate_csrf=False,
    )
    if grant is None:
        session.commit()
        return _error(
            status.HTTP_401_UNAUTHORIZED,
            "AUTHENTICATION_REQUIRED",
            "Authentication is required",
        )
    # Bootstrap is intentionally non-rotating. The CSRF cookie is shared by
    # tabs, so each tab can receive the same server-validated token without
    # revoking a sibling tab's session.
    session.commit()
    csrf_token = derive_csrf_token(grant.session_token)
    _set_csrf_cookie(response, csrf_token)
    response.headers["Cache-Control"] = "no-store"
    return _response(grant, csrf_token)


def _authenticated_mutation(
    request: Request, session: IdentitySession
) -> SessionGrant | JSONResponse:
    grant = resolve_session(
        session,
        request.cookies.get(SESSION_COOKIE_NAME),
        rotate_csrf=False,
    )
    if grant is None:
        session.commit()
        return _error(
            status.HTTP_401_UNAUTHORIZED,
            "AUTHENTICATION_REQUIRED",
            "Authentication is required",
        )

    origin = request.headers.get("origin")
    csrf_token = request.headers.get("x-csrf-token")
    if origin not in get_cors_origins() or not csrf_matches(
        grant.session, csrf_token, grant.session_token
    ):
        session.rollback()
        return _error(
            status.HTTP_403_FORBIDDEN,
            "CSRF_VALIDATION_FAILED",
            "Request could not be verified",
        )
    return grant


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def logout(request: Request, session: IdentitySession) -> Response:
    grant = _authenticated_mutation(request, session)
    if isinstance(grant, JSONResponse):
        return grant
    logout_session(session, grant)
    session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_session_cookie(response)
    return response


@router.post(
    "/logout-all",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def logout_all(request: Request, session: IdentitySession) -> Response:
    grant = _authenticated_mutation(request, session)
    if isinstance(grant, JSONResponse):
        return grant
    logout_all_sessions(session, grant)
    session.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_session_cookie(response)
    return response


@router.get("/profile", response_model=IdentityUserResponse)
def profile(identity: CurrentIdentity) -> IdentityUserResponse:
    return _user_response(identity)


@router.patch(
    "/profile",
    response_model=IdentityUserResponse,
    responses={401: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
def update_own_profile(
    request: Request,
    payload: UpdateProfileRequest,
    session: IdentitySession,
) -> IdentityUserResponse | JSONResponse:
    grant = _authenticated_mutation(request, session)
    if isinstance(grant, JSONResponse):
        return grant
    update_profile(session, grant, payload.display_name)
    session.commit()
    return _user_response(grant)


@router.get("/admin", response_model=IdentityUserResponse)
def admin_identity(identity: AdminIdentity) -> IdentityUserResponse:
    return _user_response(identity)
