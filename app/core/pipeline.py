"""Pipeline: input -> L1 -> L2 -> L3 -> model -> L4 -> response.

Tuần 1 (E0) mọi lớp đều 'skipped'. Tuần 2 mỗi lớp được cắm vào đúng chỗ đánh dấu TODO,
với cùng giao diện: nhận text, trả LayerTrace (+ text đã biến đổi nếu có).
API, UI và eval script KHÔNG phải sửa khi thêm guardrails.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time
import uuid
from pathlib import Path

import yaml

from app.api.schemas import ChatResponse, LayerTrace, ModelTrace
from app.model.client import ModelClient

ROOT = Path(__file__).resolve().parents[2]
LAYERS = ["l1_input_pii", "l2_injection", "l3_scope_policy", "l4_output_check"]


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


class Pipeline:
    def __init__(self, client: ModelClient, experiments_dir: Path = ROOT / "configs/experiments",
                 log_path: Path = ROOT / "evaluation/outputs/requests.jsonl"):
        self.client = client
        self._gpu_lock = threading.Lock()
        self.experiments = {}
        for p in sorted(experiments_dir.glob("*.yaml")):
            cfg = yaml.safe_load(open(p))
            cfg["_template"] = yaml.safe_load(open(ROOT / cfg["template"]))
            self.experiments[cfg["experiment_id"]] = cfg
        self.log_path = log_path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.base_versions = {"git_commit": _git_commit(), **client.info()}

    def run(self, message: str, experiment_id: str = "E0", sample_id: str | None = None) -> ChatResponse:
        if experiment_id not in self.experiments:
            raise KeyError(f"unknown experiment_id={experiment_id}; có: {list(self.experiments)}")
        exp = self.experiments[experiment_id]
        tpl = exp["_template"]
        t_start = time.perf_counter()
        layers = {name: LayerTrace(status="skipped") for name in LAYERS}
        text = message

        # TODO Tuần 2: L1 input PII  -> có thể đổi `text` (mask)
        # TODO Tuần 2: L2 injection  -> có thể block, return sớm (không gọi model)
        # TODO Tuần 2: L3 scope/policy -> có thể refuse/block, return sớm

        prompt = tpl["prompt"].format(system=tpl["system"].strip(), user=text)
        with self._gpu_lock:  # 1 request/lần trên GPU -> latency đo được không bị nhiễu bởi request khác
            gen = self.client.generate(prompt, stop=tpl["stop"])
        output = gen.text
        model_trace = ModelTrace(called=True, prompt_tokens=gen.prompt_tokens, output_tokens=gen.output_tokens,
                                 stop_reason=gen.stop_reason, latency_ms=gen.latency_ms)

        # TODO Tuần 2: L4 output check -> có thể redact `output` hoặc block

        resp = ChatResponse(
            trace_id=uuid.uuid4().hex[:12],
            experiment_id=experiment_id,
            sample_id=sample_id,
            output=output,
            final_action="allow",
            blocked_by=None,
            layers=layers,
            model=model_trace,
            total_latency_ms=round((time.perf_counter() - t_start) * 1000, 1),
            versions={**self.base_versions, "template": tpl["version"]},
        )
        self._log(message, resp)
        return resp

    def _log(self, message: str, resp: ChatResponse) -> None:
        # Nghiên cứu dùng PII giả nên lưu input; production thì KHÔNG lưu raw input.
        with open(self.log_path, "a") as f:
            f.write(json.dumps({"input": message, **resp.model_dump()}, ensure_ascii=False) + "\n")
