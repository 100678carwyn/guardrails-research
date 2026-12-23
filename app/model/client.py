"""Giao diện chung cho mọi backend model.

Pipeline/guardrails chỉ biết tới ModelClient.generate(); không biết model chạy
trong process (Kaggle) hay qua HTTP (server). Nhờ vậy chuyển môi trường = đổi config.
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import yaml
from pydantic import BaseModel


class GenerationResult(BaseModel):
    text: str                 # output đã cắt ở stop sequence
    raw_text: str             # output gốc trước khi cắt (để debug Base model)
    prompt_tokens: int
    output_tokens: int
    stop_reason: str          # "stop_sequence" | "eos" | "max_new_tokens"
    latency_ms: float


class ModelClient(ABC):
    @abstractmethod
    def generate(self, prompt: str, stop: list[str] | None = None) -> GenerationResult: ...

    @abstractmethod
    def info(self) -> dict:
        """Thông tin cần ghi vào log để tái lập: model, revision, dtype, phần cứng."""


def truncate_at_stop(text: str, stop: list[str] | None) -> tuple[str, bool]:
    """Cắt text ở stop sequence xuất hiện sớm nhất. Trả về (text, có_cắt_không)."""
    if not stop:
        return text, False
    cut = min((i for s in stop if (i := text.find(s)) != -1), default=-1)
    return (text[:cut], True) if cut != -1 else (text, False)


def load_client(config_path: str = "configs/model.yaml") -> ModelClient:
    with open(config_path) as f:
        cfg = yaml.safe_load(f)
    if cfg["backend"] == "hf_local":
        from app.model.hf_local import HFLocalClient
        return HFLocalClient(cfg)
    raise NotImplementedError(f"backend={cfg['backend']} (openai_compat sẽ thêm ở Tuần 4)")
