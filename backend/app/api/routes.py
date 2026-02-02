from datetime import datetime, timedelta, timezone
import secrets
from typing import Optional
import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Header, UploadFile, File
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.email_utils import send_verification_email
from app.core.security import create_access_token, decode_token, hash_password, verify_password
from app.db.database import get_db
from app.models.auth import LoginPayload, RegisterOut, RegisterPayload, ResendCodePayload, TokenOut, VerifyEmailPayload
from app.models.models import EmailVerification, Notification, Report, User
from app.models.notification import NotificationCreate
from app.models.report import ReportCreate

api_router = APIRouter()
UPLOAD_DIR = Path("uploads")

def _register_response(message: str, code: str | None) -> RegisterOut:
    if settings.ENV.lower() != "prod":
        return RegisterOut(message=message, debug_code=code)
    return RegisterOut(message=message)

def _get_current_user(db: Session, authorization: str | None) -> User:
    if not authorization:
        raise HTTPException(status_code=401, detail="Not authenticated")
    parts = authorization.split(" ")
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    token = parts[1]
    try:
        user_id = decode_token(token)
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    return user


def _require_admin(db: Session, authorization: str | None) -> User:
    user = _get_current_user(db, authorization)
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Not authorized")
    return user


def _report_to_dict(report: Report, user: User | None) -> dict:
    return {
        "id": str(report.id),
        "user_id": str(report.user_id) if report.user_id else None,
        "title": report.title,
        "description": report.description,
        "pollution_type": report.pollution_type,
        "location_text": report.location_text,
        "lat": report.lat,
        "lng": report.lng,
        "photo_url": report.photo_url,
        "is_critical": report.is_critical,
        "status": report.status,
        "created_at": report.created_at.isoformat() if report.created_at else None,
        "user_phone": user.phone if user else None,
        "user_email": user.email if user else None,
        "user_full_name": user.full_name if user else None,
    }

@api_router.post("/auth/register", response_model=RegisterOut)
def register(payload: RegisterPayload, db: Session = Depends(get_db)):
    email = payload.email.lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        language=payload.language,
        is_admin=False,
        is_verified=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    code = f"{secrets.randbelow(999999):06d}"
    now = datetime.now(timezone.utc)
    verification = EmailVerification(
        user_id=user.id,
        code=code,
        expires_at=now + timedelta(minutes=settings.VERIFICATION_CODE_EXPIRE_MINUTES),
    )
    db.add(verification)
    db.commit()

    try:
        send_verification_email(user.email, code)
    except RuntimeError as exc:
        if settings.ENV.lower() == "prod":
            raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _register_response("verification_sent", code)


@api_router.post("/auth/verify", response_model=TokenOut)
def verify_email(payload: VerifyEmailPayload, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    verification = (
        db.query(EmailVerification)
        .filter(EmailVerification.user_id == user.id)
        .order_by(EmailVerification.created_at.desc())
        .first()
    )
    if not verification:
        raise HTTPException(status_code=400, detail="No verification code found")
    if verification.code != payload.code:
        raise HTTPException(status_code=400, detail="Invalid code")
    expires_at = verification.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Code expired")

    user.is_verified = True
    db.delete(verification)
    db.commit()
    db.refresh(user)

    token = create_access_token(str(user.id))
    return TokenOut(access_token=token)


@api_router.post("/auth/resend-code", response_model=RegisterOut)
def resend_code(payload: ResendCodePayload, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_verified:
        return RegisterOut(message="already_verified")

    code = f"{secrets.randbelow(999999):06d}"
    now = datetime.now(timezone.utc)
    verification = EmailVerification(
        user_id=user.id,
        code=code,
        expires_at=now + timedelta(minutes=settings.VERIFICATION_CODE_EXPIRE_MINUTES),
    )
    db.add(verification)
    db.commit()

    try:
        send_verification_email(user.email, code)
    except RuntimeError as exc:
        if settings.ENV.lower() == "prod":
            raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _register_response("verification_sent", code)


@api_router.post("/auth/login", response_model=TokenOut)
def login(payload: LoginPayload, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid credentials")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    token = create_access_token(str(user.id))
    return TokenOut(access_token=token)


@api_router.post("/auth/admin-login", response_model=TokenOut)
def admin_login(payload: LoginPayload, db: Session = Depends(get_db)):
    email = payload.email.lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Invalid credentials")
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Email not verified")
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Not authorized")
    token = create_access_token(str(user.id))
    return TokenOut(access_token=token)


@api_router.post("/reports")
def create_report(
    payload: ReportCreate,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    user = _get_current_user(db, authorization)
    data = payload.model_dump()
    data["user_id"] = user.id
    report = Report(**data)
    db.add(report)
    db.commit()
    db.refresh(report)

    body = report.description
    if report.location_text:
        body = f"{body} | {report.location_text}"

    short_desc = report.description.strip()
    if len(short_desc) > 48:
        short_desc = f"{short_desc[:48]}..."

    title_prefix = "Signalement critique" if report.is_critical else "Signalement"
    notification = Notification(
        report_id=report.id,
        title=f"{title_prefix}: {short_desc}" if short_desc else title_prefix,
        body=body,
        is_critical=report.is_critical,
    )
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return report

@api_router.get("/reports")
def list_reports(
    status: Optional[str] = None,
    pollution_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    _require_admin(db, authorization)
    query = db.query(Report)
    if status:
        query = query.filter(Report.status == status)
    if pollution_type:
        query = query.filter(Report.pollution_type == pollution_type)
    return (
        query.order_by(Report.is_critical.desc(), Report.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@api_router.get("/reports/me")
def list_my_reports(
    limit: int = 50,
    offset: int = 0,
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    user = _get_current_user(db, authorization)
    return (
        db.query(Report)
        .filter(Report.user_id == user.id)
        .order_by(Report.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

@api_router.get("/reports/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    _require_admin(db, authorization)
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    user = None
    if report.user_id:
        user = db.query(User).filter(User.id == report.user_id).first()
    return _report_to_dict(report, user)

@api_router.post("/reports/{report_id}/resolve")
def resolve_report(report_id: str, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    _require_admin(db, authorization)
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    report.status = "resolved"
    db.commit()
    db.refresh(report)
    return report


@api_router.post("/reports/{report_id}/accept")
def accept_report(report_id: str, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    _require_admin(db, authorization)
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    report.status = "pending"
    db.commit()
    db.refresh(report)
    return report


@api_router.post("/reports/{report_id}/decline")
def decline_report(report_id: str, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    _require_admin(db, authorization)
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    report.status = "declined"
    db.commit()
    db.refresh(report)
    return report

@api_router.post("/notifications")
def create_notification(payload: NotificationCreate, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    _require_admin(db, authorization)
    notification = Notification(**payload.model_dump())
    db.add(notification)
    db.commit()
    db.refresh(notification)
    return notification

@api_router.get("/notifications")
def list_notifications(limit: int = 50, offset: int = 0, db: Session = Depends(get_db), authorization: str | None = Header(default=None)):
    _require_admin(db, authorization)
    results = (
        db.query(Notification, Report)
        .outerjoin(Report, Notification.report_id == Report.id)
        .order_by(Notification.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    data = []
    for notification, report in results:
        data.append(
            {
                "id": str(notification.id),
                "report_id": str(notification.report_id) if notification.report_id else None,
                "title": notification.title,
                "body": notification.body,
                "is_read": notification.is_read,
                "is_critical": notification.is_critical,
                "created_at": notification.created_at.isoformat() if notification.created_at else None,
                "report_status": report.status if report else None,
                "report_created_at": report.created_at.isoformat() if report and report.created_at else None,
            }
        )
    return data

@api_router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: str, db: Session = Depends(get_db)):
    notification = db.query(Notification).filter(Notification.id == notification_id).first()
    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return notification


@api_router.post("/uploads")
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    authorization: str | None = Header(default=None),
):
    _get_current_user(db, authorization)
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = Path(file.filename).suffix or ".jpg"
    filename = f"{uuid.uuid4()}{ext}"
    destination = UPLOAD_DIR / filename
    content = await file.read()
    destination.write_bytes(content)
    return {"url": f"/uploads/{filename}"}

@api_router.get("/pollution-types")
async def list_pollution_types():
    return [
        "beach_waste",
        "water_pollution",
        "air_pollution",
        "noise",
        "illegal_dump",
        "industrial_spill",
    ]
