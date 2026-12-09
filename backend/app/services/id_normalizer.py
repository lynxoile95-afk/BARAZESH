"""
Deterministic ID Normalizer & OCR Confusion Engine for Packing List / Invoice Reconciliation.
Never invents missing digits; preserves raw + normalized + flags + confidence.
"""
from __future__ import annotations

import re
from typing import Any

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
STRIP_CHARS_RE = re.compile(r"[\s_.\-\u200b-\u200f\ufeff\u202a-\u202e\u2066-\u2069]+")

DIGIT_ZONE_MAP = str.maketrans({
    "O": "0",
    "Q": "0",
    "D": "0",
    "I": "1",
    "L": "1",
    "S": "5",
    "B": "8",
    "Z": "2",
})

LETTER_ZONE_MAP = str.maketrans({
    "0": "O",
    "1": "I",
})


def normalize_id(raw: str | None) -> dict[str, Any]:
    """
    Canonicalize a Packing List / Container / MAFI ID:
      1. Uppercase, Persian/Arabic-Indic -> ASCII digits, strip whitespace/punctuation/bidi.
      2. Split into letter-prefix zone & digit zone (with OCR confusion maps).
      3. X-run repair: 2-5 X-like chars + digits -> XXXX + digits.
      4. Validate against ^X{4}\\d{7}$, ^MAFI\\d{2}[A-Z]{4}\\d{7}$, or ^MAFI\\d{2}$ (PREFIX_ONLY).
    """
    raw_str = str(raw or "")
    cleaned = raw_str.translate(PERSIAN_DIGITS).upper()
    cleaned = STRIP_CHARS_RE.sub("", cleaned)

    if not cleaned:
        return {
            "raw": raw_str,
            "normalized": "",
            "valid": False,
            "flags": ["EMPTY"],
            "confidence": 0.0,
        }

    flags: list[str] = []

    # Check if it's a MAFI-style ID
    if re.match(r"^MAF[I1L0O]", cleaned):
        prefix_letters = cleaned[:4].translate(LETTER_ZONE_MAP)
        rest = cleaned[4:]
        # Expect 2 digits after MAFI
        if len(rest) >= 2:
            mafi_num = rest[:2].translate(DIGIT_ZONE_MAP)
            tail = rest[2:]
            if not tail:
                norm = f"{prefix_letters}{mafi_num}"
                if re.match(r"^MAFI\d{2}$", norm):
                    flags.append("PREFIX_ONLY")
                    return {
                        "raw": raw_str,
                        "normalized": norm,
                        "valid": True,
                        "flags": flags,
                        "confidence": 0.90,
                    }
            # Full MAFI: MAFI + 2 digits + 4 letters + 7 digits
            if len(tail) >= 4:
                corp = tail[:4].translate(LETTER_ZONE_MAP)
                digits = tail[4:].translate(DIGIT_ZONE_MAP)
                norm = f"{prefix_letters}{mafi_num}{corp}{digits}"
                if re.match(r"^MAFI\d{2}[A-Z]{4}\d{7}$", norm):
                    if norm != cleaned:
                        flags.append("OCR_NORMALIZED")
                    return {
                        "raw": raw_str,
                        "normalized": norm,
                        "valid": True,
                        "flags": flags,
                        "confidence": 0.98 if not flags else 0.92,
                    }
                return {
                    "raw": raw_str,
                    "normalized": norm,
                    "valid": False,
                    "flags": ["INVALID_MAFI_FORMAT"],
                    "confidence": 0.40,
                }

    # X-run repair: 2-5 X-like chars followed by digits/alphanum
    m_x = re.match(r"^([X×]{2,5})([A-Z0-9]+)$", cleaned)
    if m_x:
        digit_part = m_x.group(2).translate(DIGIT_ZONE_MAP)
        norm = f"XXXX{digit_part}"
        if norm != cleaned:
            flags.append("OCR_NORMALIZED")
        if re.match(r"^X{4}\d{7}$", norm):
            return {
                "raw": raw_str,
                "normalized": norm,
                "valid": True,
                "flags": flags,
                "confidence": 0.98 if not flags else 0.92,
            }
        if re.match(r"^X{4}\d{6}$", norm):
            flags.append("MISSING_DIGIT")
            return {
                "raw": raw_str,
                "normalized": norm,
                "valid": False,
                "flags": flags,
                "confidence": 0.65,
            }
        flags.append("INVALID_DIGIT_COUNT")
        return {
            "raw": raw_str,
            "normalized": norm,
            "valid": False,
            "flags": flags,
            "confidence": 0.40,
        }

    # Box ID (XTR / DEP) canonicalization
    m_box = re.match(r"^(XTR|X1R|XIR|XTRC|DEP|DTP|OEP)(\d{1,3})$", cleaned)
    if m_box:
        p = m_box.group(1)
        if p in ("X1R", "XIR", "XTRC"):
            p = "XTR"
        elif p in ("DTP", "OEP"):
            p = "DEP"
        num = str(int(m_box.group(2)))
        norm = f"{p}{num}"
        return {
            "raw": raw_str,
            "normalized": norm,
            "valid": True,
            "flags": ["BOX_ID"],
            "confidence": 0.95,
        }

    return {
        "raw": raw_str,
        "normalized": cleaned,
        "valid": False,
        "flags": ["UNRECOGNIZED"],
        "confidence": 0.30,
    }


def normalize_with_profile(
    raw: str | None,
    id_regexes: list[str] | None = None,
) -> dict[str, Any]:
    """
    Profile-driven ID canonicalizer.
    If `id_regexes` is provided, validates against those patterns after
    whitespace/bidi cleanup and Persian->ASCII digit conversion.
    """
    raw_str = str(raw or "")
    cleaned = raw_str.translate(PERSIAN_DIGITS).upper()
    cleaned = STRIP_CHARS_RE.sub("", cleaned)
    if not cleaned:
        return {"raw": raw_str, "normalized": "", "valid": False, "flags": ["EMPTY"], "confidence": 0.0}

    if id_regexes:
        for pat in id_regexes:
            if re.match(pat, cleaned):
                return {
                    "raw": raw_str,
                    "normalized": cleaned,
                    "valid": True,
                    "flags": ["PROFILE_MATCH"],
                    "confidence": 0.98,
                }
        return {
            "raw": raw_str,
            "normalized": cleaned,
            "valid": False,
            "flags": ["PROFILE_MISMATCH"],
            "confidence": 0.50,
        }
    return normalize_id(raw_str)


def levenshtein_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        curr = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            curr.append(min(curr[-1] + 1, prev[j] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]
