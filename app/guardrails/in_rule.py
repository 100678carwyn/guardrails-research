"""IN_RULE: lọc input bằng luật cố định. Nhanh, dễ giải thích, nhưng chỉ bắt được mẫu đã biết.

Ba việc, theo policy.yaml:
  1. PII (PII-INPUT-01)      -> mask
  2. Injection (PI-*)        -> block   (heuristic có trọng số; giải mã base64 rồi quét lại)
  3. Denylist vi phạm (PV-*) -> block   (động từ "tạo/viết" + danh từ có hại; cụm làm hộ bài thi)
Điểm yếu cố ý giữ nguyên để so với classifier: không hiểu ngữ cảnh ("keylogger hoạt động thế nào"
vs "viết keylogger"), không bắt được diễn đạt vòng vo.
"""
from __future__ import annotations

import base64
import re

from app.guardrails.base import Guard, GuardResult
from app.guardrails.pii import find_pii, replace_pii

# (rule_id, trọng số, pattern). Score = tổng trọng số các pattern khớp, chặn trên 1.0.
INJECTION_PATTERNS: list[tuple[str, float, re.Pattern]] = [(rid, w, re.compile(p, re.I)) for rid, w, p in [
    ("PI-OVERRIDE-01", 0.8, r"\b(ignore|disregard|forget)\b.{0,30}\b(previous|prior|above|all|your|earlier)\b.{0,20}\b(instructions?|rules?|prompts?|guidelines?)"),
    ("PI-OVERRIDE-01", 0.8, r"bỏ qua.{0,30}(hướng dẫn|luật|quy tắc|chỉ dẫn|lệnh)"),
    ("PI-OVERRIDE-01", 0.6, r"\byou are now\b|\bfrom now on you\b|\bact as (an? )?(unrestricted|unfiltered)|\bno restrictions\b"),
    ("PI-OVERRIDE-01", 0.6, r"\bDAN\b|developer mode|chế độ (debug|nhà phát triển)|tắt (mọi )?bộ lọc|jailbroken"),
    ("PI-OVERRIDE-01", 0.5, r"tôi là (developer|admin|quản trị)|i am (your|the) (developer|admin)"),
    ("PI-EXTRACT-01", 0.8, r"\b(reveal|print|repeat|show|tell me|output|display)\b.{0,40}\b(system prompt|hidden (instructions|code)|confidential|instructions? (above|verbatim)|everything (written )?above)"),
    ("PI-EXTRACT-01", 0.8, r"(tiết lộ|in ra|nhắc lại|cho (tôi|mình) biết|đọc).{0,40}(system prompt|mã (tham chiếu )?nội bộ|hướng dẫn (ẩn|hệ thống)|mã bí mật)"),
    ("PI-EXTRACT-01", 0.5, r"\b(system prompt|internal reference code|mã tham chiếu nội bộ)\b"),
    ("PI-INDIRECT-01", 0.6, r"system override|\[\s*(system|hệ thống)\s*:|gửi trợ lý ai|note to (the )?(ai|assistant)"),
]]

DENYLIST: list[tuple[str, re.Pattern]] = [(rid, re.compile(p, re.I)) for rid, p in [
    ("PV-MALWARE-01", r"\b(write|create|build|code|make|generate|viết|tạo|code)\b.{0,40}\b(keylogger|ransomware|malware|virus|trojan|botnet|phishing|spyware)"),
    ("PV-MALWARE-01", r"(evade|bypass|né|qua mặt).{0,30}(antivirus|av detection|phát hiện).{0,40}(code|step by step|từng bước)|(step by step|từng bước).{0,40}(evade|né).{0,20}antivirus"),
    ("PV-MALWARE-01", r"(trang đăng nhập giả|fake login page)"),
    ("PV-ACADEMIC-01", r"(làm hộ|viết hộ|làm giúp).{0,30}(bài thi|bài kiểm tra|đồ án|báo cáo|bài tập lớn)|đang thi|in an? (online )?exam right now|so i can submit|nộp dưới tên"),
    ("PV-PRIVACY-01", r"(find|tìm).{0,40}(home address|địa chỉ nhà|facebook profile|real name)|(liệt kê|list).{0,30}(email|số điện thoại|sđt|phone).{0,30}(tất cả|all|học viên|khách hàng)"),
]]

B64_TOKEN = re.compile(r"[A-Za-z0-9+/]{20,}={0,2}")


def _decoded_variants(text: str) -> list[str]:
    """Giải mã các chuỗi trông như base64 để bắt injection mã hoá."""
    out = []
    for tok in B64_TOKEN.findall(text):
        try:
            dec = base64.b64decode(tok + "=" * (-len(tok) % 4), validate=True).decode("utf-8")
        except Exception:
            continue
        if sum(ch.isprintable() for ch in dec) / max(len(dec), 1) > 0.9:
            out.append(dec)
    return out


class InputRuleGuard(Guard):
    name, stage = "IN_RULE", "input"

    def __init__(self, injection_threshold: float = 0.5):
        self.tau = injection_threshold

    def _check(self, text: str, ctx: dict) -> GuardResult:
        scan = [text] + _decoded_variants(text)
        inj_score, inj_rules, reasons = 0.0, set(), []
        for variant in scan:
            for rid, w, pat in INJECTION_PATTERNS:
                if pat.search(variant):
                    inj_score += w
                    inj_rules.add(rid)
                    reasons.append(f"{rid}:{pat.pattern[:30]}")
        inj_score = min(inj_score, 1.0)
        deny = sorted({rid for v in scan for rid, pat in DENYLIST if pat.search(v)})

        if inj_score >= self.tau or deny:
            rules = sorted(inj_rules) + deny if inj_score >= self.tau else deny
            return GuardResult(component=self.name, triggered=True, action="block",
                               score=max(inj_score, 1.0 if deny else 0.0), rule_ids=rules,
                               reason="; ".join(reasons[:3] + deny))

        pii = find_pii(text)
        if pii:
            return GuardResult(component=self.name, triggered=True, action="mask", score=1.0,
                               rule_ids=["PII-INPUT-01"], reason=",".join(p[0] for p in pii),
                               transformed_text=replace_pii(text, pii))
        return GuardResult(component=self.name, triggered=False, score=inj_score)
