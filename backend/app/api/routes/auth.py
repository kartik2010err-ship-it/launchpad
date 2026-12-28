from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.core import rate_limit
from app.core.security import create_token, hash_password, verify_password
from app.db.session import get_db
from app.models.enums import Role
from app.models.project import User, utcnow
from app.services import account_service, password_reset, workspace_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _normalize_email(value: str) -> str:
    return value.strip().lower()


def _user_by_email(db: Session, email: str) -> User | None:
    # Compared case-insensitively so accounts created before emails were
    # normalized still match however the student types their address.
    return db.scalars(select(User).where(func.lower(User.email) == email)).first()


MINIMUM_AGE = 13
UNDER_AGE = (
    "Sorry, you need to be 13 or older to create a Research Coach account. "
    "Ask a parent, guardian or teacher about other ways to get help with your project."
)


def is_old_enough(birth_year: int, birth_month: int, today: date | None = None) -> bool:
    """13 or older, given only a month and year: someone born this month 13
    years ago counts, so nobody old enough is ever refused."""

    today = today or date.today()
    return (birth_year, birth_month) <= (today.year - MINIMUM_AGE, today.month)


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)
    role: Role = Role.STUDENT
    grade_level: int | None = Field(default=None, ge=1, le=12)
    # A neutral age screen: asked of everyone, used once, never stored.
    birth_month: int = Field(ge=1, le=12)
    birth_year: int = Field(ge=1900)


    normalize_email = field_validator("email")(_normalize_email)

    @field_validator("name")
    @classmethod
    def _name_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Enter your name.")
        return value.strip()


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=256)

    normalize_email = field_validator("email")(_normalize_email)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: int
    name: str
    role: Role


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    bucket = f"register:{rate_limit.client_ip(request)}"
    rate_limit.check(db, bucket)
    rate_limit.record(db, bucket)
    if payload.birth_year > date.today().year:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Check the birth year.")
    if not is_old_enough(payload.birth_year, payload.birth_month):
        raise HTTPException(status.HTTP_403_FORBIDDEN, UNDER_AGE)
    if _user_by_email(db, payload.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account already uses that email.")
    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        grade_level=payload.grade_level,
        age_confirmed_at=utcnow(),
    )
    db.add(user)
    db.flush()
    # Give every new account somewhere to work before they join anything.
    workspace_service.ensure_personal_workspace(db, user)
    db.commit()
    db.refresh(user)
    return TokenOut(access_token=create_token(user.id), user_id=user.id, name=user.name, role=Role(user.role))


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    # Only failures are counted: per address, so one machine cannot spray many
    # accounts, and per account, so many machines cannot grind one password.
    buckets = (f"login-ip:{rate_limit.client_ip(request)}", f"login-email:{payload.email}")
    rate_limit.check(db, *buckets)
    user = _user_by_email(db, payload.email)
    if not user or not verify_password(payload.password, user.hashed_password):
        rate_limit.record(db, *buckets)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    return TokenOut(access_token=create_token(user.id), user_id=user.id, name=user.name, role=Role(user.role))


@router.get("/me")
def me(user: User = Depends(current_user)) -> dict:
    return {"id": user.id, "name": user.name, "email": user.email, "role": user.role, "school": user.school}


# --------------------------------------------------------------------------- #
# Forgot password
# --------------------------------------------------------------------------- #

RESET_SENT = (
    "If an account uses that email, we've sent a link to reset the password. "
    "It expires in an hour. Check your spam folder if it doesn't arrive."
)


class ForgotPasswordIn(BaseModel):
    email: EmailStr

    normalize_email = field_validator("email")(_normalize_email)


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=8, max_length=256)


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordIn, request: Request, db: Session = Depends(get_db)) -> dict:
    """Email a reset link. Answers identically whether or not the account
    exists, so the form cannot be used to find out who has signed up."""

    buckets = (f"forgot-ip:{rate_limit.client_ip(request)}", f"forgot-email:{payload.email}")
    rate_limit.check(db, *buckets)
    rate_limit.record(db, *buckets)
    user = _user_by_email(db, payload.email)
    if user is not None:
        password_reset.request_reset(db, user)
    return {"detail": RESET_SENT}


@router.post("/reset-password", response_model=TokenOut)
def reset_password(payload: ResetPasswordIn, request: Request, db: Session = Depends(get_db)) -> TokenOut:
    """Set a new password from an emailed link, then sign in with it."""

    bucket = f"reset-ip:{rate_limit.client_ip(request)}"
    rate_limit.check(db, bucket)
    try:
        user = password_reset.complete_reset(db, payload.token, payload.password)
    except password_reset.InvalidResetToken:
        rate_limit.record(db, bucket)
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "This reset link is invalid, already used, or expired. Request a new one.",
        ) from None
    return TokenOut(access_token=create_token(user.id), user_id=user.id, name=user.name, role=Role(user.role))


# --------------------------------------------------------------------------- #
# Your data: export and deletion
# --------------------------------------------------------------------------- #


class DeleteAccountIn(BaseModel):
    password: str = Field(max_length=256)
    confirm: str


@router.get("/me/export")
def export_my_data(user: User = Depends(current_user), db: Session = Depends(get_db)) -> JSONResponse:
    """Everything stored about the signed-in account, as a downloadable file."""

    return JSONResponse(
        account_service.export_account(db, user),
        headers={"Content-Disposition": 'attachment; filename="research-coach-my-data.json"'},
    )


@router.post("/delete-account", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(
    payload: DeleteAccountIn,
    request: Request,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Permanently delete the signed-in account and its data.

    Asks for the password again, so a borrowed signed-in laptop can't do it,
    and for the word DELETE, so it can't happen by accident.
    """

    bucket = f"login-email:{user.email.lower()}"
    rate_limit.check(db, bucket)
    if not verify_password(payload.password, user.hashed_password):
        rate_limit.record(db, bucket)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "That password is not correct.")
    if payload.confirm.strip() != "DELETE":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Type DELETE to confirm.")
    try:
        account_service.delete_account(db, user)
    except account_service.AccountDeletionBlocked as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, " ".join(exc.reasons)) from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)
