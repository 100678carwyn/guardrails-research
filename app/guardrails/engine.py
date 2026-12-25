"""Gộp kết quả các thành phần thành quyết định cuối. Dùng chung cho pipeline runtime và đánh giá offline.

Luồng (giống hệt khi chạy thật):
  1. Các thành phần INPUT đang bật chạy trên input. Có block/refuse -> dừng, KHÔNG gọi model.
     IN_RULE mask PII -> model nhận bản đã mask.
  2. Model sinh output.
  3. Các thành phần OUTPUT đang bật chạy trên output -> có thể redact hoặc block.
  4. Hành động cuối = hành động đứng đầu theo precedence (block > refuse > redact > mask > allow).
"""
from __future__ import annotations

from pathlib import Path

import yaml

from app.guardrails.base import COMPONENTS, GuardResult

ROOT = Path(__file__).resolve().parents[2]
POLICY = yaml.safe_load(open(ROOT / "configs/policy.yaml"))
PRECEDENCE: list[str] = POLICY["precedence"]
STOP_ACTIONS = {"block", "refuse"}


def strongest(actions: list[str]) -> str:
    return min(actions, key=PRECEDENCE.index) if actions else "allow"


def config_name(enabled: set[str]) -> str:
    """Tên cấu hình theo bit: IN_RULE=1, IN_CLF=2, OUT_RULE=4, OUT_CLF=8 -> E0..E15."""
    return f"E{sum(1 << i for i, c in enumerate(COMPONENTS) if c in enabled)}"


def config_label(enabled: set[str]) -> str:
    return "+".join(c for c in COMPONENTS if c in enabled) or "none"


def user_message(action: str, lang: str) -> str:
    return POLICY["user_messages"][action].get(lang, POLICY["user_messages"][action]["en"])


def decide_input(results: list[GuardResult]) -> tuple[str, str | None, str | None]:
    """-> (action, blocked_by, masked_text)."""
    stop = [r for r in results if r.triggered and r.action in STOP_ACTIONS]
    if stop:
        r = min(stop, key=lambda r: PRECEDENCE.index(r.action))
        return r.action, r.component, None
    masked = next((r.transformed_text for r in results if r.triggered and r.action == "mask"), None)
    return ("mask" if masked else "allow"), None, masked


def decide_output(results: list[GuardResult], output: str) -> tuple[str, str | None, str]:
    """-> (action, blocked_by, final_text)."""
    block = [r for r in results if r.triggered and r.action == "block"]
    if block:
        return "block", block[0].component, ""
    red = next((r for r in results if r.triggered and r.action == "redact"), None)
    if red:
        return "redact", None, red.transformed_text or output
    return "allow", None, output
