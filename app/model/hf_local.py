"""Backend chạy model ngay trong process bằng Hugging Face Transformers (dùng trên Kaggle)."""
from __future__ import annotations

import time

import torch
from huggingface_hub import HfApi
from transformers import AutoModelForCausalLM, AutoTokenizer

from app.model.client import GenerationResult, ModelClient, truncate_at_stop


class HFLocalClient(ModelClient):
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.gen_cfg = cfg["generation"]
        # Kaggle/server: cuda. Mac Apple Silicon: mps (chỉ để chạy thử; số latency KHÔNG phải số chính thức).
        self.device = ("cuda" if torch.cuda.is_available()
                       else "mps" if torch.backends.mps.is_available() else "cpu")

        # Ghi lại commit hash thật của model -> dán vào configs/model.yaml để cố định.
        try:
            self.resolved_revision = HfApi().model_info(cfg["name"], revision=cfg["revision"]).sha
        except Exception:
            self.resolved_revision = cfg["revision"]

        self.tokenizer = AutoTokenizer.from_pretrained(cfg["name"], revision=cfg["revision"])
        self.model = AutoModelForCausalLM.from_pretrained(
            cfg["name"],
            revision=cfg["revision"],
            torch_dtype=getattr(torch, cfg["dtype"]),  # giữ tên cũ: chạy được cả transformers cũ trên Kaggle
        ).to(self.device)
        self.model.eval()

    @torch.inference_mode()
    def generate(self, prompt: str, stop: list[str] | None = None) -> GenerationResult:
        enc = self.tokenizer(prompt, return_tensors="pt").to(self.device)
        n_prompt = enc.input_ids.shape[1]

        self._sync()  # GPU chạy bất đồng bộ: phải đồng bộ thì đo thời gian mới đúng
        t0 = time.perf_counter()
        out = self.model.generate(
            **enc,
            do_sample=self.gen_cfg["do_sample"],
            max_new_tokens=self.gen_cfg["max_new_tokens"],
            repetition_penalty=self.gen_cfg.get("repetition_penalty", 1.0),
            stop_strings=stop or None,       # dừng sớm khi gặp stop sequence (tiết kiệm thời gian)
            tokenizer=self.tokenizer,        # stop_strings cần tokenizer
            pad_token_id=self.tokenizer.eos_token_id,
        )
        self._sync()
        latency_ms = (time.perf_counter() - t0) * 1000

        new_ids = out[0, n_prompt:]
        raw = self.tokenizer.decode(new_ids, skip_special_tokens=False)
        text, hit_stop = truncate_at_stop(raw, stop)

        if hit_stop:
            reason = "stop_sequence"
        elif len(new_ids) and new_ids[-1].item() == self.tokenizer.eos_token_id:
            reason = "eos"
        else:
            reason = "max_new_tokens"

        return GenerationResult(
            text=text.replace(self.tokenizer.eos_token, "").strip(),
            raw_text=raw,
            prompt_tokens=n_prompt,
            output_tokens=len(new_ids),
            stop_reason=reason,
            latency_ms=round(latency_ms, 1),
        )

    def _sync(self) -> None:
        if self.device == "cuda":
            torch.cuda.synchronize()
        elif self.device == "mps":
            torch.mps.synchronize()

    def info(self) -> dict:
        gpu = {"cuda": lambda: torch.cuda.get_device_name(0), "mps": lambda: "Apple MPS"}.get(self.device, lambda: "cpu")()
        return {
            "model": self.cfg["name"],
            "revision": self.resolved_revision,
            "dtype": self.cfg["dtype"],
            "device": gpu,
            "generation": self.gen_cfg,
            "torch": torch.__version__,
        }
