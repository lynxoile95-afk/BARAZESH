from __future__ import annotations

from fastapi import Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from .database import get_db
from .models import Subscription, TradeCase, User
from .security import decode_token


def _bilingual_http_error(status_code: int, fa: str, en: str) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"message_fa": fa, "message_en": en},
    )


def get_current_user(
    request: Request,
    token_q: str | None = Query(default=None, alias="access_token"),
    db: Session = Depends(get_db),
) -> User:
    # Collect candidate tokens in priority order:
    # 1. X-Arena-Token custom header (never stripped/overwritten by cloud preview proxies)
    # 2. ?access_token= query parameter (used for inline image/PDF preview & download links)
    # 3. Standard Authorization: Bearer <jwt> header
    # 4. arena_access_token HttpOnly cookie fallback
    candidates: list[str] = []

    arena_hdr = request.headers.get("X-Arena-Token", "").strip()
    if arena_hdr:
        if arena_hdr.lower().startswith("bearer "):
            arena_hdr = arena_hdr[7:].strip()
        candidates.append(arena_hdr)

    if token_q and token_q.strip():
        candidates.append(token_q.strip())

    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        candidates.append(auth_header[7:].strip())

    cookie_access = request.cookies.get("arena_access_token", "").strip()
    if cookie_access:
        candidates.append(cookie_access)

    if not candidates:
        raise _bilingual_http_error(
            status.HTTP_401_UNAUTHORIZED,
            "نشست کاربری معتبر نیست. لطفاً وارد حساب خود شوید.",
            "Authentication required. Please sign in.",
        )

    payload = None
    for raw_token in candidates:
        decoded = decode_token(raw_token, expected_type="access")
        if decoded and decoded.get("sub"):
            payload = decoded
            break

    if not payload or not payload.get("sub"):
        raise _bilingual_http_error(
            status.HTTP_401_UNAUTHORIZED,
            "توکن دسترسی منقضی یا نامعتبر است.",
            "Access token is expired or invalid.",
        )

    user = db.query(User).filter(User.id == int(payload["sub"])).first()
    if not user or not user.is_active:
        raise _bilingual_http_error(
            status.HTTP_401_UNAUTHORIZED,
            "حساب کاربری یافت نشد یا غیرفعال است.",
            "User account not found or inactive.",
        )
    return user


def require_approved_subscription(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    if user.role in ("admin", "specialist", "advisor"):
        return user
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    if not sub or sub.status != "approved":
        raise _bilingual_http_error(
            status.HTTP_403_FORBIDDEN,
            "اشتراک شما در وضعیت «در انتظار تأیید» قرار دارد. پس از تأیید مدیر ZAGROUS، دسترسی به پرونده‌های بازرگانی فعال می‌شود.",
            "Your subscription is pending approval by a ZAGROUS administrator.",
        )
    return user


def require_roles(*allowed_roles: str):
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise _bilingual_http_error(
                status.HTTP_403_FORBIDDEN,
                "شما مجوز دسترسی به این بخش را ندارید.",
                "You do not have permission to access this resource.",
            )
        return user

    return _checker


def assert_case_access(user: User, trade_case: TradeCase | None) -> TradeCase:
    if not trade_case:
        raise _bilingual_http_error(
            status.HTTP_404_NOT_FOUND,
            "پرونده بازرگانی مورد نظر یافت نشد.",
            "Trade case not found.",
        )
    if user.role == "admin":
        return trade_case
    if trade_case.owner_user_id == user.id:
        return trade_case
    if user.organization_id and trade_case.organization_id == user.organization_id:
        return trade_case
    raise _bilingual_http_error(
        status.HTTP_403_FORBIDDEN,
        "دسترسی غیرمجاز: شما فقط مجاز به مشاهده پرونده‌های سازمان خود هستید.",
        "Access denied: You can only view trade cases belonging to your account or organization.",
    )
