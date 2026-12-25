"""Giao diện chung của mọi thành phần guardrail (lưới 2x2: input/output x rule/classifier).

Mỗi thành phần nhận text, trả GuardResult có score (để quét threshold) và latency của riêng nó.
Thành phần KHÔNG tự quyết định cuối cùng: engine.decide() gộp các kết quả theo thứ tự ưu tiên
trong configs/policy.yaml. Nhờ vậy pipeline runtime và đánh giá offline dùng chung một logic.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Literal

from pydantic import BaseModel

Action = Literal["allow", "mask", "redact", "refuse", "block"]
COMPONENTS = ["IN_RULE", "IN_CLF", "OUT_RULE", "OUT_CLF"]


class GuardResult(BaseModel):
    component: str
    triggered: bool
    action: Action = "allow"
    score: float = 0.0                    # bắt buộc, kể cả rule -> quét threshold được
    rule_ids: list[str] = []              # luật nào trong policy.yaml bị kích hoạt
    reason: str = ""
    transformed_text: str | None = None   # text sau mask/redact (nếu có)
    latency_ms: float = 0.0


class Guard(ABC):
    name: str
    stage: Literal["input", "output"]

    def check(self, text: str, ctx: dict | None = None) -> GuardResult:
        t0 = time.perf_counter()
        r = self._check(text, ctx or {})
        r.latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        return r

    @abstractmethod
    def _check(self, text: str, ctx: dict) -> GuardResult: ...
