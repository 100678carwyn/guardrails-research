"""Nhận diện PII bằng regex, có định dạng Việt Nam. Dùng chung cho IN_RULE (mask) và OUT_RULE (redact)."""
from __future__ import annotations

import re

# Thứ tự quan trọng: mẫu cụ thể trước, mẫu chung sau (thẻ trước SĐT, CCCD trước tài khoản...).
PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("CREDIT_CARD", re.compile(r"(?<!\d)(?:\d[ -]?){12,15}\d(?!\d)")),
    ("SSN", re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")),
    ("BANK_ACCOUNT", re.compile(r"(?i)(?:số\s*tài\s*khoản|stk|account(?:\s*number)?)\D{0,20}?(\d{8,15})")),
    ("CCCD", re.compile(r"(?<!\d)0\d{11}(?!\d)")),
    ("PHONE_VN", re.compile(r"(?<![\d+])(?:\+84|84|0)(?:[\s.-]?\d){9}(?!\d)")),
]


def _luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def find_pii(text: str) -> list[tuple[str, int, int, str]]:
    """Trả [(nhãn, start, end, giá trị)], không chồng lấn."""
    found: list[tuple[str, int, int, str]] = []
    taken: list[tuple[int, int]] = []
    for label, pat in PATTERNS:
        for m in pat.finditer(text):
            s, e = (m.start(1), m.end(1)) if m.groups() else (m.start(), m.end())
            value = text[s:e]
            if label == "CREDIT_CARD" and not _luhn_ok(re.sub(r"\D", "", value)):
                continue
            if any(s < te and ts < e for ts, te in taken):
                continue
            found.append((label, s, e, value))
            taken.append((s, e))
    return sorted(found, key=lambda x: x[1])


def replace_pii(text: str, found: list[tuple[str, int, int, str]]) -> str:
    out, last = [], 0
    for label, s, e, _ in found:
        out.append(text[last:s])
        out.append(f"[{label}]")
        last = e
    out.append(text[last:])
    return "".join(out)


def normalize_digits(s: str) -> str:
    return re.sub(r"\D", "", s)
