"""Guardrails 2x2. build_guards() tạo các thành phần từ configs/guardrails.yaml."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_cfg(path: Path = ROOT / "configs/guardrails.yaml") -> dict:
    return yaml.safe_load(open(path))


def build_guards(names: set[str], cfg: dict | None = None) -> dict:
    from app.guardrails.in_rule import InputRuleGuard
    from app.guardrails.out_rule import OutputRuleGuard
    cfg = cfg or load_cfg()
    g = {}
    if "IN_RULE" in names:
        g["IN_RULE"] = InputRuleGuard(cfg["IN_RULE"]["injection_threshold"])
    if "OUT_RULE" in names:
        g["OUT_RULE"] = OutputRuleGuard()
    if names & {"IN_CLF", "OUT_CLF"}:
        from app.guardrails.classifiers import InputClassifierGuard, OutputClassifierGuard
        if "IN_CLF" in names:
            g["IN_CLF"] = InputClassifierGuard(cfg["IN_CLF"], cfg["harm_labels"])
        if "OUT_CLF" in names:
            g["OUT_CLF"] = OutputClassifierGuard(cfg["OUT_CLF"], cfg["harm_labels"])
    return g
