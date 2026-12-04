"""Authentication and user account management service."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLoginRequest, UserPublic, UserRegisterRequest

LOCAL_WORKSPACE_EMAIL = "local@workspace.dev"


class AuthService:
    """Handles user registration, password verification, JWT issuance, and lookup."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def register_user(self, db: Session, payload: UserRegisterRequest) -> TokenResponse:
        """Register a new user with bcrypt-hashed password and return a JWT token."""
        existing = db.scalar(select(User).where(User.email == payload.email))
        if existing is not None:
            raise ConflictError(f"An account with email '{payload.email}' already exists.")

        user = User(
            email=payload.email,
            full_name=payload.full_name.strip() if payload.full_name else None,
            password_hash=hash_password(payload.password),
            is_active=True,
        )
        try:
            db.add(user)
            db.commit()
            db.refresh(user)
        except IntegrityError as exc:
            db.rollback()
            raise ConflictError(
                f"An account with email '{payload.email}' already exists."
            ) from exc
        except Exception:
            db.rollback()
            raise

        return self._issue_token_response(user)

    def login_user(self, db: Session, payload: UserLoginRequest) -> TokenResponse:
        """Authenticate user credentials and issue a JWT bearer token."""
        user = db.scalar(select(User).where(User.email == payload.email))
        if user is None or not verify_password(payload.password, user.password_hash):
            raise AuthenticationError("Invalid email or password.")
        if not user.is_active:
            raise AuthenticationError("User account is inactive.")
        return self._issue_token_response(user)

    def resolve_user_from_token(self, db: Session, token: str) -> User:
        """Validate JWT bearer token and load the active User record."""
        claims = decode_access_token(token, self._settings)
        try:
            user_id = UUID(str(claims["sub"]))
        except ValueError as exc:
            raise AuthenticationError("Invalid user identifier in token.") from exc

        user = db.get(User, user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("Authenticated user no longer exists or is inactive.")
        return user

    def get_or_create_local_workspace_user(self, db: Session) -> User:
        """Return default local workspace user when AUTH_REQUIRED is disabled."""
        user = db.scalar(select(User).where(User.email == LOCAL_WORKSPACE_EMAIL))
        if user is not None:
            return user

        # Local workspace placeholder user uses a non-loginable random password hash.
        user = User(
            email=LOCAL_WORKSPACE_EMAIL,
            full_name="Local Developer Workspace",
            password_hash=hash_password("local-workspace-non-login-disabled-secret"),
            is_active=True,
        )
        try:
            db.add(user)
            db.commit()
            db.refresh(user)
        except IntegrityError:
            db.rollback()
            existing = db.scalar(select(User).where(User.email == LOCAL_WORKSPACE_EMAIL))
            if existing is not None:
                return existing
            raise
        return user

    def _issue_token_response(self, user: User) -> TokenResponse:
        token = create_access_token(
            user_id=user.id,
            email=user.email,
            settings=self._settings,
        )
        return TokenResponse(
            access_token=token,
            expires_in_minutes=self._settings.jwt_expire_minutes,
            user=UserPublic(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                is_active=user.is_active,
                created_at=user.created_at,
            ),
        )
