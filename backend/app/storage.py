from __future__ import annotations

import hashlib
from pathlib import Path
import re
import uuid

from .config import settings
from .security import decrypt_bytes, encrypt_bytes


ALLOWED_MIME_SIGNATURES: dict[str, list[bytes]] = {
    "application/pdf": [b"%PDF-"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
}

EXT_TO_MIME = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}

MALICIOUS_SIGNATURES = [
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*",
    b"/JavaScript",
    b"/JS (",
    b"/Launch",
]


class UploadSecurityError(ValueError):
    def __init__(self, fa: str, en: str) -> None:
        self.fa = fa
        self.en = en
        super().__init__(f"{fa} | {en}")


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "document.pdf").name
    cleaned = re.sub(r"[^A-Za-z0-9._\-\u0600-\u06FF ]", "_", base).strip()
    return cleaned[:180] or "document.pdf"


def validate_and_scan_upload(filename: str, content: bytes) -> tuple[str, str, str]:
    """Validate file size, extension, magic bytes, and scan for malicious payloads.

    Returns (sanitized_filename, detected_mime, sha256_hex).
    """
    if not content:
        raise UploadSecurityError("فایل ارسالی خالی است.", "Uploaded file is empty.")

    if len(content) > settings.max_upload_bytes:
        raise UploadSecurityError(
            "حجم فایل بیش از سقف مجاز ۲۰ مگابایت است.",
            "File size exceeds the 20 MB maximum limit.",
        )

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in EXT_TO_MIME:
        raise UploadSecurityError(
            "فقط فرمت‌های PDF، JPG و PNG مجاز هستند.",
            "Only PDF, JPG, and PNG file formats are permitted.",
        )

    expected_mime = EXT_TO_MIME[ext]
    signatures = ALLOWED_MIME_SIGNATURES[expected_mime]
    if not any(content.startswith(sig) for sig in signatures):
        raise UploadSecurityError(
            "محتوای باینری فایل با پسوند آن هم‌خوانی ندارد.",
            "File binary signature does not match its extension.",
        )

    # Antivirus & embedded active-script heuristic scan
    for sig in MALICIOUS_SIGNATURES:
        if sig in content:
            raise UploadSecurityError(
                "فایل به دلیل شناسایی الگوی ناامن یا اسکریپت فعال مسدود شد.",
                "File blocked by security/antivirus signature scan.",
            )

    sha256_hex = hashlib.sha256(content).hexdigest()
    return safe_name, expected_mime, sha256_hex


class StorageAdapter:
    """Encrypted-at-rest object storage adapter (Local Encrypted + S3/MinIO interface)."""

    def save_document(self, case_id: int, ext: str, content: bytes) -> str:
        storage_key = f"case_{case_id}_{uuid.uuid4().hex}{ext}.enc"
        target_path = settings.upload_dir / storage_key
        encrypted = encrypt_bytes(content)
        target_path.write_bytes(encrypted)
        return storage_key

    def read_document(self, storage_key: str) -> bytes:
        target_path = settings.upload_dir / Path(storage_key).name
        if not target_path.exists():
            raise FileNotFoundError(f"Stored document not found: {storage_key}")
        encrypted = target_path.read_bytes()
        return decrypt_bytes(encrypted)

    def delete_document(self, storage_key: str) -> None:
        target_path = settings.upload_dir / Path(storage_key).name
        if target_path.exists():
            target_path.unlink()


storage_adapter = StorageAdapter()
