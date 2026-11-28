from urllib.parse import parse_qs
import json
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Request, status
from sqlalchemy.orm import Session
from datetime import timedelta

from app.schemas.user_schemas import UserCreate, UserResponse, LoginRequest, TokenResponse, GoogleAuthRequest
from app.services.user_service import UserServices
from app.models.sqlalchemy.user import User
from app.db import get_db

auth_router = APIRouter(tags=["Authentication"])
# Alias for backwards compatibility if router was imported as `router`
router = auth_router


@auth_router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register a new user account with duplicate email validation and password hashing."""
    user = UserServices.register_user(db, user_data)
    return user


@auth_router.post("/token", response_model=TokenResponse)
async def login_for_access_token(
    request: Request,
    db: Session = Depends(get_db)
):
    """OAuth2 compatible token login supporting form-urlencoded and JSON without external multipart dependency."""
    content_type = request.headers.get("content-type", "")
    username: Optional[str] = None
    password: Optional[str] = None

    if "application/json" in content_type:
        try:
            json_body = await request.json()
            username = json_body.get("username") or json_body.get("email")
            password = json_body.get("password")
        except Exception:
            pass
    else:
        raw_body = await request.body()
        decoded_body = raw_body.decode("utf-8")
        try:
            parsed = parse_qs(decoded_body)
            username = parsed.get("username", [None])[0]
            password = parsed.get("password", [None])[0]
        except Exception:
            pass

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username and password are required"
        )

    user = UserServices.authenticate_user(db, username, password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = UserServices.create_access_token(user.uuid)
    return {"access_token": access_token, "token_type": "bearer", "user": user}


@auth_router.post("/login", response_model=TokenResponse)
def login_json(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    """JSON body login alternative for API and frontend clients."""
    user = UserServices.authenticate_user(db, login_data.email, login_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = UserServices.create_access_token(user.uuid)
    return {"access_token": access_token, "token_type": "bearer", "user": user}


@auth_router.post("/auth/google", response_model=TokenResponse)
@auth_router.post("/google", response_model=TokenResponse)
def google_login(
    payload: GoogleAuthRequest,
    db: Session = Depends(get_db)
):
    """Authenticate with Google ID Token credential, issuing application JWT."""
    user = UserServices.authenticate_or_register_google(db, payload.credential)
    access_token = UserServices.create_access_token(user.uuid)
    return {"access_token": access_token, "token_type": "bearer", "user": user}


@auth_router.get("/me", response_model=UserResponse)
def get_authenticated_user(current_user: User = Depends(UserServices.get_current_user)):
    """Fetch profile of currently authenticated user."""
    return current_user


@auth_router.get("/protected")
def protected_route(current_user: User = Depends(UserServices.get_current_user)):
    """Protected endpoint verifying active authorization."""
    return {
        "message": "This is a protected route",
        "email": current_user.email,
        "uuid": str(current_user.uuid)
    }
