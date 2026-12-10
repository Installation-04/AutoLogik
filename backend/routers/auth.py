from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend import config
from backend.database import get_db
from backend.deps import current_user, login_limiter
from backend.models import User
from backend.schemas import Credentials, TokenResponse, UserResponse
from backend.security import create_token, hash_password, verify_password

router = APIRouter()


@router.get("/status")
def status(db: Session = Depends(get_db)):
    return {"auth_enabled": config.AUTH_ENABLED, "setup_required": config.AUTH_ENABLED and db.query(User).count() == 0}


@router.post("/setup", response_model=TokenResponse, status_code=201)
def setup(creds: Credentials, db: Session = Depends(get_db)):
    """Create the first (admin) account. Only possible while no user exists."""
    if db.query(User).count() > 0:
        raise HTTPException(409, "Setup already completed")
    user = User(username=creds.username, password_hash=hash_password(creds.password))
    db.add(user)
    db.commit()
    return TokenResponse(access_token=create_token(user.id), username=user.username)


@router.post("/login", response_model=TokenResponse)
def login(creds: Credentials, request: Request, db: Session = Depends(get_db)):
    login_limiter.check(request, creds.username)
    user = db.query(User).filter(User.username == creds.username).first()
    if not user or not verify_password(creds.password, user.password_hash):
        login_limiter.fail(request, creds.username)
        raise HTTPException(401, "Invalid username or password")
    return TokenResponse(access_token=create_token(user.id), username=user.username)


@router.get("/me", response_model=UserResponse)
def me(user: User | None = Depends(current_user)):
    if user is None:
        raise HTTPException(404, "Authentication is disabled")
    return user


@router.get("/users", response_model=list[UserResponse])
def list_users(_: User | None = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(User).order_by(User.created_at).all()


@router.post("/users", response_model=UserResponse, status_code=201)
def create_user(creds: Credentials, _: User | None = Depends(current_user), db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == creds.username).first():
        raise HTTPException(409, "Username already taken")
    user = User(username=creds.username, password_hash=hash_password(creds.password))
    db.add(user)
    db.commit()
    return user
