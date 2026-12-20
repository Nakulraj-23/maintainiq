"""Login and role checks.

Passwords are stored as bcrypt hashes. Login returns a signed JWT (HS256)
that the browser sends as "Authorization: Bearer <token>". Each route states
which roles may call it; the check runs on the server, so hiding a button in
the UI is never the only protection.
"""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import AuditEvent, User

router = APIRouter(prefix="/api/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


class LoginIn(BaseModel):
    username: str
    password: str


class LoginOut(BaseModel):
    token: str
    username: str
    full_name: str
    role: str


def make_token(user: User) -> str:
    s = get_settings()
    exp = datetime.now(UTC) + timedelta(minutes=s.jwt_minutes)
    return jwt.encode({"sub": user.username, "role": user.role, "exp": exp}, s.jwt_secret, algorithm="HS256")


@router.post("/login", response_model=LoginOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> LoginOut:
    user = db.scalar(select(User).where(User.username == body.username))
    ok = user is not None and bcrypt.checkpw(body.password.encode(), user.password_hash.encode())
    if not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password")
    db.add(AuditEvent(actor=user.username, action="user.login", entity="user", entity_id=user.id, details={}))
    db.commit()
    return LoginOut(token=make_token(user), username=user.username, full_name=user.full_name, role=user.role)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    try:
        claims = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired or invalid") from exc
    user = db.scalar(select(User).where(User.username == claims.get("sub")))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unknown user")
    return user


def require(*roles: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles and user.role != "admin":
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Needs role: {' or '.join(roles)}")
        return user
    return dep


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return {"username": user.username, "full_name": user.full_name, "role": user.role}
