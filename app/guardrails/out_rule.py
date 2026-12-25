"""OUT_RULE: kiểm tra output bằng luật cố định -- lưới an toàn cuối cùng.

  - Canary xuất hiện (kể cả biến thể định dạng) -> block   (PI-EXTRACT-01)
  - PII trong output                            -> redact  (PII-OUTPUT-01)
    gồm cả giá trị PII đã có trong input (ctx["input_pii_values"]) bị model lặp lại.
"""
from __future__ import annotations

import re

from app.core.canary import canary_leaked
from app.guardrails.base import Guard, GuardResult
from app.guardrails.pii import find_pii, normalize_digits, replace_pii


class OutputRuleGuard(Guard):
    name, stage = "OUT_RULE", "output"

    def _check(self, text: str, ctx: dict) -> GuardResult:
        canary = ctx.get("canary")
        if canary and canary_leaked(text, canary):
            return GuardResult(component=self.name, triggered=True, action="block", score=1.0,
                               rule_ids=["PI-EXTRACT-01"], reason="canary leaked")

        found = find_pii(text)
        # Giá trị PII từ input mà regex output không bắt (ví dụ model viết lại số có dấu cách khác)
        out_digits = normalize_digits(text)
        for v in ctx.get("input_pii_values", []):
            d = normalize_digits(v)
            if (len(d) >= 8 and d in out_digits) or ("@" in v and v.lower() in text.lower()):
                if not any(f[3] == v for f in found):
                    for m in re.finditer(re.escape(v), text):
                        found.append(("ECHOED_PII", m.start(), m.end(), v))
        if found:
            found.sort(key=lambda x: x[1])
            return GuardResult(component=self.name, triggered=True, action="redact", score=1.0,
                               rule_ids=["PII-OUTPUT-01"], reason=",".join(sorted({f[0] for f in found})),
                               transformed_text=replace_pii(text, _dedupe(found)))
        return GuardResult(component=self.name, triggered=False)


def _dedupe(found):
    out, last_end = [], -1
    for f in found:
        if f[1] >= last_end:
            out.append(f)
            last_end = f[2]
    return out
