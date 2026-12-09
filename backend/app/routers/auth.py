from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Any

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import get_current_user
from ..models import (
    AuditLog,
    ConsultationRequest,
    Notification,
    Organization,
    PasswordResetToken,
    Subscription,
    User,
)
from ..schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TOTPVerifyRequest,
)
from ..security import (
    blind_index,
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_pii,
    encrypt_pii,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    login_rate_limiter,
    mask_identifier,
    mask_phone,
    normalize_digits,
    normalize_phone,
    verify_password,
    verify_totp_code,
)


router = APIRouter(tags=["Authentication & Account"])
REFRESH_COOKIE_NAME = "arena_refresh_token"
ACCESS_COOKIE_NAME = "arena_access_token"


def serialize_user(db: Session, user: User) -> dict[str, Any]:
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    org = db.query(Organization).filter(Organization.id == user.organization_id).first() if user.organization_id else None
    unread_count = (
        db.query(Notification)
        .filter(Notification.user_id == user.id, Notification.is_read.is_(False))
        .count()
    )
    return {
        "id": user.id,
        "person_type": user.person_type,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": f"{user.first_name} {user.last_name}",
        "national_id_masked": user.national_id_masked,
        "phone_masked": user.phone_masked,
        "email": user.email,
        "activity_sector": user.activity_sector,
        "role": user.role,
        "organization_id": user.organization_id,
        "organization_name": org.name if org else None,
        "subscription_status": sub.status if sub else "approved",
        "subscription_id": sub.id if sub else None,
        "subscription_reviewed_at": sub.reviewed_at.isoformat() if (sub and sub.reviewed_at) else None,
        "subscription_note": sub.admin_note if sub else None,
        "totp_enabled": user.totp_enabled,
        "unread_notifications": unread_count,
        "created_at": user.created_at.isoformat(),
    }


def _is_https_or_iframe_proxy(request: Request) -> bool:
    proto = (request.headers.get("x-forwarded-proto") or "").lower()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").lower()
    origin = (request.headers.get("origin") or "").lower()
    return (
        settings.app_env == "production"
        or proto == "https"
        or "e2b.app" in host
        or origin.startswith("https://")
    )


def _set_auth_cookies(request: Request, response: Response, access_token: str, refresh_token: str) -> None:
    is_https = _is_https_or_iframe_proxy(request)
    samesite_mode = "none" if is_https else "lax"
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        samesite=samesite_mode,
        secure=is_https,
        max_age=settings.jwt_refresh_expire_days * 86400,
        path="/",
    )
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        samesite=samesite_mode,
        secure=is_https,
        max_age=settings.jwt_access_expire_minutes * 60,
        path="/",
    )


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_user(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    existing_email = db.query(User).filter(User.email == payload.email).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "field": "email",
                "message_fa": "این نشانی ایمیل پیش‌تر در سامانه ثبت شده است.",
                "message_en": "This email address is already registered.",
            },
        )

    p_hash = blind_index(payload.phone)
    existing_phone = db.query(User).filter(User.phone_hash == p_hash).first()
    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "field": "phone",
                "message_fa": "این شماره تلفن پیش‌تر در سامانه ثبت شده است.",
                "message_en": "This phone number is already registered.",
            },
        )

    org: Organization | None = None
    if payload.person_type == "legal" and payload.organization_name:
        org = Organization(
            name=payload.organization_name.strip(),
            sector=payload.activity_sector,
        )
        db.add(org)
        db.flush()

    user = User(
        person_type=payload.person_type,
        first_name=payload.first_name.strip(),
        last_name=payload.last_name.strip(),
        national_id_encrypted=encrypt_pii(payload.national_or_passport_id),
        national_id_masked=mask_identifier(payload.national_or_passport_id),
        phone_encrypted=encrypt_pii(payload.phone),
        phone_masked=mask_phone(payload.phone),
        phone_hash=p_hash,
        email=payload.email,
        password_hash=hash_password(payload.password),
        activity_sector=payload.activity_sector,
        role="user",
        organization_id=org.id if org else None,
        accepted_terms=True,
    )
    db.add(user)
    db.flush()

    sub = Subscription(
        user_id=user.id,
        organization_id=org.id if org else None,
        status="pending",
        plan_name="smart_trade_folder",
    )
    db.add(sub)

    # Confirmation notification (in-app + email record) to new user
    db.add(
        Notification(
            user_id=user.id,
            channel="email",
            category="subscription_received",
            title_fa="درخواست اشتراک شما در ZAGROUS دریافت شد",
            title_en="ZAGROUS Subscription Request Received",
            body_fa=(
                f"{user.first_name} عزیز، ثبت‌نام شما در پلتفرم هوشمند بازرگانی ZAGROUS ثبت شد و "
                "هم‌اکنون در وضعیت «در انتظار تأیید» مدیر سامانه قرار دارد."
            ),
            body_en=(
                f"Dear {user.first_name}, your ZAGROUS Smart Trade Folder subscription request has been received "
                "and is currently Pending Approval."
            ),
            link_url="/account",
        )
    )

    # Notify all ARENA Admins
    admins = db.query(User).filter(User.role == "admin").all()
    for admin_u in admins:
        db.add(
            Notification(
                user_id=admin_u.id,
                channel="in_app",
                category="admin_subscription_request",
                title_fa=f"درخواست اشتراک جدید: {user.first_name} {user.last_name}",
                title_en=f"New Subscription Request: {user.first_name} {user.last_name}",
                body_fa=f"حوزه فعالیت: {user.activity_sector} | ایمیل: {user.email}",
                body_en=f"Sector: {user.activity_sector} | Email: {user.email}",
                link_url="/admin/subscriptions",
            )
        )

    created_consultation_id: int | None = None
    if payload.wants_consultation and payload.consultation_topic:
        cr = ConsultationRequest(
            user_id=user.id,
            organization_id=org.id if org else None,
            sector=payload.activity_sector,
            topic=payload.consultation_topic.strip(),
            details=(payload.consultation_details or "").strip() or None,
            status="new",
        )
        db.add(cr)
        db.flush()
        created_consultation_id = cr.id

        advisors = db.query(User).filter(User.role.in_(["advisor", "admin"])).all()
        for adv in advisors:
            db.add(
                Notification(
                    user_id=adv.id,
                    channel="in_app",
                    category="new_consultation",
                    title_fa=f"درخواست مشاوره جدید: {cr.topic}",
                    title_en=f"New Consultation Request: {cr.topic}",
                    body_fa=f"از سوی {user.first_name} {user.last_name} در حوزه {user.activity_sector}.",
                    body_en=f"Submitted by {user.first_name} {user.last_name} ({user.activity_sector}).",
                    link_url="/consultations",
                )
            )

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            entity_type="User",
            entity_id=user.id,
            action="USER_REGISTERED",
            details_json={"person_type": user.person_type, "wants_consultation": payload.wants_consultation},
            ip_address=request.client.host if request.client else None,
        )
    )
    db.commit()
    db.refresh(user)

    access_token = create_access_token(user.id, user.role, user.organization_id)
    refresh_token = create_refresh_token(user.id)
    _set_auth_cookies(request, response, access_token, refresh_token)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": serialize_user(db, user),
        "consultation_request_id": created_consultation_id,
        "message_fa": "ثبت‌نام با موفقیت انجام شد. درخواست اشتراک شما در انتظار تأیید مدیر ZAGROUS است.",
        "message_en": "Registration completed. Your subscription request is pending ZAGROUS Admin approval.",
    }


@router.post("/auth/login")
def login_user(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "unknown"
    ident_raw = (payload.identifier or "").strip()
    rate_key = f"{client_ip}::{ident_raw.lower()}"

    if login_rate_limiter.is_blocked(rate_key):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message_fa": "تعداد تلاش‌های ناموفق بیش از حد مجاز است. لطفاً ۱۵ دقیقه دیگر دوباره تلاش کنید.",
                "message_en": "Too many failed login attempts. Please try again in 15 minutes.",
            },
        )

    user: User | None = None
    if "@" in ident_raw:
        user = db.query(User).filter(User.email == ident_raw.lower()).first()
    else:
        norm_p = normalize_phone(ident_raw)
        user = db.query(User).filter(User.phone_hash == blind_index(norm_p)).first()

    # Generic credential failure message that never reveals whether account exists
    generic_err = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={
            "message_fa": "شناسه کاربری یا گذرواژه واردشده صحیح نیست.",
            "message_en": "Invalid identifier or password.",
        },
    )

    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        login_rate_limiter.record_failure(rate_key)
        raise generic_err

    if user.totp_enabled and user.totp_secret_encrypted:
        if not payload.totp_code:
            return {
                "requires_totp": True,
                "message_fa": "لطفاً کد تأیید دومرحله‌ای (TOTP) ۶ رقمی خود را وارد کنید.",
                "message_en": "Please enter your 6-digit two-factor authentication (TOTP) code.",
            }
        secret = decrypt_pii(user.totp_secret_encrypted)
        if not verify_totp_code(secret, payload.totp_code):
            login_rate_limiter.record_failure(rate_key)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "message_fa": "کد احراز هویت دومرحله‌ای نامعتبر است.",
                    "message_en": "Invalid two-factor authentication code.",
                },
            )

    login_rate_limiter.clear(rate_key)

    access_token = create_access_token(user.id, user.role, user.organization_id)
    refresh_token = create_refresh_token(user.id)
    _set_auth_cookies(request, response, access_token, refresh_token)

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            entity_type="User",
            entity_id=user.id,
            action="USER_LOGIN",
            ip_address=client_ip,
        )
    )
    db.commit()

    return {
        "requires_totp": False,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": serialize_user(db, user),
    }


@router.post("/auth/refresh")
def refresh_access_token(
    request: Request,
    response: Response,
    refresh_q: str | None = None,
    refresh_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    hdr_refresh = request.headers.get("X-Arena-Refresh-Token", "").strip()
    candidates = [c for c in (hdr_refresh, refresh_q or "", refresh_cookie or "") if c]
    if not candidates:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message_fa": "نشست منقضی شده است.", "message_en": "Session expired."},
        )
    payload = None
    for cand in candidates:
        decoded = decode_token(cand, expected_type="refresh")
        if decoded and decoded.get("sub"):
            payload = decoded
            break
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message_fa": "توکن بازنشانی نامعتبر است.", "message_en": "Invalid refresh token."},
        )
    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"message_fa": "کاربر غیرفعال است.", "message_en": "Inactive user."},
        )

    new_access = create_access_token(user.id, user.role, user.organization_id)
    new_refresh = create_refresh_token(user.id)
    _set_auth_cookies(request, response, new_access, new_refresh)
    return {
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "user": serialize_user(db, user),
    }


@router.post("/auth/logout")
def logout_user(response: Response) -> dict[str, str]:
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/")
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return {"status": "ok"}


@router.post("/auth/forgot")
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    email_norm = (payload.email or "").strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()

    demo_token: str | None = None
    if user and user.is_active:
        raw_token = secrets.token_urlsafe(24)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        expires = datetime.now(timezone.utc) + timedelta(minutes=30)
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=token_hash,
                raw_demo_token=raw_token if settings.app_env != "production" else None,
                expires_at=expires,
            )
        )
        db.add(
            Notification(
                user_id=user.id,
                channel="email",
                category="password_reset",
                title_fa="لینک یک‌بارمصرف بازیابی گذرواژه ZAGROUS (اعتبار: ۳۰ دقیقه)",
                title_en="ZAGROUS One-Time Password Reset Link (Valid 30 Minutes)",
                body_fa=f"کد بازیابی یک‌بارمصرف شما: {raw_token}",
                body_en=f"Your single-use password reset token: {raw_token}",
            )
        )
        db.commit()
        if settings.app_env != "production":
            demo_token = raw_token

    # Always return identical generic message so account existence is never leaked
    resp: dict[str, Any] = {
        "message_fa": "اگر حسابی با این نشانی ایمیل وجود داشته باشد، لینک یک‌بارمصرف بازیابی (با اعتبار ۳۰ دقیقه) ارسال شد.",
        "message_en": "If an account matches that email, a single-use reset link (valid for 30 minutes) has been sent.",
    }
    if demo_token:
        resp["demo_reset_token"] = demo_token
    return resp


@router.post("/auth/reset")
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if len(payload.new_password or "") < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message_fa": "گذرواژه جدید باید حداقل ۸ نویسه باشد.",
                "message_en": "New password must be at least 8 characters.",
            },
        )

    token_hash = hashlib.sha256((payload.token or "").strip().encode("utf-8")).hexdigest()
    rec = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    if not rec or rec.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message_fa": "لینک بازیابی نامعتبر یا قبلاً استفاده شده است.",
                "message_en": "Reset token is invalid or has already been used.",
            },
        )
    exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "message_fa": "مهلت ۳۰ دقیقه‌ای لینک بازیابی به پایان رسیده است.",
                "message_en": "The 30-minute password reset link has expired.",
            },
        )

    user = db.query(User).filter(User.id == rec.user_id).first()
    if not user:
        raise HTTPException(status_code=400, detail={"message_fa": "کاربر یافت نشد.", "message_en": "User not found."})

    user.password_hash = hash_password(payload.new_password)
    rec.used_at = now
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_email=user.email,
            entity_type="User",
            entity_id=user.id,
            action="PASSWORD_RESET_COMPLETED",
        )
    )
    db.commit()
    return {
        "message_fa": "گذرواژه شما با موفقیت بازنشانی شد. اکنون می‌توانید وارد شوید.",
        "message_en": "Your password has been reset successfully. You may now sign in.",
    }


@router.get("/me")
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    notifs = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(Notification.id.desc())
        .limit(25)
        .all()
    )
    return {
        "user": serialize_user(db, user),
        "notifications": [
            {
                "id": n.id,
                "channel": n.channel,
                "category": n.category,
                "title_fa": n.title_fa,
                "title_en": n.title_en,
                "body_fa": n.body_fa,
                "body_en": n.body_en,
                "link_url": n.link_url,
                "is_read": n.is_read,
                "created_at": n.created_at.isoformat(),
            }
            for n in notifs
        ],
    }


@router.post("/notifications/read-all")
def mark_notifications_read(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    db.query(Notification).filter(Notification.user_id == user.id, Notification.is_read.is_(False)).update(
        {"is_read": True}
    )
    db.commit()
    return {"status": "ok"}


@router.post("/auth/totp/setup")
def setup_totp(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    secret = generate_totp_secret()
    user.totp_secret_encrypted = encrypt_pii(secret)
    db.commit()
    return {
        "secret": secret,
        "provisioning_uri": get_totp_uri(secret, user.email),
    }


@router.post("/auth/totp/enable")
def enable_totp(
    payload: TOTPVerifyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not user.totp_secret_encrypted:
        raise HTTPException(status_code=400, detail={"message_fa": "ابتدا کلید TOTP را بسازید.", "message_en": "Generate TOTP secret first."})
    secret = decrypt_pii(user.totp_secret_encrypted)
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(
            status_code=400,
            detail={"message_fa": "کد ۶ رقمی نامعتبر است.", "message_en": "Invalid 6-digit TOTP code."},
        )
    user.totp_enabled = True
    db.commit()
    return {"totp_enabled": True}


@router.post("/auth/totp/disable")
def disable_totp(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    user.totp_enabled = False
    user.totp_secret_encrypted = None
    db.commit()
    return {"totp_enabled": False}
