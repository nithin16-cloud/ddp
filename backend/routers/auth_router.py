from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from database import get_db
from models import User, UserRole, UserActivity
from schemas import UserSignup, UserLogin, Token, UserOut
from auth import hash_password, verify_password, create_access_token
from dependencies import get_current_user
from config import settings

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _extract_client_info(request: Request):
    ip = request.client.host if request.client else None
    ua = request.headers.get("user-agent", "")[:255] if request.headers else None
    return ip, ua


@router.post("/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
def signup(payload: UserSignup, request: Request, db: Session = Depends(get_db)):
    ip, ua = _extract_client_info(request)
    clean_email = payload.email.strip().lower()

    # Disallow public registration as administrator or technician (Patient/User sign-up only)
    if payload.role in (UserRole.admin, UserRole.technician):
        fail_act = UserActivity(
            user_email=clean_email,
            role=payload.role.value,
            event_type="Failed login",
            ip_address=ip,
            user_agent=ua
        )
        db.add(fail_act)
        db.commit()
        detail_msg = (
            "Administrator accounts cannot be registered via public sign-up."
            if payload.role == UserRole.admin
            else "Technician accounts cannot be registered via public sign-up."
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail_msg
        )

    # Check for existing user case-insensitively
    existing = db.query(User).filter(func.lower(User.email) == clean_email).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists")

    # Guard against concurrent multi-taps creating redundant accounts
    try:
        user = User(
            name=payload.name.strip(),
            email=clean_email,
            hashed_password=hash_password(payload.password),
            role=payload.role,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        user = db.query(User).filter(func.lower(User.email) == clean_email).first()
        if not user:
            raise HTTPException(status_code=400, detail="Unable to create account. Please try again.")

    # Record sign-up activity row
    activity = UserActivity(
        user_email=clean_email,
        role=user.role.value if hasattr(user.role, 'value') else str(user.role),
        event_type="Signed up",
        ip_address=ip,
        user_agent=ua,
        created_at=datetime.now(timezone.utc)
    )
    db.add(activity)
    db.commit()

    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=Token)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    ip, ua = _extract_client_info(request)
    clean_email = payload.email.strip().lower()

    user = db.query(User).filter(func.lower(User.email) == clean_email).first()

    if not user:
        inferred_role = (
            "admin"
            if clean_email == settings.ADMIN_EMAIL.lower()
            else ("technician" if clean_email == settings.TECH_EMAIL.lower() else "patient")
        )
        fail_act = UserActivity(
            user_email=clean_email,
            role=inferred_role,
            event_type="Failed login",
            ip_address=ip,
            user_agent=ua,
            created_at=datetime.now(timezone.utc)
        )
        db.add(fail_act)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    # Verify password
    if not verify_password(payload.password, user.hashed_password):
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        fail_act = UserActivity(
            user_email=clean_email,
            role=role_val,
            event_type="Failed login",
            ip_address=ip,
            user_agent=ua,
            created_at=datetime.now(timezone.utc)
        )
        db.add(fail_act)
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    # Record successful login event with exact UTC timestamp
    role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
    login_act = UserActivity(
        user_email=clean_email,
        role=role_val,
        event_type="Logged in",
        ip_address=ip,
        user_agent=ua,
        created_at=datetime.now(timezone.utc)
    )
    db.add(login_act)
    db.commit()

    token = create_access_token({"sub": str(user.id), "role": user.role.value})
    return Token(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user
