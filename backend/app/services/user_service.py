from datetime import datetime, timedelta, timezone
from typing import Optional, Union
import uuid
import secrets
from fastapi import HTTPException, Depends, status
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.sqlalchemy.user import User
from app.schemas.user_schemas import UserCreate, UserResponse, LoginRequest
from app.config import JWT_SECRET_KEY, JWT_ALGORITHM, ACCESS_TOKEN_EXPIRE_MINUTES, GOOGLE_CLIENT_ID
from app.db import get_db

from google.oauth2 import id_token
from google.auth.transport import requests as google_requests


# Secure password hashing context (Argon2 primary, pbkdf2 fallback)
pwd_context = CryptContext(
    schemes=["argon2", "pbkdf2_sha256"],
    deprecated="auto"
)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class UserServices:
    SECRET_KEY = JWT_SECRET_KEY
    ALGORITHM = JWT_ALGORITHM
    ACCESS_TOKEN_EXPIRE_MINUTES = ACCESS_TOKEN_EXPIRE_MINUTES

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a plaintext password securely."""
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verify a plaintext password against a stored hash."""
        return pwd_context.verify(plain_password, hashed_password)

    @staticmethod
    def get_user_by_email(db: Session, email: str) -> Optional[User]:
        """Look up a user by email address."""
        return db.query(User).filter(User.email == email).first()

    @staticmethod
    def get_user_by_uuid(db: Session, user_uuid: Union[uuid.UUID, str]) -> Optional[User]:
        """Look up a user by UUID."""
        if isinstance(user_uuid, str):
            try:
                user_uuid = uuid.UUID(user_uuid)
            except ValueError:
                return None
        return db.query(User).filter(User.uuid == user_uuid).first()

    @staticmethod
    def register_user(db: Session, user_data: UserCreate) -> User:
        """Register a new user with duplicate email protection and secure password hashing.

        Performs an initial lookup for a friendly error and catches concurrent database
        uniqueness conflicts with guaranteed rollback, returning HTTP 409 Conflict.
        """
        existing_user = UserServices.get_user_by_email(db, user_data.email)
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already registered"
            )

        hashed = UserServices.hash_password(user_data.password)

        # NOTE: Populate the legacy 'salt' column strictly for schema backwards compatibility.
        # The 'users.salt' column has a NOT NULL constraint in the existing PostgreSQL schema.
        # Argon2 embeds its own cryptographically secure random salt within 'hashed_password';
        # this separate token satisfies the DB constraint and is NOT used in password verification.
        salt_token = secrets.token_hex(16)

        user_obj = User(
            email=user_data.email,
            hashed_password=hashed,
            salt=salt_token,
            first_name=user_data.first_name,
            last_name=user_data.last_name,
            is_active=True,
            email_verified=False
        )

        db.add(user_obj)
        try:
            db.commit()
            db.refresh(user_obj)
        except IntegrityError as exc:
            db.rollback()
            exc_str = str(exc).lower()
            orig_str = str(getattr(exc, "orig", "")).lower()
            if "email" in exc_str or "email" in orig_str or "users_email_key" in exc_str or "users_email_key" in orig_str:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already registered"
                ) from exc
            # Re-raise unrelated integrity errors (e.g. check constraints, foreign keys)
            raise exc

        return user_obj

    @staticmethod
    def authenticate_user(db: Session, email: str, password: str) -> Optional[User]:
        """Authenticate user credentials against stored hash.

        Returns the User instance only if the password matches AND the account is active.
        Returns None for invalid credentials or inactive accounts to prevent account-status enumeration.
        """
        user = UserServices.get_user_by_email(db, email)
        if not user:
            return None
        if not UserServices.verify_password(password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        return user

    @staticmethod
    def verify_google_id_token(id_token_str: str) -> dict:
        """Verify Google ID token cryptographically using Google official library."""
        try:
            idinfo = id_token.verify_oauth2_token(
                id_token_str,
                google_requests.Request(),
                GOOGLE_CLIENT_ID
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Google credentials or token expired",
                headers={"WWW-Authenticate": "Bearer"}
            ) from e

        # Validate issuer
        if idinfo.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token issuer"
            )

        # Validate audience
        if idinfo.get("aud") != GOOGLE_CLIENT_ID:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token audience mismatch"
            )

        # Require verified email
        if not idinfo.get("email_verified", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google email must be verified"
            )

        return idinfo

    @staticmethod
    def authenticate_or_register_google(db: Session, id_token_str: str) -> User:
        """Authenticate existing Google user or safely register/link account."""
        idinfo = UserServices.verify_google_id_token(id_token_str)
        google_sub = idinfo.get("sub")
        email = (idinfo.get("email") or "").lower().strip()
        first_name = idinfo.get("given_name")
        last_name = idinfo.get("family_name")

        if not google_sub or not email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incomplete Google user profile"
            )

        # 1. Search by Google Subject
        user = db.query(User).filter(User.google_sub == google_sub).first()
        if user:
            if not user.is_active:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user account")
            return user

        # 2. Search by verified email
        user = db.query(User).filter(User.email == email).first()
        if user:
            if not user.is_active:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user account")
            # Link Google Subject if not yet linked
            if not user.google_sub:
                user.google_sub = google_sub
                user.email_verified = True
                try:
                    db.commit()
                    db.refresh(user)
                except IntegrityError:
                    db.rollback()
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Google identity already linked to another account"
                    )
            elif user.google_sub != google_sub:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Email already associated with a different Google account"
                )
            return user

        # 3. Create new user account for Google user
        unusable_password = "!google_oauth_" + secrets.token_hex(32)
        salt_token = secrets.token_hex(16)
        new_user = User(
            email=email,
            google_sub=google_sub,
            first_name=first_name,
            last_name=last_name,
            hashed_password=unusable_password,
            salt=salt_token,
            is_active=True,
            email_verified=True
        )
        db.add(new_user)
        try:
            db.commit()
            db.refresh(new_user)
        except IntegrityError:
            db.rollback()
            existing = db.query(User).filter((User.google_sub == google_sub) | (User.email == email)).first()
            if existing:
                return existing
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Conflict during Google user registration"
            )

        return new_user

    @staticmethod
    def create_access_token(
        subject: Union[str, uuid.UUID],
        expires_delta: Optional[timedelta] = None
    ) -> str:
        """Generate a signed JWT access token."""
        if expires_delta:
            expire = datetime.now(timezone.utc) + expires_delta
        else:
            expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

        to_encode = {
            "sub": str(subject),
            "exp": expire,
            "iat": datetime.now(timezone.utc)
        }
        encoded_jwt = jwt.encode(to_encode, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
        return encoded_jwt

    @staticmethod
    def get_current_user(
        token: str = Depends(oauth2_scheme),
        db: Session = Depends(get_db)
    ) -> User:
        """FastAPI dependency to extract and validate the authenticated user from the JWT.

        Never trusts user IDs provided by clients or LLMs; validates the cryptographic
        token signature, expiration, and database existence.
        """
        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

        try:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
            user_id_str: Optional[str] = payload.get("sub")
            if user_id_str is None:
                raise credentials_exception
        except JWTError:
            raise credentials_exception

        user = UserServices.get_user_by_uuid(db, user_id_str)
        if user is None:
            raise credentials_exception

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive user"
            )

        return user
