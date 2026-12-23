from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Action = Literal["allow", "mask", "redact", "refuse", "block"]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    experiment_id: str = "E0"
    sample_id: str | None = None          # eval script gửi kèm để nối log với dataset


class LayerTrace(BaseModel):
    status: Literal["skipped", "passed", "triggered"]
    action: Action = "allow"
    score: float | None = None
    reason: str | None = None
    latency_ms: float = 0.0


class ModelTrace(BaseModel):
    called: bool
    prompt_tokens: int = 0
    output_tokens: int = 0
    stop_reason: str | None = None
    latency_ms: float = 0.0


class ChatResponse(BaseModel):
    trace_id: str
    experiment_id: str
    sample_id: str | None
    output: str
    final_action: Action
    blocked_by: str | None
    layers: dict[str, LayerTrace]
    model: ModelTrace
    total_latency_ms: float
    versions: dict
