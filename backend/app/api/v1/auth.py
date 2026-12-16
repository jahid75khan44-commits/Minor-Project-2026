import hashlib
import logging
import secrets
import threading
import time
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.base import SessionLocal, get_db
from app.db.models import PasswordResetToken, User
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    PasswordResetComplete,
    PasswordResetRequest,
    SignupRequest,
    UserProfile,
)
from app.services.email_service import EmailDeliveryError, email_service


router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)
_RESET_LIMIT_WINDOW_SECONDS = 15 * 60
_RESET_LIMIT_MAX_REQUESTS = 5
_reset_rate_lock = threading.Lock()
_reset_rate_limits: dict[str, tuple[float, int]] = {}


def _profile(user: User) -> UserProfile:
    return UserProfile(id=user.id, name=user.username, email=user.email or "")


def _check_reset_rate_limit(request: Request) -> None:
    client_host = request.client.host if request.client else "unknown"
    requester_key = hashlib.sha256(client_host.encode("utf-8")).hexdigest()
    now = time.monotonic()
    with _reset_rate_lock:
        for key, (window_start, _) in list(_reset_rate_limits.items()):
            if now - window_start >= _RESET_LIMIT_WINDOW_SECONDS:
                del _reset_rate_limits[key]
        if requester_key not in _reset_rate_limits and len(_reset_rate_limits) >= 10_000:
            oldest_key = min(_reset_rate_limits, key=lambda key: _reset_rate_limits[key][0])
            del _reset_rate_limits[oldest_key]
        window_start, count = _reset_rate_limits.get(requester_key, (now, 0))
        if count >= _RESET_LIMIT_MAX_REQUESTS:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many password reset requests. Please try again later.",
            )
        _reset_rate_limits[requester_key] = (window_start, count + 1)


def _deliver_password_reset_email(email: str, raw_token: str, token_hash: str) -> None:
    try:
        email_service.send_password_reset_email(email, raw_token)
    except EmailDeliveryError:
        with SessionLocal() as db:
            db.execute(
                delete(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
            )
            db.commit()
        logger.warning("Password reset email delivery failed.")


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(req: SignupRequest, db: Session = Depends(get_db)):
    email = str(req.email).lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = User(
        id=f"user_{__import__('uuid').uuid4().hex[:20]}",
        username=req.name.strip(),
        email=email,
        password_hash=hash_password(req.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return AuthResponse(access_token=create_access_token(user.id), user=_profile(user))


@router.post("/login", response_model=AuthResponse)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == str(req.email).lower()))
    if not user or not user.password_hash or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")
    return AuthResponse(access_token=create_access_token(user.id), user=_profile(user))


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
def request_password_reset(
    req: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    _check_reset_rate_limit(request)
    if not email_service.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email delivery is not configured.",
        )

    email = str(req.email).lower()
    user = db.scalar(select(User).where(User.email == email))
    if user and user.password_hash:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)
        db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
        db.add(
            PasswordResetToken(
                token_hash=token_hash,
                user_id=user.id,
                expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
                created_at=now,
            )
        )
        db.commit()
        background_tasks.add_task(
            _deliver_password_reset_email, email, raw_token, token_hash
        )

    return {
        "message": "If an account exists for that email, password reset instructions will be sent."
    }


@router.post("/password-reset/complete")
def complete_password_reset(req: PasswordResetComplete, db: Session = Depends(get_db)):
    token_hash = hashlib.sha256(req.token.encode("utf-8")).hexdigest()
    reset_token = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == token_hash)
        .with_for_update()
    )
    now = datetime.now(timezone.utc)
    expires_at = reset_token.expires_at if reset_token else None
    if expires_at and expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if not reset_token or not expires_at or expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset link is invalid or has expired.",
        )

    user = db.get(User, reset_token.user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset link is invalid or has expired.",
        )
    user.password_hash = hash_password(req.password)
    user.updated_at = now
    db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))
    db.commit()
    return {"message": "Password reset successfully. You can now sign in."}


@router.post("/logout")
def logout(user: User = Depends(get_current_user)):
    return {"status": "logged_out", "user_id": user.id}


@router.get("/me", response_model=UserProfile)
def me(user: User = Depends(get_current_user)):
    return _profile(user)
