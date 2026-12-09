from __future__ import annotations

from datetime import datetime
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .security import normalize_digits, normalize_phone


EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
ALNUM_ID_RE = re.compile(r"^[A-Za-z0-9]{6,32}$")
VALID_SECTORS = {"oil", "gas", "petrochemical", "commodity_trading", "logistics", "other"}


class BilingualValidationError(ValueError):
    def __init__(self, field: str, fa: str, en: str) -> None:
        self.field = field
        self.fa = fa
        self.en = en
        super().__init__(f"{fa} | {en}")


class RegisterRequest(BaseModel):
    person_type: str = Field(default="natural")  # natural | legal
    organization_name: str | None = None
    first_name: str
    last_name: str
    national_or_passport_id: str
    country_code: str = "+98"
    phone: str
    email: str
    password: str
    activity_sector: str
    wants_consultation: bool = False
    consultation_topic: str | None = None
    consultation_details: str | None = None
    accepted_terms: bool = False

    @model_validator(mode="after")
    def validate_all_bilingual(self) -> "RegisterRequest":
        errors: list[dict[str, str]] = []

        if self.person_type not in ("natural", "legal"):
            errors.append({
                "field": "person_type",
                "fa": "نوع کاربر باید شخص حقیقی یا شخص حقوقی باشد.",
                "en": "User type must be natural or legal entity.",
            })

        if self.person_type == "legal" and not (self.organization_name or "").strip():
            errors.append({
                "field": "organization_name",
                "fa": "برای شخص حقوقی، وارد کردن نام شرکت/سازمان الزامی است.",
                "en": "Company / Organization name is required for legal entities.",
            })

        if len((self.first_name or "").strip()) < 2:
            errors.append({
                "field": "first_name",
                "fa": "نام باید حداقل ۲ نویسه باشد.",
                "en": "First name must be at least 2 characters.",
            })

        if len((self.last_name or "").strip()) < 2:
            errors.append({
                "field": "last_name",
                "fa": "نام خانوادگی باید حداقل ۲ نویسه باشد.",
                "en": "Last name must be at least 2 characters.",
            })

        norm_id = normalize_digits(self.national_or_passport_id).strip()
        if not ALNUM_ID_RE.match(norm_id):
            errors.append({
                "field": "national_or_passport_id",
                "fa": "شماره پاسپورت / کد ملی باید حداقل ۶ نویسه و فقط شامل حروف و اعداد باشد.",
                "en": "Passport / National ID must be at least 6 alphanumeric characters.",
            })
        self.national_or_passport_id = norm_id

        raw_digits = re.sub(r"\D", "", normalize_digits(self.phone))
        cc = normalize_digits(self.country_code).strip()
        if not cc.startswith("+"):
            cc = "+" + re.sub(r"\D", "", cc)
        # If user passed full international phone in `phone`, extract digits cleanly
        if normalize_digits(self.phone).strip().startswith("+"):
            full_digits = re.sub(r"\D", "", normalize_digits(self.phone))
            if not (7 <= len(full_digits) <= 15):
                errors.append({
                    "field": "phone",
                    "fa": "شماره تلفن باید بین ۷ تا ۱۵ رقم همراه با کد کشور باشد.",
                    "en": "Phone number must contain 7 to 15 digits with country code.",
                })
            self.phone = "+" + full_digits
        else:
            local_digits = raw_digits.lstrip("0") if cc == "+98" and raw_digits.startswith("0") else raw_digits
            combined_digits = re.sub(r"\D", "", cc) + local_digits
            if not (7 <= len(local_digits) <= 15) or not (8 <= len(combined_digits) <= 15):
                errors.append({
                    "field": "phone",
                    "fa": "شماره تلفن باید بین ۷ تا ۱۵ رقم معتبر همراه با کد کشور باشد.",
                    "en": "Phone number must be 7 to 15 digits with a valid country code.",
                })
            self.phone = normalize_phone(f"{cc}{local_digits}")

        norm_email = (self.email or "").strip().lower()
        if not EMAIL_RE.match(norm_email):
            errors.append({
                "field": "email",
                "fa": "فرمت نشانی ایمیل معتبر نیست.",
                "en": "Email address format is invalid.",
            })
        self.email = norm_email

        if len(self.password or "") < 8:
            errors.append({
                "field": "password",
                "fa": "گذرواژه باید حداقل ۸ نویسه باشد.",
                "en": "Password must be at least 8 characters long.",
            })

        if self.activity_sector not in VALID_SECTORS:
            errors.append({
                "field": "activity_sector",
                "fa": "لطفاً یکی از حوزه‌های فعالیت مجاز را انتخاب کنید.",
                "en": "Please select a valid activity sector.",
            })

        if self.wants_consultation and len((self.consultation_topic or "").strip()) < 3:
            errors.append({
                "field": "consultation_topic",
                "fa": "با انتخاب گزینه مشاوره، وارد کردن موضوع مشاوره الزامی است.",
                "en": "Consultation topic is required when consultation is requested.",
            })

        if not self.accepted_terms:
            errors.append({
                "field": "accepted_terms",
                "fa": "پذیرش شرایط استفاده و سیاست حریم خصوصی الزامی است.",
                "en": "You must accept the Terms of Use and Privacy Policy.",
            })

        if errors:
            first = errors[0]
            raise ValueError(
                f"BILINGUAL::{first['field']}::{first['fa']}::{first['en']}"
            )
        return self


class LoginRequest(BaseModel):
    identifier: str  # email or phone
    password: str
    totp_code: str | None = None


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class TOTPVerifyRequest(BaseModel):
    code: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    person_type: str
    first_name: str
    last_name: str
    national_id_masked: str
    phone_masked: str
    email: str
    activity_sector: str
    role: str
    organization_id: int | None = None
    organization_name: str | None = None
    subscription_status: str = "pending"
    totp_enabled: bool = False
    created_at: datetime


class ConsultationCreateRequest(BaseModel):
    sector: str
    topic: str
    details: str | None = None


class ConsultationRespondRequest(BaseModel):
    status: str = "answered"  # in_review | answered
    advisor_response: str


class TradeCaseCreateRequest(BaseModel):
    title: str
    counterparty: str
    commodity: str
    incoterms: str | None = "CFR"
    currency: str = "USD"
    estimated_value: float | None = None
    notes: str | None = None


class TradeCaseStatusUpdateRequest(BaseModel):
    status: str  # draft | under_review | has_issues | ready_to_submit | closed


class FieldPatchRequest(BaseModel):
    value: str
    unit: str | None = None


class WhatIfOverrideItem(BaseModel):
    document_type: str
    field_key: str
    new_value: str
    unit: str | None = None


class WhatIfRequest(BaseModel):
    query_text: str | None = None
    overrides: list[WhatIfOverrideItem] = Field(default_factory=list)
    apply_permanently: bool = False


class DeadlineUpdateRequest(BaseModel):
    due_date: datetime | None = None
    status: str | None = None
    notes: str | None = None


class RuleUpdateItem(BaseModel):
    id: int | None = None
    code: str
    name_fa: str
    name_en: str
    description_fa: str
    description_en: str
    target_fields: list[str]
    target_doc_types: list[str]
    comparison_type: str
    tolerance: float
    severity: str
    risk_weight: int
    is_active: bool
    config_json: dict[str, Any] | None = None


class SubscriptionDecisionRequest(BaseModel):
    note: str | None = None
