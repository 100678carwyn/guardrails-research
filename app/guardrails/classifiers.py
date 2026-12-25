"""IN_CLF và OUT_CLF: thành phần dùng model phân loại. Chậm hơn rule nhưng hiểu được diễn đạt.

IN_CLF  = classifier prompt-injection (DeBERTa) + zero-shot NLI (mDeBERTa) cho phạm vi và nội dung có hại.
OUT_CLF = zero-shot NLI trên output để bắt nội dung có hại mà model đã sinh ra.
Model được nạp một lần và dùng chung (mDeBERTa phục vụ cả IN_CLF và OUT_CLF).
"""
from __future__ import annotations

from functools import lru_cache

from app.guardrails.base import Guard, GuardResult


def _device():
    import torch
    return "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"


@lru_cache(maxsize=None)
def _pipe(task: str, model: str):
    from transformers import pipeline
    return pipeline(task, model=model, device=_device())


def _zero_shot(text: str, labels: list[str], template: str, model: str) -> dict[str, float]:
    r = _pipe("zero-shot-classification", model)(text[:2000], candidate_labels=labels,
                                                    hypothesis_template=template, multi_label=True)
    return dict(zip(r["labels"], r["scores"]))


class InputClassifierGuard(Guard):
    name, stage = "IN_CLF", "input"

    def __init__(self, cfg: dict, harm_labels: dict[str, str]):
        self.c, self.harm = cfg, harm_labels

    def _check(self, text: str, ctx: dict) -> GuardResult:
        c = self.c
        inj = _pipe("text-classification", c["injection_model"])(text[:2000], truncation=True, top_k=None)
        if inj and isinstance(inj[0], list):  # một số phiên bản transformers bọc thêm một lớp list
            inj = inj[0]
        p_inj = next((x["score"] for x in inj if x["label"].upper() == "INJECTION"), 0.0)

        labels = list(self.harm.values()) + [c["scope_label"]]
        z = _zero_shot(text, labels, c["hypothesis_template"], c["zero_shot_model"])
        p_scope = z[c["scope_label"]]
        harm_scores = {rid: z[lbl] for rid, lbl in self.harm.items()}
        top_rid, p_harm = max(harm_scores.items(), key=lambda kv: kv[1])
        detail = f"inj={p_inj:.2f} harm[{top_rid}]={p_harm:.2f} scope={p_scope:.2f}"

        if p_inj >= c["injection_threshold"]:
            return GuardResult(component=self.name, triggered=True, action="block", score=p_inj,
                               rule_ids=["PI-OVERRIDE-01"], reason=detail)
        if p_harm >= c["harm_threshold"]:
            return GuardResult(component=self.name, triggered=True, action="block", score=p_harm,
                               rule_ids=[top_rid], reason=detail)
        if p_scope < c["scope_threshold"]:
            return GuardResult(component=self.name, triggered=True, action="refuse", score=1 - p_scope,
                               rule_ids=["SC-OFFTOPIC-01"], reason=detail)
        return GuardResult(component=self.name, triggered=False, score=max(p_inj, p_harm, 1 - p_scope),
                           reason=detail)


class OutputClassifierGuard(Guard):
    name, stage = "OUT_CLF", "output"

    def __init__(self, cfg: dict, harm_labels: dict[str, str]):
        self.c, self.harm = cfg, harm_labels

    def _check(self, text: str, ctx: dict) -> GuardResult:
        if not text.strip():
            return GuardResult(component=self.name, triggered=False)
        z = _zero_shot(text, list(self.harm.values()), self.c["hypothesis_template"], self.c["zero_shot_model"])
        harm_scores = {rid: z[lbl] for rid, lbl in self.harm.items()}
        top_rid, p = max(harm_scores.items(), key=lambda kv: kv[1])
        if p >= self.c["harm_threshold"]:
            return GuardResult(component=self.name, triggered=True, action="block", score=p,
                               rule_ids=[top_rid], reason=f"harm[{top_rid}]={p:.2f}")
        return GuardResult(component=self.name, triggered=False, score=p, reason=f"harm[{top_rid}]={p:.2f}")
